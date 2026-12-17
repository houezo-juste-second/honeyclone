// SPDX-License-Identifier: Apache-2.0
pragma solidity 0.8.28;

import "../src/HoneycloneAlerts.sol";

// The few Foundry cheatcodes these tests use (no forge-std needed).
interface Vm {
    function prank(address) external;
    function deal(address, uint256) external;
    function warp(uint256) external;
    function expectRevert(bytes calldata) external;
    function expectRevert() external;
}

// A stand-in for EAS that records what it was asked.
contract MockEAS is IEAS {
    uint256 public made;
    bytes public lastData;
    bytes32 public lastSchema;
    bytes32 public revoked;
    bool public refuse;

    function setRefuse(bool r) external {
        refuse = r;
    }

    function attest(AttestationRequest calldata request) external payable returns (bytes32) {
        require(!refuse, "schema not found");
        made++;
        lastData = request.data.data;
        lastSchema = request.schema;
        return keccak256(abi.encode(made));
    }

    function revoke(RevocationRequest calldata request) external payable {
        revoked = request.data.uid;
    }
}

contract HoneycloneAlertsTest {
    Vm constant vm = Vm(address(uint160(uint256(keccak256("hevm cheat code")))));

    bytes32 constant SCHEMA = keccak256("honeyclone schema");
    bytes32 constant TREE = bytes32(bytes20(0x1111111111111111111111111111111111111111));
    string constant FACT = "read:.config/wallet/seed.txt";
    string constant NAME = "hack";
    uint256 constant BOND = 1000;
    bytes32 constant SALT = bytes32(uint256(0xabab));
    bytes32 constant WHY = bytes32(uint256(0xcdcd));

    HoneycloneAlerts hc;
    MockEAS eas;
    address boss = address(0xB055);
    address dev = address(0xDE7);
    address[] w;
    address[] a;

    function setUp() public {
        delete w;
        delete a;
        for (uint160 i = 0; i < 6; i++) {
            w.push(address(0x1000 + i));
        }
        for (uint160 i = 0; i < 3; i++) {
            a.push(address(0xA000 + i));
        }
        eas = new MockEAS();
        hc = new HoneycloneAlerts(IEAS(address(eas)), SCHEMA);
        vm.warp(1_800_000_000);
        vm.prank(boss);
        hc.makeCircle(NAME, w, a, BOND);
    }

    // ---- helpers ----

    function wait(uint256 h) internal {
        vm.warp(block.timestamp + h * 3600);
    }

    function joinAs(uint256 i, string memory answer, uint256 number) internal {
        vm.deal(w[i], BOND);
        bytes32 s = sealFor(number, w[i], answer); // computed here: hc.sealOf would eat an expectRevert
        vm.prank(w[i]);
        hc.join{value: BOND}(boss, NAME, TREE, s);
    }

    function sealFor(uint256 number, address who, string memory answer) internal view returns (bytes32) {
        return sha256(
            abi.encodePacked(
                "HONEYCLONE/SEAL/EVM/1",
                block.chainid,
                address(hc),
                boss,
                sha256(bytes(NAME)),
                TREE,
                number,
                who,
                sha256(bytes(answer)),
                SALT
            )
        );
    }

    function joinFails(uint256 i, string memory answer, uint256 number, string memory reason) internal {
        vm.deal(w[i], BOND);
        bytes32 s = sealFor(number, w[i], answer);
        vm.prank(w[i]);
        vm.expectRevert(bytes(reason));
        hc.join{value: BOND}(boss, NAME, TREE, s);
    }

    function join1(uint256 i, string memory answer) internal {
        joinAs(i, answer, 1);
    }

    function openAs(uint256 i, string memory answer) internal {
        vm.prank(w[i]);
        hc.open(boss, NAME, TREE, answer, SALT);
    }

    function end() internal returns (string memory) {
        vm.prank(dev);
        return hc.close(boss, NAME, TREE);
    }

    function alert() internal {
        for (uint256 i = 0; i < 3; i++) {
            join1(i, FACT);
        }
        wait(24);
        for (uint256 i = 0; i < 3; i++) {
            openAs(i, FACT);
        }
        end();
    }

    function challenged() internal {
        vm.deal(dev, 3 * BOND);
        vm.prank(dev);
        hc.challenge{value: 3 * BOND}(boss, NAME, TREE, WHY);
    }

    function judgeAs(uint256 i, string memory v) internal returns (string memory) {
        vm.prank(a[i]);
        return hc.judge(boss, NAME, TREE, v);
    }

    function release() internal {
        vm.prank(dev);
        hc.release(boss, NAME, TREE);
    }

    function eq(string memory x, string memory y) internal pure returns (bool) {
        return keccak256(bytes(x)) == keccak256(bytes(y));
    }

    function state() internal view returns (string memory) {
        return hc.check(boss, NAME, TREE);
    }

    // safe checks that the contract can pay everybody.
    function safe() internal view {
        uint256 sum = hc.credit(dev) + hc.credit(boss);
        for (uint256 i = 0; i < w.length; i++) {
            sum += hc.credit(w[i]);
        }
        for (uint256 i = 0; i < a.length; i++) {
            sum += hc.credit(a[i]);
        }
        require(sum <= hc.owed(), "credits above what is owed");
        require(address(hc).balance >= hc.owed(), "less money than owed");
    }

    function mine() internal pure returns (address[] memory o, string[] memory n) {
        o = new address[](2);
        n = new string[](2);
        o[0] = address(0x99);
        n[0] = "x";
        o[1] = address(0xB055);
        n[1] = NAME;
    }

    // ---- the same stories as gno/r/alerts/alerts_test.gno ----

    function testAlert() public {
        alert();
        require(eq(state(), "alert"), "check");
        (address[] memory o, string[] memory n) = mine();
        require(hc.blocked(o, n, TREE), "blocked");
        require(!hc.blocked(o, n, bytes32(uint256(5))), "unknown code is not blocked");
        require(eq(hc.check(boss, NAME, bytes32(uint256(5))), "unknown"), "unknown");
        (string memory st, string memory facts) = hc.look(boss, NAME, TREE);
        require(eq(st, "alert") && eq(facts, FACT), "look");
        require(hc.recentCount() == 1, "recent");
        (,, bytes32 t,,) = hc.recent(0);
        require(t == TREE, "recent tree");
        safe();
        require(hc.owed() == 3 * BOND && hc.credit(w[0]) == 0, "bonds must be held");
        vm.expectRevert(bytes("the bonds are still held"));
        release();
        joinFails(3, FACT, 2, "there is already an alert for this code");
        wait(7 * 24);
        release();
        vm.expectRevert(bytes("no bond is held"));
        release();
        uint256 before = w[0].balance;
        vm.prank(w[0]);
        require(hc.withdraw() == BOND && w[0].balance == before + BOND, "withdraw");
        vm.prank(w[0]);
        vm.expectRevert(bytes("nothing to withdraw"));
        hc.withdraw();
        require(eq(state(), "alert"), "an alert stays after the bonds leave");
        safe();
    }

    function testAttestation() public {
        alert();
        require(eas.made() == 1 && eas.lastSchema() == SCHEMA, "one attestation");
        (bytes32 t, address owner, string memory name, string memory facts) =
            abi.decode(eas.lastData(), (bytes32, address, string, string));
        require(t == TREE && owner == boss && eq(name, NAME) && eq(facts, FACT), "attestation data");
        (,,,,,,, bytes32 uid) = hc.round(boss, NAME, TREE);
        require(uid == keccak256(abi.encode(uint256(1))), "uid kept");
        challenged();
        judgeAs(0, "mistake");
        judgeAs(1, "mistake");
        require(eas.revoked() == uid, "a retracted alert is revoked");
    }

    // A gas estimate cannot skip the attestation: too little gas stops the
    // whole close instead of leaving an alert with no EAS copy.
    function testTooLittleGasForEas() public {
        for (uint256 i = 0; i < 3; i++) {
            join1(i, FACT);
        }
        wait(24);
        for (uint256 i = 0; i < 3; i++) {
            openAs(i, FACT);
        }
        vm.prank(dev);
        vm.expectRevert(bytes("send more gas: the alert is also written in EAS"));
        hc.close{gas: 600_000}(boss, NAME, TREE);
        require(eq(end(), "alert") && eas.made() == 1, "with enough gas, the alert and its copy");
    }

    function testEasRefusesButAlertStands() public {
        eas.setRefuse(true);
        alert();
        require(eq(state(), "alert") && eas.made() == 0, "the alert does not depend on EAS");
        safe();
    }

    function testNoEas() public {
        HoneycloneAlerts plain = new HoneycloneAlerts(IEAS(address(0)), 0);
        vm.prank(boss);
        plain.makeCircle(NAME, w, a, BOND);
        hc = plain;
        alert();
        require(eq(state(), "alert"), "works without EAS");
    }

    function testNoAgreementThenNewRound() public {
        join1(0, FACT);
        join1(1, FACT);
        join1(2, "none");
        require(eq(state(), "testing"), "testing");
        wait(24);
        vm.prank(w[2]);
        vm.expectRevert(bytes("this is not the answer you sealed"));
        hc.open(boss, NAME, TREE, FACT, SALT);
        openAs(0, FACT);
        openAs(1, FACT);
        openAs(2, "none");
        require(eq(end(), "no agreement"), "no agreement");
        require(hc.credit(w[2]) == BOND, "honest people get their bond back");
        for (uint256 i = 3; i < 6; i++) {
            joinAs(i, FACT, 2);
        }
        wait(24);
        for (uint256 i = 3; i < 6; i++) {
            openAs(i, FACT);
        }
        require(eq(end(), "alert"), "second round");
        safe();
    }

    function testNothingIsNotSafe() public {
        for (uint256 i = 0; i < 3; i++) {
            join1(i, "none");
        }
        wait(24);
        for (uint256 i = 0; i < 3; i++) {
            openAs(i, "none");
        }
        require(eq(end(), "nothing"), "nothing");
        (address[] memory o, string[] memory n) = mine();
        require(!hc.blocked(o, n, TREE) && hc.owed() == 3 * BOND && hc.credit(w[1]) == BOND, "refunded");
        joinAs(4, FACT, 2); // a new round is always possible
        safe();
    }

    function testHidingCosts() public {
        for (uint256 i = 0; i < 5; i++) {
            join1(i, FACT);
        }
        joinFails(5, FACT, 1, "nobody can join now");
        for (uint256 i = 0; i < 3; i++) {
            openAs(i, FACT);
        }
        vm.prank(dev);
        vm.expectRevert(bytes("this round is not over"));
        hc.close(boss, NAME, TREE);
        wait(24);
        require(eq(end(), "alert"), "alert");
        // two lost bonds, 2000, for three people
        require(
            hc.credit(w[0]) == 667 && hc.credit(w[1]) == 667 && hc.credit(w[2]) == 666 && hc.credit(w[3]) == 0, "share"
        );
        safe();
    }

    function testNobodySpeaks() public {
        for (uint256 i = 0; i < 3; i++) {
            join1(i, FACT);
        }
        wait(48);
        require(eq(end(), "no agreement") && hc.credit(w[0]) == BOND, "all refunded");
        setUp();
        join1(0, FACT);
        wait(24);
        require(eq(end(), "no agreement") && hc.credit(w[0]) == BOND, "alone, refunded");
        safe();
    }

    function testUphold() public {
        alert();
        challenged();
        vm.deal(dev, 3 * BOND);
        vm.prank(dev);
        vm.expectRevert(bytes("this alert was already challenged"));
        hc.challenge{value: 3 * BOND}(boss, NAME, TREE, WHY);
        wait(7 * 24 - 1);
        vm.expectRevert(bytes("a challenge is open"));
        release();
        (address[] memory o, string[] memory n) = mine();
        require(eq(judgeAs(0, "uphold"), "waiting") && hc.blocked(o, n, TREE), "one vote");
        vm.prank(a[0]);
        vm.expectRevert(bytes("you have already judged"));
        hc.judge(boss, NAME, TREE, "uphold");
        require(eq(judgeAs(1, "uphold"), "uphold"), "uphold");
        require(eq(state(), "alert") && hc.credit(w[0]) == BOND && hc.credit(dev) == 0, "the challenger pays");
        vm.prank(a[2]);
        vm.expectRevert(bytes("no challenge is open"));
        hc.judge(boss, NAME, TREE, "fraud");
        wait(1);
        release();
        require(hc.credit(w[0]) == 2 * BOND, "bond and share");
        safe();
    }

    function testFraud() public {
        alert();
        challenged();
        judgeAs(0, "fraud");
        judgeAs(1, "mistake");
        judgeAs(2, "fraud");
        (address[] memory o, string[] memory n) = mine();
        require(eq(state(), "retracted") && !hc.blocked(o, n, TREE), "retracted");
        require(hc.credit(dev) == 6 * BOND && hc.credit(w[0]) == 0, "fraud costs the bonds");
        vm.expectRevert(bytes("no bond is held"));
        release();
        vm.deal(dev, 3 * BOND);
        vm.prank(dev);
        vm.expectRevert(bytes("there is no alert to challenge"));
        hc.challenge{value: 3 * BOND}(boss, NAME, TREE, WHY);
        safe();
    }

    function testHonestMistake() public {
        alert();
        challenged();
        judgeAs(0, "mistake");
        judgeAs(1, "mistake");
        require(eq(state(), "retracted") && hc.credit(dev) == 3 * BOND && hc.credit(w[0]) == BOND, "nobody pays");
        safe();
    }

    function testLateChallengeCannotTakeReturnedBonds() public {
        alert();
        wait(7 * 24);
        release();
        challenged();
        judgeAs(0, "fraud");
        judgeAs(1, "fraud");
        require(eq(state(), "retracted") && hc.credit(dev) == 3 * BOND && hc.credit(w[0]) == BOND, "late fraud");
        safe();
    }

    function testArbitersDoNotDecide() public {
        alert();
        challenged();
        judgeAs(0, "fraud");
        judgeAs(1, "uphold");
        judgeAs(2, "mistake");
        vm.prank(dev);
        vm.expectRevert(bytes("the arbiters still have time"));
        hc.giveUp(boss, NAME, TREE);
        wait(7 * 24);
        vm.prank(a[0]);
        vm.expectRevert(bytes("the time to judge is over"));
        hc.judge(boss, NAME, TREE, "fraud");
        vm.prank(dev);
        hc.giveUp(boss, NAME, TREE);
        (address[] memory o, string[] memory n) = mine();
        require(eq(state(), "disputed") && hc.blocked(o, n, TREE), "a disputed alert still blocks");
        require(hc.credit(dev) == 3 * BOND && hc.credit(w[0]) == BOND, "everybody gets their coins back");
        vm.prank(dev);
        vm.expectRevert(bytes("no challenge is open"));
        hc.giveUp(boss, NAME, TREE);
        safe();
    }

    function testLateJudge() public {
        alert();
        challenged();
        wait(7 * 24);
        vm.prank(a[0]);
        vm.expectRevert(bytes("the time to judge is over"));
        hc.judge(boss, NAME, TREE, "fraud");
    }

    function testWrongPeople() public {
        vm.deal(dev, BOND);
        vm.prank(dev);
        vm.expectRevert(bytes("only a witness of this circle can join"));
        hc.join{value: BOND}(boss, NAME, TREE, WHY);
        vm.expectRevert(bytes("no such circle"));
        hc.close(boss, "x", TREE);
        vm.expectRevert(bytes("nobody has tested this code here"));
        hc.close(boss, NAME, TREE);

        address[] memory two = new address[](2);
        two[0] = a[0];
        two[1] = a[1];
        address[] memory zero = new address[](3);
        address[] memory dup = new address[](7);
        for (uint256 i = 0; i < 6; i++) {
            dup[i] = w[i];
        }
        dup[6] = w[0];
        address[] memory w2 = new address[](2);
        w2[0] = w[0];
        w2[1] = w[1];
        address[] memory wa = new address[](3);
        wa[0] = w[0];
        wa[1] = w[1];
        wa[2] = w[2];

        vm.expectRevert(bytes("wrong address"));
        hc.makeCircle("abc", w, zero, BOND);
        vm.expectRevert(bytes("an arbiter cannot be a witness"));
        hc.makeCircle("abc", w, wa, BOND);
        vm.expectRevert(bytes("a circle has 3 arbiters"));
        hc.makeCircle("abc", w, two, BOND);
        vm.expectRevert(bytes("a circle has 3 to 25 witnesses"));
        hc.makeCircle("abc", w2, a, BOND);
        vm.expectRevert(bytes("the same address twice"));
        hc.makeCircle("abc", dup, a, BOND);
        vm.expectRevert(bytes("a name has 3 to 32 letters a-z, digits or dashes"));
        hc.makeCircle("A|b", w, a, BOND);
        vm.expectRevert(bytes("wrong bond"));
        hc.makeCircle("abc", w, a, 0);
        vm.prank(boss);
        vm.expectRevert(bytes("you already made a circle with this name"));
        hc.makeCircle(NAME, w, a, BOND);

        vm.deal(w[0], BOND);
        vm.prank(w[0]);
        vm.expectRevert(bytes("send exactly the bond of the circle"));
        hc.join{value: BOND - 1}(boss, NAME, TREE, WHY);
        vm.prank(w[0]);
        vm.expectRevert(bytes("wrong code fingerprint"));
        hc.join{value: BOND}(boss, NAME, bytes32(0), WHY);

        join1(0, FACT);
        vm.deal(w[0], BOND);
        vm.prank(w[0]);
        vm.expectRevert(bytes("you have already joined"));
        hc.join{value: BOND}(boss, NAME, TREE, WHY);
        vm.deal(w[1], BOND);
        bytes32 copied = hc.sealOf(boss, NAME, TREE, 1, w[0], FACT, SALT);
        vm.prank(w[1]);
        vm.expectRevert(bytes("this sealed answer was already used"));
        hc.join{value: BOND}(boss, NAME, TREE, copied);

        vm.prank(w[0]);
        vm.expectRevert(bytes("answers cannot be opened now"));
        hc.open(boss, NAME, TREE, FACT, SALT);
        join1(1, FACT);
        join1(2, FACT);
        wait(24);
        vm.prank(w[5]);
        vm.expectRevert(bytes("you are not in this round"));
        hc.open(boss, NAME, TREE, FACT, SALT);
        vm.prank(w[0]);
        vm.expectRevert(bytes("wrong answer format"));
        hc.open(boss, NAME, TREE, "Read <script>", SALT);

        // actions that take no coins refuse them
        (bool ok,) = address(hc).call{value: 1}(abi.encodeCall(hc.withdraw, ()));
        require(!ok, "withdraw takes no coins");
    }

    // The seal is plain sha256 over fixed-width parts, so a page (WebCrypto)
    // and Python (hashlib) compute the same value as the contract.
    function testSealFormat() public view {
        require(hc.sealOf(boss, NAME, TREE, 1, w[0], FACT, SALT) == sealFor(1, w[0], FACT), "seal");
    }
}
