package witness

import (
	"strconv"
	"strings"
	"testing"
)

var tt = Times{Join: 100, Open: 100}

const salt = "00"

func sl(who, a string) string { return Seal("r", "c", "t", 1, who, a, salt) }

func refused(t *testing.T, why string, f func()) {
	t.Helper()
	defer func() {
		r := recover()
		if r == nil {
			t.Fatal("accepted, expected: " + why)
		}
		if s, ok := r.(string); !ok || !strings.Contains(s, why) {
			t.Fatalf("got %v, expected %s", r, why)
		}
	}()
	f()
}

func round(n int) *Round {
	r := New(tt, 0)
	for i := 0; i < n; i++ {
		w := "w" + strconv.Itoa(i)
		r.Join(w, sl(w, "read:a"), 1)
	}
	return r
}

func TestThreeEqualAnswers(t *testing.T) {
	r := round(3)
	refused(t, "cannot be opened", func() { r.Open("w0", "read:a", sl("w0", "read:a"), 99) })
	for i := 0; i < 3; i++ {
		w := "w" + strconv.Itoa(i)
		refused(t, "not over", func() { r.Close(100) })
		r.Open(w, "read:a", sl(w, "read:a"), 100)
	}
	if r.Close(101) != "read:a" || r.Phase(101) != "closed" || len(r.With("read:a")) != 3 {
		t.Fatal("result")
	}
	refused(t, "not over", func() { r.Close(102) })
}

func TestTwoAreNotEnough(t *testing.T) {
	r := round(2)
	if r.Phase(100) != "ready" || r.Close(100) != "" {
		t.Fatal("two people made a result")
	}
	r = round(3)
	r.Open("w0", "read:a", sl("w0", "read:a"), 100)
	r.Open("w1", "read:a", sl("w1", "read:a"), 100)
	refused(t, "not over", func() { r.Close(199) })
	if r.Close(200) != "" || len(r.With("")) != 1 {
		t.Fatal("two answers made a result")
	}
}

func TestNobodyCanChangeOrCopy(t *testing.T) {
	r := New(tt, 0)
	r.Join("a", sl("a", "read:a"), 0)
	refused(t, "already used", func() { r.Join("b", sl("a", "read:a"), 1) })
	refused(t, "already joined", func() { r.Join("a", sl("a", "x"), 1) })
	r.Join("b", sl("b", Nothing), 1)
	r.Join("c", sl("c", "read:a"), 99)
	refused(t, "nobody can join", func() { r.Join("d", sl("d", "x"), 100) })
	refused(t, "not the answer", func() { r.Open("b", "read:a", sl("b", "read:a"), 100) })
	refused(t, "not the answer", func() { r.Open("b", "read:a", sl("a", "read:a"), 100) })
	refused(t, "not in this round", func() { r.Open("d", "read:a", sl("d", "read:a"), 100) })
	r.Open("b", Nothing, sl("b", Nothing), 100)
	refused(t, "already opened", func() { r.Open("b", Nothing, sl("b", Nothing), 100) })
	r.Open("a", "read:a", sl("a", "read:a"), 100)
	r.Open("c", "read:a", sl("c", "read:a"), 100)
	if r.Close(100) != "" {
		t.Fatal("no agreement expected")
	}
}

func TestFiveCloseTheDoorEarly(t *testing.T) {
	r := round(5)
	refused(t, "nobody can join", func() { r.Join("z", sl("z", "x"), 2) })
	r.Open("w0", "read:a", sl("w0", "read:a"), 2)
	r.Open("w1", "read:a", sl("w1", "read:a"), 2)
	r.Open("w2", "read:a", sl("w2", "read:a"), 2)
	refused(t, "not over", func() { r.Close(100) })
	if r.Close(101) != "read:a" || len(r.With("")) != 2 {
		t.Fatal("three of five")
	}
}

func TestWrongValues(t *testing.T) {
	refused(t, "wrong times", func() { New(Times{}, 0) })
	r := New(tt, 0)
	refused(t, "64 characters", func() { r.Join("a", "zz", 0) })
	refused(t, "already joined", func() { r.Join("", sl("", "x"), 0) })
	for _, s := range []string{"", "A", "a b", "a|b", "`", "<b>", "é", strings.Repeat("a", 201)} {
		if GoodAnswer(s) {
			t.Fatal("accepted " + s)
		}
	}
	if Seal("r", "c", "t", 1, "a", "b", "") == Seal("r", "c", "t", 1, "ab", "", "") || Seal("r", "c", "t", 1, "a", "b", "s") == Seal("r", "c", "t", 11, "a", "b", "s") {
		t.Fatal("two answers share a seal")
	}
}

func TestThousandRandomRounds(t *testing.T) {
	seed := uint64(20261204)
	next := func(m uint64) int {
		seed ^= seed << 13
		seed ^= seed >> 7
		seed ^= seed << 17
		return int(seed % m)
	}
	answers, alerts, empty := []string{"read:a", "read:b", Nothing}, 0, 0
	for k := 0; k < 1000; k++ {
		r, n := New(tt, 0), next(6)
		real := []string{}
		for i := 0; i < n; i++ {
			a, w := answers[next(5)*next(2)%3], "w"+strconv.Itoa(i)
			r.Join(w, sl(w, a), int64(next(100)))
			real = append(real, a)
		}
		count := map[string]int{}
		if n >= Need {
			for i := range real {
				if next(6) > 0 {
					w := "w" + strconv.Itoa(i)
					r.Open(w, real[i], sl(w, real[i]), 100-int64(n/5)*50)
					count[real[i]]++
				}
			}
		}
		got := r.Close(400)
		if got != "" && count[got] < 3 {
			t.Fatal("result without three answers")
		}
		for _, a := range answers {
			if count[a] >= 3 && got != a {
				t.Fatal("three answers without result")
			}
		}
		if got == "" {
			empty++
		} else {
			alerts++
		}
	}
	if alerts < 100 || empty < 100 {
		t.Fatalf("did not travel enough: %d %d", alerts, empty)
	}
}
