"""Tests each chosen sample in the sealed machine. One line of JSON per
sample in ~/hc-samples/results.jsonl; a second run goes on where it stopped.
Arg: how many samples at most (default all). HC_PICK / HC_OUT choose other
list and result files (names inside ~/hc-samples)."""
import json, os, sys, time
sys.path.insert(0, os.getcwd())
import vm

H = os.path.expanduser("~/hc-samples")
PICK, OUT = os.environ.get("HC_PICK", "pick.txt"), os.environ.get("HC_OUT", "results.jsonl")
done = set()
if os.path.exists(f"{H}/{OUT}"):
    done = {json.loads(l)["path"] for l in open(f"{H}/{OUT}") if l.strip()}
todo = [p for p in open(f"{H}/{PICK}").read().split() if p not in done and os.path.exists(f"{H}/repo/{p}")]
todo = todo[: int(sys.argv[1])] if len(sys.argv) > 1 else todo
print(f"{len(done)} done before, {len(todo)} to test", flush=True)
for n, p in enumerate(todo, 1):
    t = time.time()
    try:
        r = vm.scan_sample(f"{H}/repo/{p}")
    except Exception as e:
        r = {"verdict": "ERROR", "facts": repr(e)[:200], "passes": {}}
    first = next(iter(r["passes"].values()), {})
    line = {"path": p, "kind": "/".join(p.split("/")[1:3]), "verdict": r["verdict"], "facts": r["facts"], "suspect": r.get("suspect", []),
            "contacts": sorted({c for x in r["passes"].values() for c in x.get("contacts", [])})[:8],
            "names": sorted({c for x in r["passes"].values() for c in x.get("names", [])})[:12], "notes": r.get("notes", [])[:6],
            "partial": sorted({c for x in r["passes"].values() for c in x.get("partial", [])})[:6],
            "ran": [c[:80] for c in first.get("ran", [])][:8], "out": first.get("output", "")[-600:], "seconds": round(time.time() - t), "fetch_seconds": r.get("fetch_seconds"), "packages": r.get("packages")}
    open(f"{H}/{OUT}", "a").write(json.dumps(line) + "\n")
    print(f"{n:4} {line['verdict']:13} {line['seconds']:4}s (fetch {line['fetch_seconds']}s, {line['packages']} pkgs) {p.split('/')[1]:5} {p.split('/')[3][:40]:40} {line['facts'][:50]} {','.join(line['suspect'])[:90]} {','.join(line['names'])[:50]}", flush=True)
print("#### done", flush=True)
