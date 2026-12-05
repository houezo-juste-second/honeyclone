"""Real projects in the machines, with a one-line summary each."""
import sys, time
import vm

for url in sys.argv[1:]:
    t = time.time()
    try:
        r = vm.scan(url)
    except Exception as e:
        print(f"{url[19:]:32} ERROR {e!r}"[:300], flush=True)
        continue
    p = next(iter(r.get("passes", {}).values()), {})
    print(f"{url[19:]:32} {r['verdict']:13} {round(time.time()-t)}s pk={r.get('packages')} node={p.get('node')} why={r.get('why')} partial={r.get('partial')} ran={p.get('ran', [])[:6]}"[:900], flush=True)
    print("    out:", " | ".join(p.get("output", "").strip().splitlines()[-4:])[:400], flush=True)
