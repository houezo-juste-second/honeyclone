"""Brings the unknown code and its npm packages to the door of the room.

Nothing is run, unpacked or checked out on this machine: the code stays in
packed files with neutral names, and only the virtual machine opens them.
"""
import base64, hashlib, io, json, os, re, shutil, subprocess, tarfile, tempfile, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

REGISTRY = "https://registry.npmjs.org/"
MAX_REPO, MAX_FILES, MAX_PACKAGES, MAX_ALL = 200 << 20, 20000, 2000, 400 << 20
GIT = ["git", "-c", "core.hooksPath=/dev/null", "-c", "protocol.allow=never", "-c", "protocol.https.allow=always", "-c", "credential.helper=", "-c", "fetch.fsckObjects=true"]
ENV = {"PATH": "/usr/bin:/bin", "HOME": "/nonexistent", "GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0", "LANG": "C.UTF-8"}


class Refused(Exception):
    pass


class SameHost(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a):
        raise Refused("the npm registry sent us elsewhere")


WEB = urllib.request.build_opener(SameHost)


def get(url, most, tries=3):
    for n in range(tries):
        try:
            return get_once(url, most)
        except (TimeoutError, ConnectionError, urllib.error.URLError) as e:
            if n == tries - 1 or isinstance(e, urllib.error.HTTPError):
                raise


def get_once(url, most):
    # one read() can stop early on a slow connection: read until the end
    parts, size = [], 0
    with WEB.open(urllib.request.Request(url, headers={"User-Agent": "baitroom"}), timeout=60) as r:
        while chunk := r.read(1 << 20):
            size += len(chunk)
            if size > most:
                raise Refused("a package is too big")
            parts.append(chunk)
    return b"".join(parts)


def add(tar, name, data, mode=0o644, link=None):
    i = tarfile.TarInfo(name)
    i.mode = mode
    if link is not None:
        i.type, i.linkname = tarfile.SYMTYPE, link
        tar.addfile(i)
    else:
        i.size = len(data)
        tar.addfile(i, io.BytesIO(data))


def from_git(url, tar_path):
    """GitHub link -> tar with every file, and the exact fingerprint."""
    m = re.fullmatch(r"https://github\.com/([\w.-]{1,40})/([\w.-]{1,100}?)(?:\.git)?/?(?:/tree/([\w.-]{1,100}))?", url)
    if not m:
        raise Refused("give a link like https://github.com/name/project")
    d = tempfile.mkdtemp()
    try:
        def git(*a, **k):
            return subprocess.run(GIT + ["-C", d] + list(a), check=True, capture_output=True, env=ENV, timeout=180, **k).stdout
        git("init", "-q", "--bare")
        try:
            git("fetch", "-q", "--depth", "1", "--no-tags", "--no-recurse-submodules", f"https://github.com/{m[1]}/{m[2]}.git", m[3] or "HEAD")
        except subprocess.SubprocessError:
            raise Refused("this project cannot be downloaded")
        tree = git("rev-parse", "FETCH_HEAD^{tree}").decode().strip()
        commit = git("rev-parse", "FETCH_HEAD").decode().strip()
        # Not "git archive": a project can hide files from it.
        items = [x for x in git("ls-tree", "-r", "-z", "--full-tree", tree).split(b"\0") if x]
        if len(items) > MAX_FILES:
            raise Refused("too many files")
        want, total = [], 0
        for x in items:
            meta, name = x.split(b"\t", 1)
            mode, kind, sha = meta.decode().split()
            if kind == "blob":
                want.append((mode, sha, name.decode("utf-8", "surrogateescape")))
        out = io.BytesIO(git("cat-file", "--batch", input="".join(s + "\n" for _, s, _ in want).encode()))
        with tarfile.open(tar_path, "w") as tar:
            for mode, sha, name in want:
                size = int(out.readline().split()[2])
                data = out.read(size)
                out.read(1)
                total += size
                if total > MAX_REPO:
                    raise Refused("the project is too big")
                if mode == "120000":
                    add(tar, name, b"", link=data.decode("utf-8", "surrogateescape"))
                else:
                    add(tar, name, data, 0o755 if mode == "100755" else 0o644)
        return {"tree": tree, "commit": commit}
    finally:
        shutil.rmtree(d, ignore_errors=True)


def from_folder(folder, tar_path):
    with tarfile.open(tar_path, "w") as tar:
        tar.add(folder, arcname=".", recursive=True)
    return {"tree": "", "commit": ""}


def read(tar_path, name):
    with tarfile.open(tar_path) as t:
        for i in t:
            if i.name.removeprefix("./") == name and i.isfile() and i.size < 30 << 20:
                return t.extractfile(i).read()
    return None


def lock_from(pkg):
    """No lock file: ask npm for the list, with a package.json that keeps only
    plain versions. npm downloads descriptions here and runs nothing."""
    deps = {}
    for k in ("dependencies", "devDependencies", "optionalDependencies"):
        for n, v in (pkg.get(k) or {}).items():
            if re.fullmatch(r"(@[a-z0-9~][\w.~-]*/)?[a-z0-9~_][\w.~-]*", n) and isinstance(v, str) and re.fullmatch(r"[\w.^~<>=|*x \-+]{0,60}", v):
                deps[n] = v
    if not deps:
        return {"packages": {}}
    d = tempfile.mkdtemp()
    try:
        json.dump({"name": "x", "version": "1.0.0", "dependencies": deps}, open(d + "/package.json", "w"))
        node = os.path.expanduser("~/.nvm/versions/node/v20.20.2/bin")
        r = subprocess.run([node + "/npm", "install", "--package-lock-only", "--ignore-scripts", "--no-audit", "--no-fund", "--legacy-peer-deps", "--registry=" + REGISTRY, "--userconfig=/dev/null", "--cache=" + d + "/c"],
                           cwd=d, env={"PATH": node + ":/usr/bin:/bin", "HOME": d}, capture_output=True, timeout=180)
        if r.returncode:
            raise Refused("npm cannot list the packages")
        return json.load(open(d + "/package-lock.json"))
    finally:
        shutil.rmtree(d, ignore_errors=True)


def fits(p):
    def ok(rule, me):
        rule = rule or []
        return not any(x == "!" + me for x in rule) and (not [x for x in rule if not x.startswith("!")] or me in rule)
    return ok(p.get("os"), "linux") and ok(p.get("cpu"), "x64") and ok(p.get("libc"), "glibc")


def packages(tar_path, out):
    """Downloads the packages named in the lock file, checks each fingerprint.
    Also tells what could not be brought: then the test is not complete."""
    raw = read(tar_path, "package.json")
    if raw is None:
        return [], [], []
    notes, missing = [], []
    try:
        pkg = json.loads(raw)
        lock = read(tar_path, "package-lock.json")
        lock = json.loads(lock) if lock else None
        if not isinstance(pkg, dict) or (lock is not None and not isinstance(lock.get("packages"), dict)):
            raise ValueError
    except (ValueError, AttributeError):
        pkg, lock = {}, None
        missing.append("package files unreadable")
    if lock is None:
        lock = lock_from(pkg)
        notes.append("no usable lock file: versions chosen today")
    jobs = []
    for where, p in lock["packages"].items():
        if not where or not isinstance(p, dict) or p.get("link") or not fits(p):
            continue
        url, sri = str(p.get("resolved", "")), str(p.get("integrity", ""))
        if ".." in where.split("/") or not re.fullmatch(r"(?:[\w.@~+-]+/)*node_modules/(?:@[\w.~+-]+/)?[\w.~+-]+", where):
            missing.append("odd package place skipped")
        elif not url.startswith(REGISTRY) or not re.search(r"sha512-[A-Za-z0-9+/=]+", sri):
            missing.append("not from the npm registry: " + re.sub(r"[^\w./:@-]", "?", url)[:80])
        else:
            jobs.append((where, url, re.search(r"sha512-([A-Za-z0-9+/=]+)", sri)[1]))
    if len(jobs) > MAX_PACKAGES:
        raise Refused("too many packages")
    total = [0]

    def one(a):
        n, (where, url, sha) = a
        b = get(url, 80 << 20)
        total[0] += len(b)
        if total[0] > MAX_ALL:
            raise Refused("the packages are too big")
        if base64.b64encode(hashlib.sha512(b).digest()).decode() != sha:
            raise Refused("a package does not match its fingerprint: " + where)
        open(f"{out}/p{n}.tgz", "wb").write(b)
        return where

    with ThreadPoolExecutor(8) as ex:
        places = list(ex.map(one, enumerate(jobs)))
    return places, notes, sorted(set(missing))[:10]


def bring(source, out):
    """source: GitHub link or folder. Fills the folder `out` for the machine."""
    tar = out + "/repo.tar"
    info = from_git(source, tar) if source.startswith("https://") else from_folder(source, tar)
    places, notes, missing = packages(tar, out)
    json.dump(places, open(out + "/places.json", "w"))
    import pyfetch
    wheels, n2, m2 = pyfetch.packages(tar, out, get)
    return {**info, "packages": len(places), "wheels": wheels, "notes": notes + n2, "missing": missing + m2}
