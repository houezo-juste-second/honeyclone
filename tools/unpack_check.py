"""Unpacks a project like the machine does, without running anything, and
shows which commands get linked. Usage: python3 tools/unpack_check.py <link>"""
import os, sys, json, tarfile, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
src = open(os.path.join(sys.path[0], "guest.py")).read().split("\ndef main")[0].replace('sys.path.insert(0, "/")', "")
g = {"__name__": "g"}
exec(compile(src, "guest", "exec"), g)
import fetch
out = tempfile.mkdtemp(); fetch.bring(sys.argv[1], out)
to = tempfile.mkdtemp() + "/repo"; os.mkdir(to)
with tarfile.open(out + "/repo.tar") as t:
    t.extractall(to, filter=g["npm_modes"])
for n, place in enumerate(json.load(open(out + "/places.json"))):
    d = f"{to}/{place}"; os.makedirs(d, exist_ok=True)
    with tarfile.open(f"{out}/p{n}.tgz") as t:
        for i in t:
            if "/" in i.name:
                i.name = i.name.split("/", 1)[1]; t.extract(i, d, filter=g["npm_modes"])
for where, target in json.load(open(out + "/links.json")):
    os.makedirs(os.path.dirname(f"{to}/{where}"), exist_ok=True)
    os.symlink(os.path.relpath(f"{to}/{target}", os.path.dirname(f"{to}/{where}")), f"{to}/{where}")
print("links", json.load(open(out + "/links.json")))
g["link_bins"](to)
for b in (to + "/node_modules/.bin", to + "/apps/web/node_modules/.bin"):
    print(b[len(to):], sorted(os.listdir(b))[:40] if os.path.isdir(b) else "none")
