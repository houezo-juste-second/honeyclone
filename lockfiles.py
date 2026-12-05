"""Reads the lock file of a JavaScript project, whatever tool wrote it, and
gives the list of packages in the shape of a recent package-lock.json:
{"node_modules/a": {"version", "resolved", "integrity", "os", "cpu"}, ...}.

package-lock.json (v1, v2, v3), npm-shrinkwrap.json, yarn.lock (yarn 1 and
yarn 2+), pnpm-lock.yaml (v5 to v9). The versions are those of the lock
file: nothing is chosen today. Where a lock file gives no sha512, the npm
registry gives it; the download is then checked against that.

Nothing here runs code from the project: lock files are read as text.
"""
import json, posixpath, re, urllib.parse

REGISTRY = "https://registry.npmjs.org/"
NAME = r"(?:@[a-z0-9~][\w.~-]*/)?[a-z0-9~_][\w.~-]*"


class Unusable(Exception):
    pass


def tarball(name, version):
    return f"{REGISTRY}{name}/-/{name.split('/')[-1]}-{version}.tgz"


def plain_version(v):
    """pnpm writes 1.2.3(react@18.0.0)(...) and yarn 2 npm:1.2.3."""
    v = str(v).split("(")[0].strip()
    return v.removeprefix("npm:")


# ---------------------------------------------------------------- workspaces

def workspaces(read, pkg):
    """Folders of the workspaces: npm and yarn read package.json, pnpm its
    own pnpm-workspace.yaml. read(path) gives a file of the project or None;
    list_dirs is given by the caller through read('<dirs>')."""
    pats = pkg.get("workspaces")
    if isinstance(pats, dict):
        pats = pats.get("packages")
    pats = [p for p in pats or [] if isinstance(p, str)]
    raw = read("pnpm-workspace.yaml")
    if raw:
        try:
            import yaml
            y = yaml.safe_load(raw) or {}
            pats += [p for p in y.get("packages") or [] if isinstance(p, str)]
        except Exception:
            pass
    dirs = read("<dirs>") or []
    found = []
    for p in pats:
        if p.startswith("!") or ".." in p.split("/"):
            continue
        rx = "^" + re.escape(p.strip("/").removeprefix("./")).replace(r"\*\*", ".*").replace(r"\*", "[^/]*") + "$"
        found += [d for d in dirs if re.match(rx, d) and read(d + "/package.json")]
    return sorted(set(found))[:200]


def load_json(raw):
    try:
        x = json.loads(raw)
        return x if isinstance(x, dict) else {}
    except (ValueError, TypeError, RecursionError):
        return {}


# ---------------------------------------------------------------- npm

def from_npm(raw):
    lock = load_json(raw)
    if isinstance(lock.get("packages"), dict):
        return {k: v for k, v in lock["packages"].items() if isinstance(v, dict)}
    if not isinstance(lock.get("dependencies"), dict):
        raise Unusable("package-lock.json")
    out = {}

    def walk(deps, at):  # lockfile v1: a nested tree that is already the layout
        for name, d in deps.items():
            if not isinstance(d, dict) or not re.fullmatch(NAME, name):
                continue
            path = f"{at}node_modules/{name}"
            out[path] = {"version": d.get("version"), "resolved": d.get("resolved"), "integrity": d.get("integrity")}
            if isinstance(d.get("dependencies"), dict):
                walk(d["dependencies"], path + "/")
    walk(lock["dependencies"], "")
    return out


# ---------------------------------------------------------------- graph -> layout

class Graph:
    """Packages and what each needs, then placed the way npm places them."""

    def __init__(self):
        self.info = {}   # (name, version) -> {"resolved", "integrity", "os", "cpu"}
        self.deps = {}   # (name, version) -> {name: version}
        self.roots = {}  # folder ("" or a workspace) -> {name: version}

    def layout(self):
        placed, out, queue = {}, {}, []
        # Like npm and yarn: the top folder holds the project's own choices,
        # then for every other name the version most packages need.
        for n, v in (self.roots.get("") or {}).items():
            if (n, v) in self.info:
                placed["node_modules/" + n] = (n, v)
        uses = {}
        for d in [*self.deps.values(), *self.roots.values()]:
            for n, v in d.items():
                uses[(n, v)] = uses.get((n, v), 0) + 1
        for (n, v), c in sorted(uses.items(), key=lambda x: -x[1]):
            if (n, v) in self.info and "node_modules/" + n not in placed:
                placed["node_modules/" + n] = (n, v)
        for folder, deps in self.roots.items():
            queue += [(folder, n, v) for n, v in sorted(deps.items())]
        seen = set()
        while queue:
            nxt = []
            for frm, name, ver in queue:
                if (name, ver) not in self.info:
                    continue
                at = self.place(placed, frm, name, ver)
                if at in seen:
                    continue
                seen.add(at)
                nxt += [(at, n, v) for n, v in sorted(self.deps.get((name, ver), {}).items())]
                if len(placed) > 5000:
                    raise Unusable("too many packages")
            queue = nxt
        for at, (name, ver) in placed.items():
            out[at] = dict(self.info[(name, ver)], version=ver)
        return out

    @staticmethod
    def parent(d):
        if not d:
            return None
        if "node_modules/" not in d:
            return ""  # a workspace folder
        head = d.rsplit("node_modules/", 1)[0].rstrip("/")
        return head

    def place(self, placed, frm, name, ver):
        """As high as possible, never over another version, never hidden
        by another version on the way up."""
        best, d = None, frm
        while d is not None:
            at = (d + "/" if d else "") + "node_modules/" + name
            have = placed.get(at)
            if have == (name, ver):
                return at
            if have:
                break
            best, d = at, self.parent(d)
        placed[best] = (name, ver)
        return best


# ---------------------------------------------------------------- yarn 1

def yarn1_entries(raw):
    entries, cur, sub = [], None, None
    for line in raw.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        ind = len(line) - len(line.lstrip(" "))
        text = line.strip()
        if ind == 0:
            keys = [k.strip().strip('"') for k in text.rstrip(":").split(",")]
            cur, sub = {"keys": keys, "dependencies": {}, "optionalDependencies": {}}, None
            entries.append(cur)
        elif cur is None:
            continue
        elif ind == 2:
            if text.endswith(":"):
                sub = text[:-1]
                cur.setdefault(sub, {})
            else:
                k, _, v = text.partition(" ")
                cur[k.strip('"')], sub = v.strip().strip('"'), None
        elif ind >= 4 and sub in ("dependencies", "optionalDependencies"):
            k, _, v = text.partition(" ")
            cur[sub][k.strip('"')] = v.strip().strip('"')
    return entries


def split_key(key):
    """name@range, @scope/name@range."""
    at = key.find("@", 1)
    return (key[:at], key[at + 1:]) if at > 0 else (key, "")


def from_yarn1(raw, pkgs):
    g, which, optional = Graph(), {}, set()
    for e in yarn1_entries(raw):
        v = e.get("version")
        if not v:
            continue
        name = split_key(e["keys"][0])[0]
        for k in e["keys"]:
            which[k] = (name, v)
        url = str(e.get("resolved", "")).split("#")[0].replace("https://registry.yarnpkg.com/", REGISTRY)
        g.info[(name, v)] = {"resolved": url, "integrity": e.get("integrity", "")}
        g.deps[(name, v)] = dict(e["dependencies"]) | dict(e["optionalDependencies"])
        optional |= {(n, r) for n, r in e["optionalDependencies"].items()}
    for key, d in g.deps.items():
        g.deps[key] = {n: which[f"{n}@{r}"][1] for n, r in d.items() if f"{n}@{r}" in which and which[f"{n}@{r}"][0] == n}
    opt = {which[f"{n}@{r}"] for n, r in optional if f"{n}@{r}" in which}
    for k in opt:
        g.info[k]["optional"] = True  # os and cpu come from the registry
    add_roots(g, pkgs, lambda n, r: which.get(f"{n}@{r}", (None, None))[1])
    return g.layout()


def add_roots(g, pkgs, resolve):
    names = {p.get("name"): folder for folder, p in pkgs.items() if isinstance(p.get("name"), str)}
    links = {}
    for folder, p in pkgs.items():
        deps = {}
        for k in ("dependencies", "devDependencies", "optionalDependencies"):
            for n, r in (p.get(k) or {}).items():
                if not isinstance(r, str):
                    continue
                if n in names and names[n] != folder:
                    links[n] = names[n]  # another workspace
                    continue
                v = resolve(n, r)
                if v:
                    deps[n] = v
        g.roots[folder] = deps
    g.links = links


# ---------------------------------------------------------------- yarn 2+

def from_berry(raw, pkgs):
    import yaml
    y = yaml.safe_load(raw)
    if not isinstance(y, dict):
        raise Unusable("yarn.lock")
    g, which = Graph(), {}
    for keys, e in y.items():
        if keys == "__metadata" or not isinstance(e, dict):
            continue
        res = str(e.get("resolution", ""))
        name, ref = split_key(res)
        ver = str(e.get("version", ""))
        for k in str(keys).split(","):
            which[k.strip()] = (name, ver if ref.startswith("npm:") else None)
        if not ref.startswith("npm:"):
            continue  # workspaces, git, patches: not from the registry
        cond = str(e.get("conditions", ""))
        info = {"resolved": tarball(name, ver), "integrity": ""}
        for part in re.findall(r"(os|cpu|libc)=(\w+)", cond):
            info.setdefault(part[0], []).append(part[1])
        g.info[(name, ver)] = info
        g.deps[(name, ver)] = {n: str(r) for n, r in (e.get("dependencies") or {}).items()}

    def resolve(n, r):
        for k in (f"{n}@{r}", f"{n}@npm:{r}"):
            if k in which and which[k][1]:
                return which[k][1]
    for key, d in g.deps.items():
        g.deps[key] = {n: v for n, r in d.items() if (v := resolve(n, r))}
    add_roots(g, pkgs, resolve)
    return g.layout()


# ---------------------------------------------------------------- pnpm

def pnpm_key(k):
    """/name@1.2.3(peer), /name/1.2.3, name@1.2.3 -> (name, version)."""
    k = k.split("(")[0].lstrip("/")
    m = re.fullmatch(f"({NAME})[@/]([^/@]+)", k)
    return (m[1], m[2]) if m else (None, None)


def from_pnpm(raw, pkgs):
    import yaml
    y = yaml.safe_load(raw)
    if not isinstance(y, dict):
        raise Unusable("pnpm-lock.yaml")
    g = Graph()
    for k, e in (y.get("packages") or {}).items():
        name, ver = pnpm_key(str(k))
        if not name or not isinstance(e, dict):
            continue
        name = e.get("name", name)
        ver = str(e.get("version", ver))
        res = e.get("resolution") or {}
        if "tarball" in res and not str(res["tarball"]).startswith(REGISTRY):
            continue
        g.info[(name, ver)] = {"resolved": tarball(name, ver), "integrity": res.get("integrity", ""),
                               "os": e.get("os"), "cpu": e.get("cpu"), "libc": e.get("libc")}
        g.deps.setdefault((name, ver), {})
        for sec in ("dependencies", "optionalDependencies"):
            for n, v in (e.get(sec) or {}).items():
                g.deps[(name, ver)][n] = plain_version(v)
    for k, e in (y.get("snapshots") or {}).items():  # v9: the needs are here
        name, ver = pnpm_key(str(k))
        if name and isinstance(e, dict):
            for sec in ("dependencies", "optionalDependencies"):
                for n, v in (e.get(sec) or {}).items():
                    g.deps.setdefault((name, ver), {})[n] = plain_version(v)
    importers = y.get("importers") or {".": {k: y.get(k) for k in ("dependencies", "devDependencies", "optionalDependencies")}}
    names = {p.get("name"): f for f, p in pkgs.items() if isinstance(p.get("name"), str)}
    g.links = {}
    for folder, imp in importers.items():
        folder = "" if folder == "." else posixpath.normpath(str(folder))
        if folder.startswith("..") or not isinstance(imp, dict):
            continue
        deps = {}
        for sec in ("dependencies", "devDependencies", "optionalDependencies"):
            for n, d in (imp.get(sec) or {}).items():
                v = str(d.get("version") if isinstance(d, dict) else d)
                if v.startswith("link:"):
                    if n in names:
                        g.links[n] = names[n]
                    continue
                deps[n] = plain_version(v)
        g.roots[folder] = deps
    return g.layout()


# ---------------------------------------------------------------- entry

def read_lock(read, pkg):
    """read(path) -> text or None. Returns (packages, links, tool) or raises
    Unusable. links: [(node_modules/name, workspace folder)]."""
    folders = workspaces(read, pkg)
    pkgs = {"": pkg} | {f: load_json(read(f + "/package.json")) for f in folders}
    for f, tool in (("package-lock.json", "npm"), ("npm-shrinkwrap.json", "npm")):
        raw = read(f)
        if raw:
            return from_npm(raw), [], tool
    raw = read("pnpm-lock.yaml")
    if raw:
        packages = from_pnpm(raw, pkgs)
        return packages, _links(pkgs, packages), "pnpm"
    raw = read("yarn.lock")
    if raw:
        if "__metadata:" in raw[:3000]:
            packages = from_berry(raw, pkgs)
            return packages, _links(pkgs, packages), "yarn"
        packages = from_yarn1(raw, pkgs)
        return packages, _links(pkgs, packages), "yarn"
    raise Unusable("no lock file")


def _links(pkgs, packages):
    """Each workspace is reachable by its name from node_modules."""
    out = []
    for folder, p in pkgs.items():
        n = p.get("name")
        if folder and isinstance(n, str) and re.fullmatch(NAME, n) and f"node_modules/{n}" not in packages:
            out.append((f"node_modules/{n}", folder))
    return out
