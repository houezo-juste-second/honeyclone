"""Brings the Go modules a project needs, from the official Go proxy.

go.sum lists every module with its fingerprint ("h1:", a hash of all its
files). Each download is checked against it here, without unpacking
anything to disk, then laid out the way the Go proxy protocol wants, so the
machine can use it with GOPROXY=file://... and no network.
"""
import base64, hashlib, io, json, os, re, zipfile
from concurrent.futures import ThreadPoolExecutor

PROXY = "https://proxy.golang.org/"
MOD = r"[A-Za-z0-9][\w.~/-]{0,200}"
VER = r"v[\w.+-]{1,100}"


def escape(path):
    """The proxy writes upper-case letters as ! and the lower letter."""
    return re.sub(r"[A-Z]", lambda m: "!" + m[0].lower(), path)


def h1_of(files):
    """files: [(name, bytes)]. The dirhash Go writes in go.sum."""
    lines = "".join(f"{hashlib.sha256(b).hexdigest()}  {n}\n" for n, b in sorted(files))
    return "h1:" + base64.b64encode(hashlib.sha256(lines.encode()).digest()).decode()


def zip_h1(data):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        if sum(i.file_size for i in z.infolist()) > 500 << 20:
            return None
        return h1_of([(i.filename, z.read(i)) for i in z.infolist() if not i.is_dir()])


def needs(text):
    """go.sum -> {(module, version): {"zip": h1, "mod": h1}}"""
    out = {}
    for line in text.splitlines():
        p = line.split()
        if len(p) != 3 or not p[2].startswith("h1:"):
            continue
        mod, ver, h = p
        kind = "mod" if ver.endswith("/go.mod") else "zip"
        ver = ver.removesuffix("/go.mod")
        if re.fullmatch(MOD, mod) and re.fullmatch(VER, ver) and ".." not in mod.split("/"):
            out.setdefault((mod, ver), {})[kind] = h
    return out


def go_dirs(names):
    """Folders with a go.mod, as found in the repo's list of files."""
    import fetch
    return sorted({n.rsplit("/", 1)[0] if "/" in n else "" for n in names
                   if n.rsplit("/", 1)[-1] == "go.mod" and n.count("/") <= 3 and not re.search(fetch.SKIP_DIR, n.rsplit("/", 1)[0] if "/" in n else "")})[:6]


def bring(read, names, out, most):
    """read(path) -> text of a repo file or None. Writes out/gomod/... and
    returns (count, notes, missing)."""
    import fetch
    want = {}
    dirs = go_dirs(names)
    for d in dirs:
        s = read((d + "/" if d else "") + "go.sum")
        if s:
            for k, v in needs(s).items():
                want.setdefault(k, {}).update(v)
    if not want:
        return 0, [], []
    if len(want) > 1500:
        raise fetch.Refused("too many Go modules")
    base = out + "/gomod"
    missing, total = [], [0]
    count = fetch.Counter(len(want))

    def one(item):
        (mod, ver), h = item
        url = f"{PROXY}{escape(mod)}/@v/{escape(ver)}"
        d = f"{base}/{escape(mod)}/@v"
        try:
            got = {}
            if "mod" in h:
                b = fetch.cached("go", h["mod"] + mod, url + ".mod", 4 << 20, lambda b: h1_of([("go.mod", b)]) == h["mod"])
                if h1_of([("go.mod", b)]) != h["mod"]:
                    raise fetch.Refused(f"a Go module does not match its fingerprint: {mod}")
                got["mod"] = b
            if "zip" in h:
                b = fetch.cached("go", h["zip"] + mod, url + ".zip", 200 << 20, lambda b: zip_h1(b) == h["zip"])
                if zip_h1(b) != h["zip"]:
                    raise fetch.Refused(f"a Go module does not match its fingerprint: {mod}")
                got["zip"] = b
                total[0] += len(b)
                if total[0] > most:
                    raise fetch.Refused("the Go modules are too big")
            os.makedirs(d, exist_ok=True)
            for k, b in got.items():
                open(f"{d}/{escape(ver)}.{k}", "wb").write(b)
            open(f"{d}/{escape(ver)}.info", "w").write(json.dumps({"Version": ver}))
        except fetch.Refused:
            raise
        except Exception:
            missing.append("Go module not brought: " + mod)
        finally:
            count.tick()

    with ThreadPoolExecutor(8) as ex:
        list(ex.map(one, want.items()))
    return len(want), [f"{len(want)} Go modules checked"], sorted(set(missing))[:6]
