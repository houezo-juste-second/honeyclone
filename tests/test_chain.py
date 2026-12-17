"""Reading the alerts on Base without web3: the hand-made ABI must match what
Foundry's cast produces. No network: eth_call is replaced."""
import os, sys, unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import lookout

OWNER = "0x00000000000000000000000000000000000b0055"
TREE = "1111111111111111111111111111111111111111"
# cast calldata "look(address,string,bytes32)" OWNER hack TREE+zeros
LOOK_CAST = ("2be7556d"
             "00000000000000000000000000000000000000000000000000000000000b0055"
             "0000000000000000000000000000000000000000000000000000000000000060"
             "1111111111111111111111111111111111111111000000000000000000000000"
             "0000000000000000000000000000000000000000000000000000000000000004"
             "6861636b00000000000000000000000000000000000000000000000000000000")
# cast abi-encode "f(string,string)" alert read:.config/wallet/seed.txt
RET_CAST = ("0000000000000000000000000000000000000000000000000000000000000040"
            "0000000000000000000000000000000000000000000000000000000000000080"
            "0000000000000000000000000000000000000000000000000000000000000005"
            "616c657274000000000000000000000000000000000000000000000000000000"
            "000000000000000000000000000000000000000000000000000000000000001c"
            "726561643a2e636f6e6669672f77616c6c65742f736565642e74787400000000")


class Abi(unittest.TestCase):
    def test_call_data_matches_cast(self):
        self.assertEqual(lookout.look_data(OWNER, "hack", TREE).hex(), LOOK_CAST)

    def test_sha256_tree_is_kept_whole(self):
        t = "ab" * 32
        self.assertEqual(lookout.look_data(OWNER, "hack", t)[68:100].hex(), t)

    def test_strings_match_cast(self):
        self.assertEqual(lookout.strings(bytes.fromhex(RET_CAST), 2), ["alert", "read:.config/wallet/seed.txt"])

    def test_a_lying_node_is_refused(self):
        bad = bytearray(bytes.fromhex(RET_CAST))
        bad[95] = 0xFF  # second string says it is longer than the answer
        with self.assertRaises(ValueError):
            lookout.strings(bytes(bad), 2)


class Known(unittest.TestCase):
    def setUp(self):
        self.addr = mock.patch.object(lookout, "EVM_ALERTS", "0x" + "42" * 20)
        self.addr.start()

    def tearDown(self):
        self.addr.stop()

    def test_alert_on_base(self):
        with mock.patch.object(lookout, "eth_call", return_value=bytes.fromhex(RET_CAST)) as call:
            r = lookout.known(TREE, [OWNER + ":hack"])
        self.assertEqual(r, {"circle": OWNER + ":hack", "state": "alert", "facts": "read:.config/wallet/seed.txt"})
        self.assertEqual(call.call_args[0][0].hex(), LOOK_CAST)

    def test_nothing_known_or_chain_down(self):
        with mock.patch.object(lookout, "eth_call", side_effect=OSError("down")):
            self.assertIsNone(lookout.known(TREE, [OWNER + ":hack"]))

    def test_wrong_ids_and_trees_are_skipped(self):
        with mock.patch.object(lookout, "eth_call") as call, mock.patch.object(lookout, "qeval") as q:
            self.assertIsNone(lookout.known(TREE, ["0x12:hack", OWNER + ":Bad|name", "", "x\"); evil"]))
            self.assertIsNone(lookout.known("main", [OWNER + ":hack"]))
            self.assertIsNone(lookout.known(TREE + "1" * 10, [OWNER + ":hack"]))
        call.assert_not_called()
        q.assert_not_called()

    def test_base_needs_a_contract_address(self):
        with mock.patch.object(lookout, "EVM_ALERTS", ""), mock.patch.object(lookout, "eth_call") as call:
            self.assertIsNone(lookout.known(TREE, [OWNER + ":hack"]))
        call.assert_not_called()

    def test_gno_circles_still_work(self):
        gno = "g103kg8hm52cs0qnf2ldv6h8h86wdwcnqxdqk6kk:honeyclone-demo"
        answer = '{"state":"alert","facts":"read:.ssh/id_ed25519"}'
        with mock.patch.object(lookout, "qeval", return_value=answer) as q:
            r = lookout.known(TREE, [gno])
        self.assertEqual(r["state"], "alert")
        self.assertIn(gno, q.call_args[0][0])


if __name__ == "__main__":
    unittest.main()
