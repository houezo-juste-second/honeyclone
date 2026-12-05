package alerts

import (
	"chain"
	"chain/banker"
	"strings"
	"testing"

	"gno.land/p/honeyclone/witness"
	"gno.land/p/nt/avl/v0"
	"gno.land/p/nt/testutils/v0"
)

const (
	path = "gno.land/r/honeyclone/alerts"
	tree = "1111111111111111111111111111111111111111"
	fact = "read:.config/wallet/seed.txt"
	bond = int64(1000)
)

var (
	boss = testutils.TestAddress("boss")
	w    = []address{testutils.TestAddress("w0"), testutils.TestAddress("w1"), testutils.TestAddress("w2"), testutils.TestAddress("w3"), testutils.TestAddress("w4"), testutils.TestAddress("w5")}
	a    = []address{testutils.TestAddress("a0"), testutils.TestAddress("a1"), testutils.TestAddress("a2")}
	dev  = testutils.TestAddress("dev")
	cid  = boss.String() + ":hack"
	salt = strings.Repeat("ab", 32)
	why  = strings.Repeat("cd", 32)
)

func csv(l []address) string {
	out := []string{}
	for _, x := range l {
		out = append(out, x.String())
	}
	return strings.Join(out, ",")
}

// coins gives the realm what the caller "sent" and says so.
func coins(n int64) {
	if n == 0 {
		testing.SetOriginSend(nil)
		return
	}
	testing.IssueCoins(chain.PackageAddress(path), chain.Coins{{"ugnot", n}})
	testing.SetOriginSend(chain.Coins{{"ugnot", n}})
}

func refused(t *testing.T, reason string, f func()) {
	t.Helper()
	r := revive(f)
	if r == nil {
		t.Fatal("accepted, expected: " + reason)
	}
	if m, ok := r.(string); !ok || !strings.Contains(m, reason) {
		t.Fatalf("got %v, expected %s", r, reason)
	}
}

// safe checks that the realm can pay everybody.
func safe(t *testing.T) {
	t.Helper()
	sum := int64(0)
	credits.Iterate("", "", func(_ string, v any) bool { sum += v.(int64); return false })
	have := banker.NewReadonlyBanker().GetCoin(chain.PackageAddress(path), "ugnot")
	if sum > owed || have < owed {
		t.Fatalf("credits %d, owed %d, coins %d", sum, owed, have)
	}
}

func begin(cur realm) {
	circles, files, credits, owed, recent = avl.NewTree(), avl.NewTree(), avl.NewTree(), 0, nil
	testing.SetRealm(testing.NewUserRealm(boss))
	coins(0)
	CreateCircle(cross(cur), "hack", csv(w), csv(a), bond)
}

func join(cur realm, i int, answer string) {
	testing.SetRealm(testing.NewUserRealm(w[i]))
	coins(bond)
	n := 1
	if files.Has(cid + "|" + tree) {
		f := files.Get(cid + "|" + tree).(*file)
		n = len(f.rounds)
		if f.last().Phase(now()) == "closed" {
			n++
		}
	}
	Join(cross(cur), cid, tree, witness.Seal(path, cid, tree, n, w[i].String(), answer, salt))
}

func open(cur realm, i int, answer string) {
	testing.SetRealm(testing.NewUserRealm(w[i]))
	coins(0)
	Open(cross(cur), cid, tree, answer, salt)
}

func wait(hours int) { testing.SkipHeights(int64(hours) * 720) } // 5 s a block

func end(cur realm) string {
	testing.SetRealm(testing.NewUserRealm(dev))
	coins(0)
	return Close(cross(cur), cid, tree)
}

func alert(cur realm) {
	begin(cur)
	for i := 0; i < 3; i++ {
		join(cur, i, fact)
	}
	wait(24)
	for i := 0; i < 3; i++ {
		open(cur, i, fact)
	}
	end(cur)
}

func challenged(cur realm) {
	testing.SetRealm(testing.NewUserRealm(dev))
	coins(3 * bond)
	Challenge(cross(cur), cid, tree, why)
}

func judge(cur realm, i int, v string) string {
	testing.SetRealm(testing.NewUserRealm(a[i]))
	coins(0)
	return Judge(cross(cur), cid, tree, v)
}

func release(cur realm) {
	testing.SetRealm(testing.NewUserRealm(dev))
	coins(0)
	Release(cross(cur), cid, tree)
}

func TestAlert(cur realm, t *testing.T) {
	alert(cur)
	if Check(cid, tree) != "alert" || !Blocked("x,"+cid, tree) || Blocked("x", tree) || Check(cid, "zz") != "unknown" {
		t.Fatal("check")
	}
	if !strings.Contains(Code(cid, tree), fact) || !strings.Contains(Render(""), fact) || !strings.Contains(Render(cid+"|"+tree), "alert") || !strings.Contains(Render("x"), "does not mean") || !strings.Contains(Recent(), tree) {
		t.Fatal("views")
	}
	safe(t)
	if owed != 3*bond || Credit(w[0].String()) != 0 {
		t.Fatal("bonds must be held")
	}
	refused(t, "still held", func() { release(cur) })
	refused(t, "already an alert", func() { join(cur, 3, fact) })
	wait(7 * 24)
	release(cur)
	refused(t, "no bond", func() { release(cur) })
	testing.SetRealm(testing.NewUserRealm(w[0]))
	coins(0)
	if Withdraw(cross(cur)) != bond || banker.NewReadonlyBanker().GetCoin(w[0], "ugnot") != bond {
		t.Fatal("withdraw")
	}
	refused(t, "nothing to withdraw", func() { Withdraw(cross(cur)) })
	if Check(cid, tree) != "alert" {
		t.Fatal("an alert stays after the bonds leave")
	}
	safe(t)
}

func TestNoAgreementThenNewRound(cur realm, t *testing.T) {
	begin(cur)
	join(cur, 0, fact)
	join(cur, 1, fact)
	join(cur, 2, witness.Nothing)
	if Check(cid, tree) != "testing" {
		t.Fatal("testing")
	}
	wait(24)
	refused(t, "not the answer", func() { open(cur, 2, fact) })
	open(cur, 0, fact)
	open(cur, 1, fact)
	open(cur, 2, witness.Nothing)
	if end(cur) != "no agreement" || Blocked(cid, tree) || Credit(w[2].String()) != bond {
		t.Fatal("honest people get their bond back")
	}
	for i := 3; i < 6; i++ {
		join(cur, i, fact)
	}
	wait(24)
	for i := 3; i < 6; i++ {
		open(cur, i, fact)
	}
	if end(cur) != "alert" {
		t.Fatal("second round")
	}
	safe(t)
}

func TestNothingIsNotSafe(cur realm, t *testing.T) {
	begin(cur)
	for i := 0; i < 3; i++ {
		join(cur, i, witness.Nothing)
	}
	wait(24)
	for i := 0; i < 3; i++ {
		open(cur, i, witness.Nothing)
	}
	if end(cur) != "nothing" || Blocked(cid, tree) || owed != 3*bond || Credit(w[1].String()) != bond {
		t.Fatal("nothing")
	}
	join(cur, 4, fact) // a new round is always possible
	safe(t)
}

func TestHidingCosts(cur realm, t *testing.T) {
	begin(cur)
	for i := 0; i < 5; i++ {
		join(cur, i, fact)
	}
	refused(t, "nobody can join", func() { join(cur, 5, fact) })
	for i := 0; i < 3; i++ {
		open(cur, i, fact)
	}
	refused(t, "not over", func() { end(cur) })
	wait(24)
	if end(cur) != "alert" {
		t.Fatal("alert")
	}
	// two lost bonds, 2000, for three people
	if Credit(w[0].String()) != 667 || Credit(w[1].String()) != 667 || Credit(w[2].String()) != 666 || Credit(w[3].String()) != 0 {
		t.Fatal("share")
	}
	safe(t)
}

func TestNobodySpeaks(cur realm, t *testing.T) {
	begin(cur)
	for i := 0; i < 3; i++ {
		join(cur, i, fact)
	}
	wait(48)
	if end(cur) != "no agreement" || Credit(w[0].String()) != bond {
		t.Fatal("all refunded")
	}
	begin(cur)
	join(cur, 0, fact)
	wait(24)
	if end(cur) != "no agreement" || Credit(w[0].String()) != bond {
		t.Fatal("alone, refunded")
	}
	safe(t)
}

func TestUphold(cur realm, t *testing.T) {
	alert(cur)
	challenged(cur)
	refused(t, "already challenged", func() { challenged(cur) })
	wait(7*24 - 1)
	refused(t, "challenge is open", func() { release(cur) })
	if judge(cur, 0, "uphold") != "waiting" || !Blocked(cid, tree) {
		t.Fatal("one vote")
	}
	refused(t, "already judged", func() { judge(cur, 0, "uphold") })
	if judge(cur, 1, "uphold") != "uphold" || Check(cid, tree) != "alert" || Credit(w[0].String()) != bond || Credit(dev.String()) != 0 {
		t.Fatal("uphold")
	}
	refused(t, "no challenge is open", func() { judge(cur, 2, "fraud") })
	wait(1)
	release(cur)
	if Credit(w[0].String()) != 2*bond {
		t.Fatal("bond and share")
	}
	safe(t)
}

func TestFraud(cur realm, t *testing.T) {
	alert(cur)
	challenged(cur)
	judge(cur, 0, "fraud")
	judge(cur, 1, "mistake")
	judge(cur, 2, "fraud")
	if Check(cid, tree) != "retracted" || Blocked(cid, tree) || Credit(dev.String()) != 6*bond || Credit(w[0].String()) != 0 {
		t.Fatal("fraud")
	}
	refused(t, "no bond", func() { release(cur) })
	refused(t, "no alert", func() { challenged(cur) })
	safe(t)
}

func TestHonestMistake(cur realm, t *testing.T) {
	alert(cur)
	challenged(cur)
	judge(cur, 0, "mistake")
	judge(cur, 1, "mistake")
	if Check(cid, tree) != "retracted" || Credit(dev.String()) != 3*bond || Credit(w[0].String()) != bond {
		t.Fatal("nobody pays for an honest mistake")
	}
	safe(t)
}

func TestLateChallengeCannotTakeReturnedBonds(cur realm, t *testing.T) {
	alert(cur)
	wait(7 * 24)
	release(cur)
	challenged(cur)
	judge(cur, 0, "fraud")
	judge(cur, 1, "fraud")
	if Check(cid, tree) != "retracted" || Credit(dev.String()) != 3*bond || Credit(w[0].String()) != bond {
		t.Fatal("late fraud")
	}
	safe(t)
}

func TestArbitersDoNotDecide(cur realm, t *testing.T) {
	alert(cur)
	challenged(cur)
	judge(cur, 0, "fraud")
	judge(cur, 1, "uphold")
	judge(cur, 2, "mistake")
	give := func() {
		testing.SetRealm(testing.NewUserRealm(dev))
		coins(0)
		GiveUp(cross(cur), cid, tree)
	}
	refused(t, "still have time", give)
	wait(7 * 24)
	refused(t, "time to judge is over", func() { judge(cur, 0, "fraud") })
	give()
	if Check(cid, tree) != "disputed" || !Blocked(cid, tree) || Credit(dev.String()) != 3*bond || Credit(w[0].String()) != bond {
		t.Fatal("a disputed alert still blocks")
	}
	refused(t, "no challenge is open", give)
	safe(t)
}

func TestWrongPeople(cur realm, t *testing.T) {
	begin(cur)
	testing.SetRealm(testing.NewUserRealm(dev))
	coins(bond)
	refused(t, "only a witness", func() { Join(cross(cur), cid, tree, why) })
	coins(0)
	refused(t, "no such circle", func() { Close(cross(cur), "x", tree) })
	refused(t, "nobody has tested", func() { Close(cross(cur), cid, tree) })
	refused(t, "wrong address", func() { CreateCircle(cross(cur), "abc", "x,y,z", csv(a), bond) })
	refused(t, "cannot be a witness", func() { CreateCircle(cross(cur), "abc", csv(w), csv(w[:3]), bond) })
	refused(t, "3 arbiters", func() { CreateCircle(cross(cur), "abc", csv(w), csv(a[:2]), bond) })
	refused(t, "3 to 25", func() { CreateCircle(cross(cur), "abc", csv(w[:2]), csv(a), bond) })
	refused(t, "same address twice", func() { CreateCircle(cross(cur), "abc", csv(w)+","+w[0].String(), csv(a), bond) })
	refused(t, "letters", func() { CreateCircle(cross(cur), "A|b", csv(w), csv(a), bond) })
	refused(t, "wrong bond", func() { CreateCircle(cross(cur), "abc", csv(w), csv(a), 0) })
	testing.SetRealm(testing.NewUserRealm(w[0]))
	coins(bond - 1)
	refused(t, "exactly the bond", func() { Join(cross(cur), cid, tree, why) })
	coins(bond)
	refused(t, "fingerprint", func() { Join(cross(cur), cid, "main", why) })
	refused(t, "takes no coins", func() { Withdraw(cross(cur)) })
	testing.SetOriginSend(chain.Coins{{"other", bond}})
	refused(t, "ugnot only", func() { Join(cross(cur), cid, tree, why) })
	testing.SetRealm(testing.NewCodeRealm("gno.land/r/x/y"))
	coins(0)
	refused(t, "wallet", func() { Close(cross(cur), cid, tree) })
}
