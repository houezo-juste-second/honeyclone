package gate

import (
	"strings"
	"testing"

	"gno.land/p/honeyclone/witness"
	"gno.land/p/nt/testutils/v0"
	"chain"
	"gno.land/r/honeyclone/alerts"
)

const tree = "2222222222222222222222222222222222222222"

func TestLateAlertBlocksTheProject(cur realm, t *testing.T) {
	boss := testutils.TestAddress("boss")
	w := []address{}
	list := []string{}
	for _, n := range []string{"w0", "w1", "w2", "w3", "w4"} {
		a := testutils.TestAddress(n)
		w = append(w, a)
		list = append(list, a.String())
	}
	arb := testutils.TestAddress("a0").String() + "," + testutils.TestAddress("a1").String() + "," + testutils.TestAddress("a2").String()
	testing.SetRealm(testing.NewUserRealm(boss))
	testing.SetOriginSend(nil)
	cid := alerts.CreateCircle(cross(cur), "hack", strings.Join(list, ","), arb, 10)
	id := OpenDesk(cross(cur), "event", cid)
	Submit(cross(cur), id, tree)
	if !strings.Contains(Projects(id), `"blocked":false`) {
		t.Fatal(Projects(id))
	}
	salt := strings.Repeat("ab", 32)
	for _, a := range w {
		testing.SetRealm(testing.NewUserRealm(a))
		testing.IssueCoins(chain.PackageAddress("gno.land/r/honeyclone/alerts"), chain.Coins{{"ugnot", 10}})
		testing.SetOriginSend(chain.Coins{{"ugnot", 10}})
		alerts.Join(cross(cur), cid, tree, witness.Seal("gno.land/r/honeyclone/alerts", cid, tree, 1, a.String(), "read:x", salt))
	}
	testing.SetOriginSend(nil)
	for _, a := range w {
		testing.SetRealm(testing.NewUserRealm(a))
		testing.SetOriginSend(nil)
		alerts.Open(cross(cur), cid, tree, "read:x", salt)
	}
	alerts.Close(cross(cur), cid, tree)
	if !strings.Contains(Projects(id), `"blocked":true`) || !strings.Contains(Render(id), "BLOCKED") {
		t.Fatal("the late alert must show")
	}
	testing.SetRealm(testing.NewUserRealm(boss))
	testing.SetOriginSend(nil)
	for _, c := range []struct{ why, tree string }{{"blocked", tree}, {"fingerprint", "main"}} {
		r := revive(func() { Submit(cross(cur), id, c.tree) })
		if s, ok := r.(string); !ok || !strings.Contains(s, c.why) {
			t.Fatalf("got %v, expected %s", r, c.why)
		}
	}
	if r := revive(func() { OpenDesk(cross(cur), "other", "nobody:x") }); r == nil {
		t.Fatal("unknown circle accepted")
	}
}
