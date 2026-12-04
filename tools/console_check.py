"""Runs one machine on a project and prints the machine's own console, where
unpacking errors are written. Usage: python3 tools/console_check.py <link>"""
import os, sys, glob, shutil, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import vm, fetch
keep = shutil.rmtree
shutil.rmtree = lambda p, *a, **k: None  # keep the console file
out = tempfile.mkdtemp(); fetch.bring(sys.argv[1], out)
r = vm.boot(out, "now", 200)
print("verdict", r["verdict"], r.get("ran"))
for c in sorted(glob.glob("/tmp/tmp*/console"), key=os.path.getmtime)[-1:]:
    print(open(c, errors="replace").read()[-3000:])
