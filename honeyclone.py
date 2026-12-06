"""Honeyclone on the command line: test an unknown project before you open it.

    python3 honeyclone.py https://github.com/name/project
    python3 honeyclone.py ./some/folder
    python3 honeyclone.py --private https://github.com/me/secret-project

Any public git link works (GitHub, GitLab, Codeberg...). --private lets git
use the access already set up on this computer, for the download only.

Shows each step as it ends, and the first verdict as soon as one machine has
finished. Nothing from the project runs on this computer.
"""
import json, sys, time
import vm

WORDS = {"now": "today", "skip": "today, long waits cut short", "win": "as if on Windows", "mac": "as if on a Mac", "soon": "in a few weeks", "far": "in months to 3 years"}
SAY = {"CAUGHT": "CAUGHT: this code touched or sent a fake secret.",
       "NOTHING SEEN": "NOTHING SEEN: no bait was touched. This does not mean the code is safe.",
       "NOT TESTED": "NOT TESTED: some of the project could not be run, so we say nothing."}


def main(source, private=False):
    start = time.time()
    print(f"Testing {source}", flush=True)

    def step(name, r):
        t = round(time.time() - start)
        if name == "progress":
            if r["done"] % 100 == 0 or r["done"] == r["total"]:
                print(f"[{t:3}s] packages downloaded and checked: {r['done']} of {r['total']}", flush=True)
            return
        if name == "fetched":
            extra = f", {r['packages']} npm and {r['wheels']} Python packages checked" if r.get("packages") or r.get("wheels") else ""
            print(f"[{t:3}s] code fetched{', fingerprint ' + r['tree'][:12] if r.get('tree') else ''}{extra}", flush=True)
            for n in r.get("missing", []):
                print(f"        not brought: {n}", flush=True)
        else:
            print(f"[{t:3}s] machine {WORDS.get(name, name):30} {r['verdict']}" + (f"  ({', '.join(r['opened'])})" if r.get("opened") else ""), flush=True)

    r = vm.scan(source, on_pass=step, private=private)
    print()
    print(SAY.get(r["verdict"], r["verdict"]))
    if r.get("why"):
        print("Notes:", r["why"])
    if r.get("tree"):
        print(f"Code fingerprint: {r['tree']}")
        print(f"Facts for witnesses: {r['facts']}")
    print(f"Total: {round(time.time() - start)} s")
    json.dump(r, open("last-scan.json", "w"), indent=1)
    return 2 if r["verdict"] == "CAUGHT" else 0


if __name__ == "__main__":
    args = sys.argv[1:]
    private = "--private" in args
    args = [a for a in args if a != "--private"]
    if len(args) != 1:
        print(__doc__)
        sys.exit(1)
    sys.exit(main(args[0], private))
