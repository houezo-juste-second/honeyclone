// SPDX-License-Identifier: Apache-2.0
pragma solidity 0.8.28;

// Public alerts about dangerous code, for Base. Port of gno/r/alerts.
//
// People work in circles: a circle names its witnesses and its three arbiters
// once, forever. There is no list of people for the whole world, because
// anyone could fill it with invented accounts. Each reader chooses the circles
// to believe. There is no owner and no admin function.
//
// Several witnesses test the same exact version of code (its git tree
// fingerprint) apart from each other. Each first locks a sealed answer with a
// bond, then opens it. Three identical answers make an alert. An alert is also
// written as an EAS attestation, so any app that reads EAS can see it.
//
// An alert talks about one exact version of code, never about a person. There
// is no answer that means "safe".

struct AttestationRequestData {
    address recipient;
    uint64 expirationTime;
    bool revocable;
    bytes32 refUID;
    bytes data;
    uint256 value;
}

struct AttestationRequest {
    bytes32 schema;
    AttestationRequestData data;
}

struct RevocationRequestData {
    bytes32 uid;
    uint256 value;
}

struct RevocationRequest {
    bytes32 schema;
    RevocationRequestData data;
}

interface IEAS {
    function attest(AttestationRequest calldata request) external payable returns (bytes32);
    function revoke(RevocationRequest calldata request) external payable;
}

contract HoneycloneAlerts {
    uint256 public constant NEED = 3; // identical answers for a result
    uint256 public constant MOST = 5; // people in one round
    uint256 public constant JOIN = 24 hours; // time to join a round
    uint256 public constant OPEN = 24 hours; // time to open the answers
    uint256 public constant HOLD = 7 days; // bonds stay here after an alert
    uint256 public constant JUDGING = 7 days; // arbiters have this time
    // Gas kept for EAS. Without a floor, a wallet's gas estimate would find
    // the cheaper path where EAS runs out of gas and the alert has no copy.
    uint256 public constant ATTEST_GAS = 1_000_000;
    uint256 public constant REVOKE_GAS = 300_000;
    string public constant NOTHING = "none"; // the answer of someone who saw nothing

    // The state of the last round about a version of code.
    uint8 constant TESTING = 0;
    uint8 constant SEEN_NOTHING = 1;
    uint8 constant NO_AGREEMENT = 2;
    uint8 constant ALERT = 3;
    uint8 constant DISPUTED = 4;
    uint8 constant RETRACTED = 5;

    // Votes of the arbiters.
    uint8 constant UPHOLD = 1;
    uint8 constant MISTAKE = 2;
    uint8 constant FRAUD = 3;
    uint8 constant UNDECIDED = 4;

    IEAS public immutable eas; // address(0): no attestation
    bytes32 public immutable schema; // bytes32 tree,address circleOwner,string circleName,string facts

    struct Circle {
        address[] witnesses;
        address[] arbiters;
        uint256 bond;
        uint256 alerts;
        bool exists;
    }

    struct Seat {
        address who;
        bytes32 seal;
        string answer;
        bool opened;
    }

    struct Challenge {
        address by;
        bytes32 reason;
        uint64 at;
        uint8 over; // 0 while the arbiters judge
        mapping(address => uint8) vote;
    }

    struct Round {
        uint64 start;
        uint64 open; // when the fifth person joined, 0 before
        uint64 closedAt;
        bool closed;
        bool bondsHeld;
        bool challenged;
        uint8 state;
        string result;
        bytes32 uid; // the EAS attestation of an alert
        Seat[] seats;
        Challenge challenge;
    }

    struct Ref {
        address owner;
        string name;
        bytes32 tree;
    }

    mapping(bytes32 => Circle) circles; // keccak256(owner, name)
    mapping(bytes32 => Round[]) rounds; // keccak256(circle key, tree)
    mapping(address => uint256) public credit; // what this contract owes each person
    uint256 public owed; // every wei this contract must keep
    Ref[] recentAlerts; // the last 20 alerts

    event CircleMade(address indexed owner, string name);
    event Joined(address indexed owner, string name, bytes32 indexed tree, uint256 round, address who);
    event Result(address indexed owner, string name, bytes32 indexed tree, string state, string facts);
    event Attested(bytes32 indexed tree, bytes32 uid);
    event AttestationFailed(bytes32 indexed tree);
    event Challenged(address indexed owner, string name, bytes32 indexed tree, bytes32 reason);
    event Judged(address indexed owner, string name, bytes32 indexed tree, string vote);

    constructor(IEAS eas_, bytes32 schema_) {
        eas = eas_;
        schema = schema_;
    }

    // ---- actions ----

    // makeCircle names 3 to 25 witnesses and 3 arbiters. Nobody can change the
    // lists later: make a new circle instead.
    function makeCircle(string calldata name, address[] calldata witnesses, address[] calldata arbiters, uint256 bond)
        external
    {
        require(
            bytes(name).length >= 3 && bytes(name).length <= 32 && slug(name),
            "a name has 3 to 32 letters a-z, digits or dashes"
        );
        require(bond > 0 && bond <= 100 ether, "wrong bond");
        require(witnesses.length >= NEED && witnesses.length <= 25, "a circle has 3 to 25 witnesses");
        require(arbiters.length == 3, "a circle has 3 arbiters");
        distinct(witnesses);
        distinct(arbiters);
        for (uint256 i = 0; i < arbiters.length; i++) {
            require(!listed(witnesses, arbiters[i]), "an arbiter cannot be a witness");
        }
        Circle storage c = circles[circleKey(msg.sender, name)];
        require(!c.exists, "you already made a circle with this name");
        c.exists = true;
        c.witnesses = witnesses;
        c.arbiters = arbiters;
        c.bond = bond;
        emit CircleMade(msg.sender, name);
    }

    // join locks a sealed answer (see sealOf) and the bond. The first person
    // opens a new round. It returns the number of the round.
    function join(address owner, string calldata name, bytes32 tree, bytes32 seal) external payable returns (uint256) {
        Circle storage c = findCircle(owner, name);
        require(has(c.witnesses, msg.sender), "only a witness of this circle can join");
        require(msg.value == c.bond, "send exactly the bond of the circle");
        require(tree != 0, "wrong code fingerprint");
        require(seal != 0, "wrong sealed answer");
        Round[] storage list = rounds[fileKey(owner, name, tree)];
        if (list.length == 0 || phase(list[list.length - 1]) == 3) {
            if (list.length > 0) {
                Round storage last = list[list.length - 1];
                require(!blocks(last), "there is already an alert for this code");
                require(!last.challenged || last.challenge.over != 0, "a challenge is open");
            }
            Round storage fresh = list.push();
            fresh.start = uint64(block.timestamp);
        }
        Round storage r = list[list.length - 1];
        require(phase(r) == 0, "nobody can join now");
        for (uint256 i = 0; i < r.seats.length; i++) {
            require(r.seats[i].who != msg.sender, "you have already joined");
            require(r.seats[i].seal != seal, "this sealed answer was already used");
        }
        r.seats.push(Seat({who: msg.sender, seal: seal, answer: "", opened: false}));
        if (r.seats.length == MOST) {
            r.open = uint64(block.timestamp);
        }
        owed += msg.value;
        emit Joined(owner, name, tree, list.length, msg.sender);
        return list.length;
    }

    // open shows the answer that was sealed.
    function open(address owner, string calldata name, bytes32 tree, string calldata answer, bytes32 salt) external {
        (Round storage r, uint256 number) = current(owner, name, tree);
        require(phase(r) == 1, "answers cannot be opened now");
        Seat storage s = seatOf(r, msg.sender);
        require(!s.opened, "already opened");
        require(goodAnswer(answer), "wrong answer format");
        require(
            s.seal == sealOf(owner, name, tree, number, msg.sender, answer, salt), "this is not the answer you sealed"
        );
        s.answer = answer;
        s.opened = true;
    }

    // close counts the answers. Anyone can call it.
    function close(address owner, string calldata name, bytes32 tree) external returns (string memory) {
        (Round storage r,) = current(owner, name, tree);
        Circle storage c = circles[circleKey(owner, name)];
        require(phase(r) == 2, "this round is not over");
        r.closed = true;
        r.closedAt = uint64(block.timestamp);
        uint256 n = r.seats.length;
        bool found;
        for (uint256 i = 0; i < n && !found; i++) {
            if (r.seats[i].opened && count(r, r.seats[i].answer) >= NEED) {
                r.result = r.seats[i].answer;
                found = true;
            }
        }
        if (!found) {
            r.state = NO_AGREEMENT;
        } else if (same(r.result, NOTHING)) {
            r.state = SEEN_NOTHING;
        } else {
            r.state = ALERT;
            c.alerts++;
            remember(owner, name, tree);
        }
        // Someone who sealed an answer and then hid it pays those who spoke.
        uint256 hidden;
        uint256 spoke;
        if (n >= NEED) {
            for (uint256 i = 0; i < n; i++) {
                if (r.seats[i].opened) spoke++;
                else hidden++;
            }
        }
        if (n >= NEED && spoke > 0 && hidden > 0) {
            address[] memory who = new address[](spoke);
            uint256 k;
            for (uint256 i = 0; i < n; i++) {
                if (r.seats[i].opened) who[k++] = r.seats[i].who;
            }
            share(who, hidden * c.bond);
        }
        for (uint256 i = 0; i < n; i++) {
            Seat storage s = r.seats[i];
            bool stays = r.state == ALERT && s.opened && same(s.answer, r.result);
            bool lost = n >= NEED && spoke > 0 && !s.opened;
            if (!stays && !lost) credit_(s.who, c.bond);
        }
        r.bondsHeld = r.state == ALERT;
        if (r.state == ALERT) attest(r, owner, name, tree);
        string memory st = stateName(r.state);
        emit Result(owner, name, tree, st, r.result);
        return st;
    }

    // release gives their bonds back to the witnesses of an old alert.
    function release(address owner, string calldata name, bytes32 tree) external {
        (Round storage r,) = current(owner, name, tree);
        require(r.bondsHeld, "no bond is held");
        require(!r.challenged || r.challenge.over != 0, "a challenge is open");
        require(block.timestamp >= r.closedAt + HOLD, "the bonds are still held");
        refund(r, circles[circleKey(owner, name)].bond);
    }

    // challenge asks the arbiters to look again. It costs three bonds, returned
    // unless the arbiters uphold the alert. reason is the fingerprint of a text.
    function challenge(address owner, string calldata name, bytes32 tree, bytes32 reason) external payable {
        (Round storage r,) = current(owner, name, tree);
        Circle storage c = circles[circleKey(owner, name)];
        require(r.state == ALERT, "there is no alert to challenge");
        require(!r.challenged, "this alert was already challenged");
        require(reason != 0, "wrong reason fingerprint");
        require(!has(c.arbiters, msg.sender), "an arbiter cannot challenge");
        require(msg.value == 3 * c.bond, "send exactly three bonds");
        owed += msg.value;
        r.challenged = true;
        r.challenge.by = msg.sender;
        r.challenge.reason = reason;
        r.challenge.at = uint64(block.timestamp);
        emit Challenged(owner, name, tree, reason);
    }

    // judge is the vote of one arbiter: uphold, mistake (honest) or fraud.
    // Two equal votes decide. The alert stays during the whole challenge.
    function judge(address owner, string calldata name, bytes32 tree, string calldata vote)
        external
        returns (string memory)
    {
        (Round storage r,) = current(owner, name, tree);
        Circle storage c = circles[circleKey(owner, name)];
        require(r.challenged && r.challenge.over == 0, "no challenge is open");
        require(has(c.arbiters, msg.sender), "only an arbiter of this circle can judge");
        uint8 v = same(vote, "uphold") ? UPHOLD : same(vote, "mistake") ? MISTAKE : same(vote, "fraud") ? FRAUD : 0;
        require(v != 0, "vote uphold, mistake or fraud");
        require(block.timestamp < r.challenge.at + JUDGING, "the time to judge is over");
        require(r.challenge.vote[msg.sender] == 0, "you have already judged");
        r.challenge.vote[msg.sender] = v;
        uint256 n;
        for (uint256 i = 0; i < c.arbiters.length; i++) {
            if (r.challenge.vote[c.arbiters[i]] == v) n++;
        }
        if (n < 2) return "waiting";
        r.challenge.over = v;
        uint256 stake = 3 * c.bond;
        if (v == UPHOLD) {
            share(with(r, r.result), stake);
        } else {
            r.state = RETRACTED;
            credit_(r.challenge.by, stake);
            if (r.bondsHeld) {
                if (v == MISTAKE) {
                    refund(r, c.bond);
                } else {
                    r.bondsHeld = false;
                    credit_(r.challenge.by, with(r, r.result).length * c.bond);
                }
            }
            unattest(r);
        }
        emit Judged(owner, name, tree, vote);
        return vote;
    }

    // giveUp ends a challenge that the arbiters did not decide in time. The
    // alert stays, marked as disputed, and everybody gets their coins back.
    function giveUp(address owner, string calldata name, bytes32 tree) external {
        (Round storage r,) = current(owner, name, tree);
        require(r.challenged && r.challenge.over == 0, "no challenge is open");
        require(block.timestamp >= r.challenge.at + JUDGING, "the arbiters still have time");
        uint256 bond = circles[circleKey(owner, name)].bond;
        r.challenge.over = UNDECIDED;
        r.state = DISPUTED;
        credit_(r.challenge.by, 3 * bond);
        if (r.bondsHeld) refund(r, bond);
    }

    // withdraw sends you what this contract owes you.
    function withdraw() external returns (uint256 n) {
        n = credit[msg.sender];
        require(n > 0, "nothing to withdraw");
        credit[msg.sender] = 0;
        owed -= n;
        (bool ok,) = msg.sender.call{value: n}("");
        require(ok, "the transfer failed");
    }

    // ---- views ----

    // sealOf is what a witness locks first. salt must be random and secret.
    // sha256, so a page or a script can compute it without any library.
    function sealOf(
        address owner,
        string memory name,
        bytes32 tree,
        uint256 number,
        address who,
        string memory answer,
        bytes32 salt
    ) public view returns (bytes32) {
        return sha256(
            abi.encodePacked(
                "HONEYCLONE/SEAL/EVM/1",
                block.chainid,
                address(this),
                owner,
                sha256(bytes(name)),
                tree,
                number,
                who,
                sha256(bytes(answer)),
                salt
            )
        );
    }

    // check tells what one circle knows about a version of code: alert,
    // disputed, retracted, nothing, no agreement, testing or unknown. None of
    // them means safe.
    function check(address owner, string calldata name, bytes32 tree) public view returns (string memory) {
        Round[] storage list = rounds[fileKey(owner, name, tree)];
        if (list.length == 0) return "unknown";
        return stateName(list[list.length - 1].state);
    }

    // look gives the state and what the witnesses saw, for the command line.
    function look(address owner, string calldata name, bytes32 tree)
        external
        view
        returns (string memory state, string memory facts)
    {
        Round[] storage list = rounds[fileKey(owner, name, tree)];
        if (list.length == 0) return ("unknown", "");
        Round storage r = list[list.length - 1];
        return (stateName(r.state), r.result);
    }

    // blocked reports whether one of the circles has an alert. An undecided or
    // challenged alert still blocks: stopping is fast, reopening is slow.
    function blocked(address[] calldata owners, string[] calldata names, bytes32 tree) external view returns (bool) {
        require(owners.length == names.length, "one name for each owner");
        for (uint256 i = 0; i < owners.length; i++) {
            bytes32 s = keccak256(bytes(check(owners[i], names[i], tree)));
            if (s == keccak256("alert") || s == keccak256("disputed")) return true;
        }
        return false;
    }

    function hasCircle(address owner, string calldata name) external view returns (bool) {
        return circles[circleKey(owner, name)].exists;
    }

    function circle(address owner, string calldata name)
        external
        view
        returns (address[] memory witnesses, address[] memory arbiters, uint256 bond, uint256 alerts)
    {
        Circle storage c = findCircle(owner, name);
        return (c.witnesses, c.arbiters, c.bond, c.alerts);
    }

    // round gives the last round about a version of code.
    function round(address owner, string calldata name, bytes32 tree)
        external
        view
        returns (
            uint256 number,
            string memory phaseName,
            string memory state,
            string memory facts,
            address[] memory people,
            bool bondsHeld,
            uint256 closedAt,
            bytes32 uid
        )
    {
        Round[] storage list = rounds[fileKey(owner, name, tree)];
        require(list.length > 0, "nobody has tested this code here");
        Round storage r = list[list.length - 1];
        people = new address[](r.seats.length);
        for (uint256 i = 0; i < r.seats.length; i++) {
            people[i] = r.seats[i].who;
        }
        string[4] memory phases = [string("join"), "open", "ready", "closed"];
        return (list.length, phases[phase(r)], stateName(r.state), r.result, people, r.bondsHeld, r.closedAt, r.uid);
    }

    // challengeOf: who challenged, the vote that decided (0 none, 1 uphold,
    // 2 mistake, 3 fraud, 4 undecided) and when.
    function challengeOf(address owner, string calldata name, bytes32 tree)
        external
        view
        returns (bool open_, address by, bytes32 reason, uint8 over, uint256 at)
    {
        (Round storage r,) = current(owner, name, tree);
        return
            (
                r.challenged && r.challenge.over == 0,
                r.challenge.by,
                r.challenge.reason,
                r.challenge.over,
                r.challenge.at
            );
    }

    function recentCount() external view returns (uint256) {
        return recentAlerts.length;
    }

    // recent gives one of the last alerts; 0 is the newest.
    function recent(uint256 i)
        external
        view
        returns (address owner, string memory name, bytes32 tree, string memory state, string memory facts)
    {
        Ref storage x = recentAlerts[recentAlerts.length - 1 - i];
        Round[] storage list = rounds[fileKey(x.owner, x.name, x.tree)];
        Round storage r = list[list.length - 1];
        return (x.owner, x.name, x.tree, stateName(r.state), r.result);
    }

    // ---- inner rules ----

    // phase: 0 join, 1 open, 2 ready (to be closed), 3 closed.
    function phase(Round storage r) internal view returns (uint8) {
        uint256 n = r.seats.length;
        if (r.closed) return 3;
        if (n == MOST) return allOpen(r) || block.timestamp >= r.open + OPEN ? 2 : 1;
        if (block.timestamp < r.start + JOIN) return 0;
        if (n < NEED) return 2;
        if (allOpen(r) || block.timestamp >= r.start + JOIN + OPEN) return 2;
        return 1;
    }

    function allOpen(Round storage r) internal view returns (bool) {
        for (uint256 i = 0; i < r.seats.length; i++) {
            if (!r.seats[i].opened) return false;
        }
        return true;
    }

    function count(Round storage r, string memory answer) internal view returns (uint256 n) {
        for (uint256 i = 0; i < r.seats.length; i++) {
            if (r.seats[i].opened && same(r.seats[i].answer, answer)) n++;
        }
    }

    // with lists the people who opened this answer.
    function with(Round storage r, string memory answer) internal view returns (address[] memory out) {
        out = new address[](count(r, answer));
        uint256 k;
        for (uint256 i = 0; i < r.seats.length; i++) {
            if (r.seats[i].opened && same(r.seats[i].answer, answer)) out[k++] = r.seats[i].who;
        }
    }

    function blocks(Round storage r) internal view returns (bool) {
        return r.state == ALERT || r.state == DISPUTED;
    }

    function refund(Round storage r, uint256 bond) internal {
        r.bondsHeld = false;
        address[] memory who = with(r, r.result);
        for (uint256 i = 0; i < who.length; i++) {
            credit_(who[i], bond);
        }
    }

    // share splits n; the first people get the wei that do not divide.
    function share(address[] memory who, uint256 n) internal {
        uint256 each = n / who.length;
        uint256 rest = n % who.length;
        for (uint256 i = 0; i < who.length; i++) {
            credit_(who[i], each + (i < rest ? 1 : 0));
        }
    }

    function credit_(address who, uint256 n) internal {
        credit[who] += n;
    }

    // attest writes the alert in EAS. If EAS refuses, the alert still stands
    // here: the attestation is a copy for other apps, not the record.
    function attest(Round storage r, address owner, string calldata name, bytes32 tree) internal {
        if (address(eas) == address(0)) return;
        AttestationRequest memory req = AttestationRequest({
            schema: schema,
            data: AttestationRequestData({
                recipient: address(0),
                expirationTime: 0,
                revocable: true,
                refUID: 0,
                data: abi.encode(tree, owner, name, r.result),
                value: 0
            })
        });
        require(gasleft() > ATTEST_GAS + 50_000, "send more gas: the alert is also written in EAS");
        try eas.attest{gas: ATTEST_GAS}(req) returns (bytes32 uid) {
            r.uid = uid;
            emit Attested(tree, uid);
        } catch {
            emit AttestationFailed(tree);
        }
    }

    function unattest(Round storage r) internal {
        if (r.uid == 0) return;
        require(gasleft() > REVOKE_GAS + 50_000, "send more gas: the attestation is also revoked in EAS");
        try eas.revoke{gas: REVOKE_GAS}(
            RevocationRequest({schema: schema, data: RevocationRequestData({uid: r.uid, value: 0})})
        ) {}
            catch {}
    }

    function remember(address owner, string calldata name, bytes32 tree) internal {
        if (recentAlerts.length == 20) {
            for (uint256 i = 1; i < 20; i++) {
                recentAlerts[i - 1] = recentAlerts[i];
            }
            recentAlerts.pop();
        }
        recentAlerts.push(Ref({owner: owner, name: name, tree: tree}));
    }

    function current(address owner, string calldata name, bytes32 tree) internal view returns (Round storage, uint256) {
        findCircle(owner, name);
        Round[] storage list = rounds[fileKey(owner, name, tree)];
        require(list.length > 0, "nobody has tested this code here");
        return (list[list.length - 1], list.length);
    }

    function seatOf(Round storage r, address who) internal view returns (Seat storage) {
        for (uint256 i = 0; i < r.seats.length; i++) {
            if (r.seats[i].who == who) return r.seats[i];
        }
        revert("you are not in this round");
    }

    function findCircle(address owner, string calldata name) internal view returns (Circle storage c) {
        c = circles[circleKey(owner, name)];
        require(c.exists, "no such circle");
    }

    function circleKey(address owner, string memory name) internal pure returns (bytes32) {
        return keccak256(abi.encode(owner, name));
    }

    function fileKey(address owner, string memory name, bytes32 tree) internal pure returns (bytes32) {
        return keccak256(abi.encode(owner, name, tree));
    }

    function stateName(uint8 s) internal pure returns (string memory) {
        string[6] memory names = [string("testing"), "nothing", "no agreement", "alert", "disputed", "retracted"];
        return names[s];
    }

    // goodAnswer accepts a short list of facts, such as "read:.ssh/id_ed25519".
    // The few allowed characters cannot break a page or a JSON text.
    function goodAnswer(string calldata s) internal pure returns (bool) {
        bytes calldata b = bytes(s);
        if (b.length == 0 || b.length > 200) return false;
        for (uint256 i = 0; i < b.length; i++) {
            bytes1 c = b[i];
            bool ok = (c >= "a" && c <= "z") || (c >= "0" && c <= "9") || c == "." || c == "/" || c == ":" || c == ","
                || c == "-" || c == "_";
            if (!ok) return false;
        }
        return true;
    }

    function slug(string calldata s) internal pure returns (bool) {
        bytes calldata b = bytes(s);
        for (uint256 i = 0; i < b.length; i++) {
            bytes1 c = b[i];
            if (!((c >= "a" && c <= "z") || (c >= "0" && c <= "9") || c == "-")) return false;
        }
        return true;
    }

    function distinct(address[] calldata list) internal pure {
        for (uint256 i = 0; i < list.length; i++) {
            require(list[i] != address(0), "wrong address");
            for (uint256 j = 0; j < i; j++) {
                require(list[i] != list[j], "the same address twice");
            }
        }
    }

    function has(address[] storage list, address x) internal view returns (bool) {
        for (uint256 i = 0; i < list.length; i++) {
            if (list[i] == x) return true;
        }
        return false;
    }

    function listed(address[] calldata list, address x) internal pure returns (bool) {
        for (uint256 i = 0; i < list.length; i++) {
            if (list[i] == x) return true;
        }
        return false;
    }

    function same(string memory a, string memory b) internal pure returns (bool) {
        return keccak256(bytes(a)) == keccak256(bytes(b));
    }
}
