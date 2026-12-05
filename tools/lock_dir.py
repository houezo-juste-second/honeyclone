"""Lock reader on a folder already on disk: python3 tools/lock_dir.py <folder>"""
import collections, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import lockfiles

root = sys.argv[1]
dirs = [os.path.relpath(d, root).replace(os.sep, "/") for d, ds, fs in os.walk(root) if ".git" not in d and "node_modules" not in d][1:]


def read(p):
    if p == "<dirs>":
        return dirs
    try:
        with open(os.path.join(root, p), encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return None


pkg = lockfiles.load_json(read("package.json"))
print("workspaces", lockfiles.workspaces(read, pkg))
p, l, t = lockfiles.read_lock(read, pkg)
print(len(p), "packages,", t, "links", l)
print("depth", dict(collections.Counter(k.count("node_modules") for k in p)))
print("most copies", collections.Counter(k.rsplit("node_modules/", 1)[1] for k in p).most_common(5))
print("no sha512", sum(1 for v in p.values() if "sha512-" not in str(v.get("integrity"))), "| not registry", [k for k, v in p.items() if not str(v.get("resolved", "")).startswith(lockfiles.REGISTRY)][:5])
