"""Brings the unknown code and its npm packages to the door of the room.

Nothing is run, unpacked or checked out on this machine: the code stays in
packed files with neutral names, and only the virtual machine opens them.
"""
import lockfiles
import base64, glob, hashlib, io, json, os, re, shutil, subprocess, tarfile, tempfile, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

REGISTRY = "https://registry.npmjs.org/"
MAX_REPO, MAX_FILES, MAX_PACKAGES, MAX_ALL = 200 << 20, 20000, 5000, 1200 << 20
GIT = ["git", "-c", "core.hooksPath=/dev/null", "-c", "protocol.allow=never", "-c", "protocol.https.allow=always", "-c", "credential.helper=", "-c", "fetch.fsckObjects=true"]
ENV = {"PATH": "/usr/bin:/bin", "HOME": "/nonexistent", "GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0", "LANG": "C.UTF-8"}


class Refused(Exception):
    pass


CACHE = os.path.expanduser("~/.baitroom-cache")
PROGRESS = {"fn": None}  # set by bring(): called as fn(done, total)


def node_bin():
    """The folder of this computer's Node (and npm): HC_NODE20, else the one in PATH."""
    for n in (os.environ.get("HC_NODE20"), os.path.expanduser("~/.nvm/versions/node/v20.20.2/bin/node"), shutil.which("node")):
        if n and os.path.exists(os.path.expanduser(n)):
            return os.path.dirname(os.path.expanduser(n))  # npm sits next to node
    raise Refused("Node is not installed on this computer: it is needed to list npm packages")


def cached(kind, key, url, most, check):
    """Downloads a package once and keeps it. The fingerprint is checked again
    each time, so a changed file in the cache is never used."""
    path = f"{CACHE}/{kind}/{hashlib.sha256(key.encode()).hexdigest()}"
    try:
        b = open(path, "rb").read()
        if check(b):
            return b
    except OSError:
        pass
    b = get(url, most)
    if check(b):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path + ".part", "wb").write(b)
        os.replace(path + ".part", path)
    return b


class Counter:
    def __init__(self, total):
        self.total, self.done, self.lock = total, 0, __import__("threading").Lock()

    def tick(self):
        with self.lock:
            self.done += 1
            if PROGRESS["fn"] and (self.done % 10 == 0 or self.done == self.total):
                PROGRESS["fn"](self.done, self.total)


class SameHost(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a):
        raise Refused("the npm registry sent us elsewhere")


WEB = urllib.request.build_opener(SameHost)


def get(url, most, tries=4):
    for n in range(tries):
        try:
            return get_once(url, most)
        except (TimeoutError, ConnectionError, urllib.error.URLError) as e:
            if n == tries - 1 or isinstance(e, urllib.error.HTTPError):
                raise


def get_once(url, most):
    # one read() can stop early on a slow connection: read until the end
    parts, size = [], 0
    with WEB.open(urllib.request.Request(url, headers={"User-Agent": "honeyclone"}), timeout=60) as r:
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


def where(url):
    """A link -> (address to fetch, version or None). Any public git host over
    https; GitHub, GitLab, Bitbucket and Codeberg page links are understood too. With
    private access, git@host:name/project.git (SSH keys) is accepted."""
    m = re.fullmatch(r"https://(github\.com|codeberg\.org|gitea\.com)/([\w.-]{1,60})/([\w.-]{1,100}?)(?:\.git)?/?(?:/(?:tree|src/branch)/([\w./-]{1,100}))?", url)
    if m:
        return f"https://{m[1]}/{m[2]}/{m[3]}.git", m[4]
    m = re.fullmatch(r"https://bitbucket\.org/([\w.-]{1,60})/([\w.-]{1,100}?)(?:\.git)?/?(?:/src/([\w.-]{1,100})/?)?", url)
    if m:
        return f"https://bitbucket.org/{m[1]}/{m[2]}.git", m[3]
    m = re.fullmatch(r"https://gitlab\.com/([\w./-]{1,200}?)(?:\.git)?/?(?:/-/tree/([\w./-]{1,100}))?", url)
    if m:
        return f"https://gitlab.com/{m[1]}.git", m[2]
    m = re.fullmatch(r"(https://[a-z0-9.-]{1,100}\.[a-z]{2,20}/[\w./~-]{1,200}?)(?:#([\w./-]{1,100}))?", url)
    if m and not re.match(r"https://(localhost|[\d.]+|[^/]*\.(local|internal|lan))[/:]", m[1]):
        return m[1], m[2]
    m = re.fullmatch(r"(git@[a-z0-9.-]{1,100}:[\w./-]{1,200}?\.git)(?:#([\w./-]{1,100}))?", url)
    if m:
        return m[1], m[2]
    raise Refused("give a git link like https://github.com/name/project or https://gitlab.com/name/project")


WINDOWS_GCM = "/mnt/c/Program Files/Git/mingw64/bin/git-credential-manager.exe"


def from_git(url, tar_path, private=False):
    """Git link -> tar with every file, and the exact fingerprint.

    private=True lets git use the access already set up on this computer
    (credential helper or SSH keys), for the download only: the password or
    token never enters the throwaway machine, and Honeyclone never reads it."""
    address, ref = where(url)
    if ref and (ref.startswith("-") or ".." in ref):
        raise Refused("wrong version name")
    if address.startswith("git@") and not private:
        raise Refused("an SSH link needs private access: add --private")
    d = tempfile.mkdtemp()
    if private:
        cmd = ["git", "-c", "core.hooksPath=/dev/null", "-c", "protocol.allow=never", "-c", "protocol.https.allow=always", "-c", "protocol.ssh.allow=always", "-c", "fetch.fsckObjects=true"]
        env = {k: v for k, v in os.environ.items() if k in ("HOME", "SSH_AUTH_SOCK", "PATH", "XDG_CONFIG_HOME", "GIT_SSH_COMMAND")} | {"GIT_TERMINAL_PROMPT": "0", "LANG": "C.UTF-8", "GCM_INTERACTIVE": "never", "WSLENV": "GCM_INTERACTIVE"}
        # Under WSL, with no helper of its own: use the sign-in saved by Git for Windows
        if os.path.exists(WINDOWS_GCM) and not subprocess.run(["git", "config", "--get", "credential.helper"], capture_output=True, env=env).stdout.strip():
            cmd += ["-c", "credential.helper=" + WINDOWS_GCM.replace(" ", r"\ ")]
    else:
        cmd, env = GIT, ENV
    try:
        def git(*a, **k):
            return subprocess.run(cmd + ["-C", d] + list(a), check=True, capture_output=True, env=env, timeout=180, **k).stdout
        git("init", "-q", "--bare")
        try:
            git("fetch", "-q", "--depth", "1", "--no-tags", "--no-recurse-submodules", address, ref or "HEAD")
        except subprocess.TimeoutExpired:
            raise Refused("the download of the code was too slow (over 3 minutes). Try again")
        except subprocess.SubprocessError:
            if private:
                raise Refused(f"no access to this project from this computer. Sign in once: open a Windows terminal and run  git ls-remote {address}  then test again")
            raise Refused("this project cannot be downloaded (private? tick private access)")
        tree = git("rev-parse", "FETCH_HEAD^{tree}").decode().strip()
        commit = git("rev-parse", "FETCH_HEAD").decode().strip()
        # Not "git archive": a project can hide files from it.
        with tarfile.open(tar_path, "w") as tar:
            size = [0]
            subs = write_tree(git, tree, tar, "", size)
            notes = submodules(subs, tar, size, cmd, env, depth=1)
        return {"tree": tree, "commit": commit, "sub_notes": notes}
    finally:
        shutil.rmtree(d, ignore_errors=True)


def write_tree(git, tree, tar, prefix, size):
    """Every file of one git tree into the tar, under prefix. Returns the
    submodules found: [(path, commit, text of .gitmodules)]."""
    items = [x for x in git("ls-tree", "-r", "-z", "--full-tree", tree).split(b"\0") if x]
    if len(items) > MAX_FILES:
        raise Refused("too many files")
    want, subs = [], []
    for x in items:
        meta, name = x.split(b"\t", 1)
        mode, kind, sha = meta.decode().split()
        name = name.decode("utf-8", "surrogateescape")
        if kind == "blob":
            want.append((mode, sha, name))
        elif kind == "commit" and re.fullmatch(r"[0-9a-f]{40}", sha):
            subs.append((name, sha))
    out = io.BytesIO(git("cat-file", "--batch", input="".join(s + "\n" for _, s, _ in want).encode()))
    modules = ""
    for mode, sha, name in want:
        n = int(out.readline().split()[2])
        data = out.read(n)
        out.read(1)
        size[0] += n
        if size[0] > MAX_REPO:
            raise Refused("the project is too big")
        if name == ".gitmodules":
            modules = data.decode("utf-8", "replace")
        if mode == "120000":
            add(tar, prefix + name, b"", link=data.decode("utf-8", "surrogateescape"))
        else:
            add(tar, prefix + name, data, 0o755 if mode == "100755" else 0o644)
    return [(prefix + p, c, modules, prefix) for p, c in subs]


def submodules(subs, tar, size, cmd, env, depth):
    """Brings each submodule (lib/forge-std...) at the exact commit the
    project pins, from a public https git host. Returns notes."""
    notes = []
    for path, commit, modules, prefix in subs[:20]:
        rel = path[len(prefix):]
        url = None
        for block in re.split(r"\n(?=\[submodule)", modules):
            if re.search(r"(?m)^\s*path\s*=\s*" + re.escape(rel) + r"\s*$", block):
                m = re.search(r"(?m)^\s*url\s*=\s*(\S+)\s*$", block)
                url = m[1] if m else None
        try:
            address, _ = where(url or "")
        except Refused:
            address = None
        if not address or not address.startswith("https://"):
            notes.append(f"submodule not brought: {rel}"[:80])
            continue
        d = tempfile.mkdtemp()
        try:
            def git(*a, **k):
                return subprocess.run(cmd + ["-C", d] + list(a), check=True, capture_output=True, env=env, timeout=180, **k).stdout
            git("init", "-q", "--bare")
            git("fetch", "-q", "--depth", "1", "--no-tags", address, commit)
            more = write_tree(git, git("rev-parse", "FETCH_HEAD^{tree}").decode().strip(), tar, path + "/", size)
            if depth < 2:
                notes += submodules(more, tar, size, cmd, env, depth + 1)
        except subprocess.SubprocessError:
            notes.append(f"submodule not brought: {rel}"[:80])
        finally:
            shutil.rmtree(d, ignore_errors=True)
    return notes


def from_folder(folder, tar_path):
    """A folder -> tar, and the git fingerprint of its files, so that a
    witness who downloads the same version from GitHub finds the same one."""
    with tarfile.open(tar_path, "w") as tar:
        tar.add(folder, arcname=".", recursive=True, filter=lambda i: None if i.name == "./.git" or i.name.startswith("./.git/") else i)
        # From an archive, the .git folder comes too, and its settings and hooks
        # can run programs as soon as git is used: they go into the machine.
        g = os.path.join(folder, ".git")
        if os.path.isdir(g) and not os.path.islink(g):
            for rel in ["config", "info/attributes"] + ["hooks/" + h for h in (os.listdir(g + "/hooks") if os.path.isdir(g + "/hooks") else [])]:
                p = os.path.join(g, rel)
                if os.path.isfile(p) and not os.path.islink(p) and os.path.getsize(p) < 1 << 20 and not rel.endswith(".sample"):
                    tar.add(p, arcname="./.git/" + rel, recursive=False)
    d = tempfile.mkdtemp()
    try:
        env = ENV | {"GIT_DIR": d + "/g", "GIT_WORK_TREE": os.path.abspath(folder), "GIT_INDEX_FILE": d + "/index"}
        run = lambda *a: subprocess.run(GIT + list(a), check=True, capture_output=True, env=env, cwd=folder, timeout=120).stdout.decode().strip()
        subprocess.run(GIT + ["init", "-q", "--bare", d + "/g"], check=True, capture_output=True, env=ENV, timeout=60)
        run("add", "-A", "-f", "--", ".", ":!.git")
        return {"tree": run("write-tree"), "commit": ""}
    except subprocess.SubprocessError:
        return {"tree": "", "commit": ""}
    finally:
        shutil.rmtree(d, ignore_errors=True)


def read(tar_path, name):
    with tarfile.open(tar_path) as t:
        for i in t:
            if i.name.removeprefix("./") == name and i.isfile() and i.size < 30 << 20:
                return t.extractfile(i).read()
    return None


def lock_from(pkg, more=()):
    """No lock file: ask npm for the list, with a package.json that keeps only
    plain versions. npm downloads descriptions here and runs nothing."""
    deps = {}
    for k, part in ((k, p) for p in [pkg, *more] for k in ("dependencies", "devDependencies", "optionalDependencies")):
        for n, v in (part.get(k) or {}).items():
            if re.fullmatch(r"(@[a-z0-9~][\w.~-]*/)?[a-z0-9~_][\w.~-]*", n) and isinstance(v, str) and re.fullmatch(r"[\w.^~<>=|*x \-+]{0,60}", v):
                deps[n] = v
    if not deps:
        return {"packages": {}}
    d = tempfile.mkdtemp()
    try:
        json.dump({"name": "x", "version": "1.0.0", "dependencies": deps}, open(d + "/package.json", "w"))
        node = node_bin()
        # A lasting npm cache: package descriptions are fetched once, not for
        # every scan (45 s -> a few seconds). Only descriptions land there.
        # One cache per day, so new versions are seen by tomorrow at the latest.
        day = time.strftime("%Y-%m-%d")
        for old in glob.glob(CACHE + "/npm-meta-*"):
            if not old.endswith(day):
                shutil.rmtree(old, ignore_errors=True)
        r = subprocess.run([node + "/npm", "install", "--package-lock-only", "--ignore-scripts", "--no-audit", "--no-fund", "--legacy-peer-deps", "--registry=" + REGISTRY, "--userconfig=/dev/null",
                            "--cache=" + CACHE + "/npm-meta-" + day, "--prefer-offline"],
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


def project_files(tar_path):
    """The few files that say which packages a project needs, and its folders."""
    want = (".npmrc", ".yarnrc", ".yarnrc.yml", "package.json", "package-lock.json", "npm-shrinkwrap.json", "yarn.lock", "pnpm-lock.yaml", "pnpm-workspace.yaml", "go.mod", "go.sum", "Cargo.toml", "Cargo.lock", "foundry.toml", "bun.lock", "bunfig.toml", "deno.json", "deno.jsonc", "deno.lock")
    files, dirs = {}, set()
    with tarfile.open(tar_path) as t:
        for i in t:
            name = i.name.removeprefix("./")
            parts = name.split("/")
            if "node_modules" in parts or ".git" in parts:
                continue
            if i.isdir() or len(parts) > 1:
                dirs.add(name if i.isdir() else "/".join(parts[:-1]))
            if i.isfile() and parts[-1] in want and i.size < 60 << 20 and len(parts) <= 4:
                files[name] = t.extractfile(i).read().decode("utf-8", "replace")
    files["<dirs>"] = sorted(d.rstrip("/") for d in dirs if d)
    return files


# Package hosts a project may name. A project that brings its own .npmrc
# pointing somewhere else swaps real packages for its own: the attack that
# hit a real Honeyclone user (a fake job interview, rogue registry
# tailwindcss.org.uk serving a trojanised @tailwindcss/forms).
KNOWN_REGISTRIES = ("registry.npmjs.org", "registry.yarnpkg.com", "npm.pkg.github.com", "registry.npmmirror.com", "gitlab.com",
                    "pkgs.dev.azure.com", "jfrog.io", "npm.fontawesome.com", "codeartifact.amazonaws.com", "registry.npmjs.com")


def rogue_registries(files):
    """Hosts of package registries the project points to that are not known
    ones, from its .npmrc, .yarnrc(.yml) and lockfiles."""
    hosts = set()
    for path, text in files.items():
        name = path.rsplit("/", 1)[-1]
        if not isinstance(text, str):
            continue
        if name in (".npmrc", ".yarnrc", ".yarnrc.yml"):
            urls = re.findall(r"(?im)^\s*(?:@[\w.-]+:)?(?:registry|npmRegistryServer)\s*[=:]\s*[\"']?(https?://[^\s\"']+)", text)
        elif name in ("package-lock.json", "npm-shrinkwrap.json", "yarn.lock", "pnpm-lock.yaml"):
            urls = re.findall(r"(?:resolved|tarball)[\"]?\s*[:=]?\s*[\"']?(https?://[^\s\"',]+)", text)[:5000]
        else:
            continue
        for u in urls:
            h = (urllib.parse.urlsplit(u).hostname or "").lower()
            if h and not any(h == k or h.endswith("." + k) for k in KNOWN_REGISTRIES):
                hosts.add(h)
    return sorted(hosts)[:5]


def registry_meta(name, version):
    """The npm registry's own description of one version: its sha512, os, cpu."""
    if not re.fullmatch(lockfiles.NAME, name) or not re.fullmatch(r"[\w.+-]{1,80}", version):
        return None
    url = f"{REGISTRY}{name.replace('/', '%2F')}/{version}"
    try:
        b = cached("meta", name + "@" + version, url, 4 << 20, lambda b: b.startswith(b"{"))
        m = json.loads(b)
        return m if m.get("version") == version and m.get("name") == name else None
    except (Refused, ValueError, OSError, urllib.error.URLError):
        return None


def complete(lock):
    """Lock files without a sha512 (yarn 2, old yarn, some pnpm): ask the
    registry. Optional packages also need their os and cpu from there."""
    need = [(w, p) for w, p in lock.items() if isinstance(p, dict) and not p.get("link") and "node_modules" in w.split("/")
            and (not re.search(r"sha512-", str(p.get("integrity", ""))) or (p.get("optional") and not p.get("os") and not p.get("cpu")))]
    count = Counter(len(need))

    def one(wp):
        w, p = wp
        name = w.rsplit("node_modules/", 1)[1]
        m = registry_meta(name, str(p.get("version", "")))
        count.tick()
        if m:
            dist = m.get("dist") or {}
            p["integrity"] = dist.get("integrity", "")
            p["resolved"] = str(dist.get("tarball", "")).replace("https://registry.yarnpkg.com/", REGISTRY)
            for k in ("os", "cpu", "libc"):
                if m.get(k):
                    p[k] = m[k]
    with ThreadPoolExecutor(8) as ex:
        list(ex.map(one, need))


SKIP_DIR = r"(^|/)(tests?|fixtures?|examples?|samples?|docs?|e2e|benchmarks?|templates?|__\w*|\.\w+)(/|$)"


def npm_roots(files):
    """Every separate JavaScript project of the repo: the top one, and folders
    such as frontend/ or contracts/ with their own package.json. Parts of a
    workspace belong to their top project and are not counted again."""
    found = sorted({n[:-len("package.json")].rstrip("/") for n in files if n.endswith("package.json") and n.count("/") <= 2},
                   key=lambda d: (d.count("/") + bool(d), d))
    roots, members = [], set()
    for d in found:
        if d in members or (d and re.search(SKIP_DIR, d)) or any(d.startswith(r + "/") and r in members for r in members):
            continue
        roots.append(d)
        rd = rooted(files, d)
        members |= {(d + "/" + w if d else w) for w in lockfiles.workspaces(rd, lockfiles.load_json(rd("package.json")))}
    return roots


def rooted(files, d):
    """read(path) for the project in folder d."""
    if not d:
        return files.get
    dirs = [x[len(d) + 1:] for x in files["<dirs>"] if x.startswith(d + "/")]
    return lambda p: dirs if p == "<dirs>" else files.get(d + "/" + p)


def one_lock(files, d, notes):
    read = rooted(files, d)
    pkg = lockfiles.load_json(read("package.json"))
    where = f" in {d}/" if d else ""
    links = []
    try:
        packs, links, tool = lockfiles.read_lock(read, pkg)
        if tool != "npm":
            notes.append(f"{tool} lock file read{where}")
    except lockfiles.Unusable:
        packs = lock_from(pkg, [lockfiles.load_json(read(f + "/package.json")) for f in lockfiles.workspaces(read, pkg)])["packages"]
        if packs:
            notes.append(f"no lock file{where}: versions chosen today")
    except Exception as e:  # a lock file we cannot read is not a reason to stop
        packs = lock_from(pkg, [])["packages"]
        notes.append(f"lock file unreadable{where} ({type(e).__name__}): versions chosen today")
    if not d:
        return packs, links
    pre = d + "/"
    out = {}
    for k, v in packs.items():
        if not k:
            continue
        if isinstance(v, dict) and v.get("link") and isinstance(v.get("resolved"), str):
            v = dict(v, resolved=pre + v["resolved"])
        out[pre + k] = v
    return out, [(pre + a, pre + b) for a, b in links]


def packages(tar_path, out):
    """Downloads the packages named in the lock files, checks each fingerprint.
    Also tells what could not be brought: then the test is not complete."""
    files = project_files(tar_path)
    roots = npm_roots(files)
    json.dump(roots, open(out + "/npmroots.json", "w"))
    if not roots:
        json.dump([], open(out + "/links.json", "w"))
        return [], [], []
    notes, missing, links, packs, listed = [], [], [], {}, []
    for d in roots[:8]:
        p, l = one_lock(files, d, notes)
        packs.update(p)
        links += l
    lock = {"packages": packs}
    complete(lock["packages"])
    jobs = []
    PLACE = r"(?:[\w.@~+-]+/)*node_modules/(?:@[\w.~+-]+/)?[\w.~+-]+"
    for where, p in lock["packages"].items():
        if not where or not isinstance(p, dict):
            continue
        if p.get("link"):  # npm workspaces: node_modules/@me/web -> apps/web
            target = str(p.get("resolved", ""))
            if re.fullmatch(PLACE, where) and ".." not in where.split("/") and re.fullmatch(r"[\w.@~+-]+(/[\w.@~+-]+)*", target) and ".." not in target.split("/"):
                links.append((where, target))
            else:
                missing.append("odd workspace link skipped")
            continue
        if "node_modules" not in where.split("/") and re.fullmatch(r"[\w.@~+-]+(/[\w.@~+-]+)*", where) and ".." not in where.split("/"):
            continue  # a workspace folder: its code is already in the project
        if not fits(p):
            continue
        url, sri = str(p.get("resolved", "")), str(p.get("integrity", ""))
        if ".." in where.split("/") or not re.fullmatch(PLACE, where):
            missing.append("odd package place skipped")
        elif not url.startswith(REGISTRY) or not re.search(r"sha512-[A-Za-z0-9+/=]+", sri):
            missing.append("package not from the npm registry: " + re.sub(r"[^\w./:@-]", "?", where.rsplit("node_modules/", 1)[-1])[:80])
        else:
            jobs.append((where, url, re.search(r"sha512-([A-Za-z0-9+/=]+)", sri)[1]))
            listed.append([where.rsplit("node_modules/", 1)[-1], str(p.get("version", ""))])
    json.dump(listed, open(out + "/npmlist.json", "w"))  # name and version of each: checked against known malware
    if len(jobs) > MAX_PACKAGES:
        raise Refused("too many packages")
    total = [0]

    count = Counter(len(jobs))

    def one(a):
        n, (where, url, sha) = a
        try:
            b = cached("npm", sha, url, 80 << 20, lambda b: base64.b64encode(hashlib.sha512(b).digest()).decode() == sha)
        except urllib.error.HTTPError as e:  # npm takes malware down: say which package, the test then checks OSV.dev
            raise Refused(f"a package is no longer on the npm registry (HTTP {e.code}): " + re.sub(r"[^\w./:@-]", "?", where.rsplit("node_modules/", 1)[-1])[:80])
        count.tick()
        total[0] += len(b)
        if total[0] > MAX_ALL:
            raise Refused("the packages are too big")
        if base64.b64encode(hashlib.sha512(b).digest()).decode() != sha:
            raise Refused("a package does not match its fingerprint: " + where)
        open(f"{out}/p{n}.tgz", "wb").write(b)
        return where

    with ThreadPoolExecutor(8) as ex:
        places = list(ex.map(one, enumerate(jobs)))
    json.dump(links, open(out + "/links.json", "w"))
    return places, notes, sorted(set(missing))[:10]


def bring(source, out, private=False, progress=None):
    """source: git link or folder. Fills the folder `out` for the machine.
    progress(done, total) is called while packages are downloaded."""
    PROGRESS["fn"] = progress
    tar = out + "/repo.tar"
    info = from_git(source, tar, private) if re.match(r"(https://|git@)", source) else from_folder(source, tar)
    with tarfile.open(tar) as t:
        top = sorted({i.name.removeprefix("./").split("/")[0] for i in t if i.name.strip("./")})
    info["files"] = top[:40]
    places, notes, missing = packages(tar, out)
    json.dump(places, open(out + "/places.json", "w"))
    import pyfetch, gofetch, rustfetch, solfetch
    wheels, n2, m2 = pyfetch.packages(tar, out, get)
    files = project_files(tar)
    names = [k for k in files if k != "<dirs>"]
    gomods, n3, m3 = gofetch.bring(files.get, names, out, MAX_ALL)
    crates, n4, m4, _ = rustfetch.bring(files.get, names, out, MAX_ALL)
    solcs, n5, m5 = solfetch.bring(tar, names, out)
    import toolbox  # Go, Bun, Deno when the project needs them and the machine lacks them
    tools = toolbox.wanted({k: v for k, v in files.items() if k != "<dirs>"})
    n6, m6 = toolbox.bring(tools, out, get)
    rogue = rogue_registries(files)
    return {**info, "rogue_registries": rogue, "packages": len(places), "wheels": wheels, "gomods": gomods, "crates": crates, "solcs": solcs, "tools": sorted(tools),
            "notes": notes + n2 + n3 + n4 + n5 + n6, "missing": missing + m2 + m3 + m4 + m5 + m6 + info.pop("sub_notes", [])}
