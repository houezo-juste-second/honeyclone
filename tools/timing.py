"""One machine, today, with the time of each step: python3 tools/timing.py <link>"""
import shutil, sys, tempfile, time
import fetch, vm

out = tempfile.mkdtemp()
t = time.time()
info = fetch.bring(sys.argv[1], out)
print("fetch", round(time.time() - t, 1), "s,", info["packages"], "packages", flush=True)
disk = vm.pack(out)
t = time.time()
r = vm.boot_disk(disk, sys.argv[2] if len(sys.argv) > 2 else "now", 900)
print("machine", round(time.time() - t, 1), "s, inside", r.get("inside_seconds"), r["verdict"], r.get("partial"))
for k, v in (r.get("took") or {}).items():
    print(f"   {v:6} {k}")
shutil.rmtree(out)
print("   out:", " | ".join(r.get("output", "").strip().splitlines()[-6:])[:700])
