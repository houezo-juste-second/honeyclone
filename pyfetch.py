"""Brings the Python packages a project needs, as ready-made wheels only.

Nothing is built or run on this machine: a package that exists only as source
code is not brought, and the test is then marked as not complete. Every file
is checked against the fingerprint that PyPI gives for it.
"""
import configparser, json, re, tarfile, tomllib, urllib.parse
from concurrent.futures import ThreadPoolExecutor

PYPI = "https://pypi.org/pypi/"
FILES = "https://files.pythonhosted.org/"
PY = (3, 12, 3)
GLIBC = 39  # the machine runs glibc 2.39
ENV = {"python_version": "3.12", "python_full_version": "3.12.3", "sys_platform": "linux", "platform_system": "Linux", "os_name": "posix",
       "platform_machine": "x86_64", "implementation_name": "cpython", "platform_python_implementation": "CPython", "platform_release": "", "implementation_version": "3.12.3"}
VERSION_VARS = {"python_version", "python_full_version", "implementation_version"}
TEST_GROUPS = re.compile(r"^(tests?|testing|dev|develop|ci|pytest)$")
MAX = 300


def norm(name):
    return re.sub(r"[-_.]+", "-", name).lower()


# ---- versions ----

def ver(s):
    m = re.match(r"\s*v?(\d+(?:\.\d+)*)(.*)", s)
    if not m:
        return None
    return tuple(int(x) for x in m[1].split(".")), bool(re.search(r"(a|b|c|rc|alpha|beta|pre|preview|dev)\d*", m[2], re.I))


def cmp(a, b):
    n = max(len(a), len(b))
    a, b = a + (0,) * (n - len(a)), b + (0,) * (n - len(b))
    return (a > b) - (a < b)


def one_spec(v, op, want):
    if op == "===":
        return v == want
    x, w = ver(v), want.rstrip("*").rstrip(".")
    y = ver(w)
    if not x or not y:
        return False
    a, b = x[0], y[0]
    if want.endswith("*"):
        same = a[:len(b)] == b
        return same if op == "==" else not same if op == "!=" else False
    c = cmp(a, b)
    if op == "~=":
        return c >= 0 and a[:len(b) - 1] == b[:-1]
    return {"==": c == 0, "!=": c != 0, ">=": c >= 0, "<=": c <= 0, ">": c > 0, "<": c < 0}.get(op, False)


def fits_spec(v, spec):
    for part in [p.strip() for p in spec.split(",") if p.strip()]:
        m = re.fullmatch(r"(===|==|!=|~=|>=|<=|>|<)\s*(\S+)", part)
        if not m or not one_spec(v, m[1], m[2]):
            return False
    return True


# ---- markers such as: python_version >= "3.8" and extra == "test" ----

def marker(text, extras=()):
    toks = re.findall(r"\(|\)|'[^']*'|\"[^\"]*\"|===|==|!=|~=|>=|<=|<|>|not\s+in\b|\bin\b|\band\b|\bor\b|[A-Za-z_][\w.]*", text)
    pos = [0]

    def peek():
        return toks[pos[0]] if pos[0] < len(toks) else None

    def take():
        pos[0] += 1
        return toks[pos[0] - 1]

    def value():
        t = take()
        if t[0] in "'\"":
            return "s", t[1:-1]
        return "v", t

    def atom():
        if peek() == "(":
            take()
            r = expr()
            take()
            return r
        (ka, a), op, (kb, b) = value(), re.sub(r"\s+", " ", take()), value()
        var = a if ka == "v" else b if kb == "v" else None
        if var == "extra":
            other = norm(b if ka == "v" else a)
            return (other in extras) == (op == "==")
        a = ENV.get(a, "") if ka == "v" else a
        b = ENV.get(b, "") if kb == "v" else b
        if op in ("in", "not in"):
            return (a in b) == (op == "in")
        if var in VERSION_VARS and op not in ("in", "not in"):
            return one_spec(a, op, b) if ka == "v" else one_spec(b, {">": "<", "<": ">", ">=": "<=", "<=": ">="}.get(op, op), a)
        return {"==": a == b, "!=": a != b}.get(op, False)

    def and_expr():
        r = atom()
        while peek() == "and":
            take()
            r = atom() and r
        return r

    def expr():
        r = and_expr()
        while peek() == "or":
            take()
            r = and_expr() or r
        return r

    try:
        return bool(expr())
    except (IndexError, ValueError):
        return True  # unknown: bring it, at worst one package too many


# ---- requirements ----

REQ = re.compile(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)\s*(?:\[([^\]]*)\])?\s*\(?([^;()@]*)\)?\s*(@\s*\S+)?\s*(?:;\s*(.*))?$")


def parse(line):
    """'name[extra] >=1,<2 ; marker' -> (name, extras, spec, marker) or None."""
    m = REQ.match(line)
    if not m:
        return None
    if m[4]:
        return "url"
    extras = {norm(x) for x in (m[2] or "").split(",") if x.strip()}
    return norm(m[1]), extras, re.sub(r"\s+", "", m[3] or ""), (m[5] or "").strip()


def poetry_spec(v):
    if isinstance(v, dict):
        v = v.get("version", "")
    v = str(v).strip()
    if v in ("", "*"):
        return ""
    if v[0] in "^~" and ver(v[1:]):
        return ">=" + v[1:].lstrip("=")
    return v if re.match(r"[<>=!~]", v) else "==" + v


class Tar:
    def __init__(self, path):
        self.files = {}
        with tarfile.open(path) as t:
            for i in t:
                n = i.name.removeprefix("./")
                if i.isfile() and i.size < 5 << 20 and (n.count("/") <= 3) and "node_modules/" not in n and re.search(r"(\.toml|\.txt|\.cfg|\.lock|\.in|\.ini|setup\.py)$", n):
                    self.files[n] = t.extractfile(i).read().decode("utf-8", "replace")
            self.names = set(i.name.removeprefix("./") for i in t.getmembers())

    def get(self, n):
        return self.files.get(n)

    def view(self, d):
        """The same project files, seen from folder d."""
        if not d:
            return self
        v = Tar.__new__(Tar)
        v.files = {k[len(d) + 1:]: x for k, x in self.files.items() if k.startswith(d + "/")}
        v.names = {k[len(d) + 1:] for k in self.names if k.startswith(d + "/")}
        return v


def py_roots(tar):
    """The top project and every folder with its own Python project file,
    such as backend/ or api/ in a mixed repo."""
    import fetch
    roots = [""] if is_python(tar) else []
    marks = ("pyproject.toml", "setup.py", "requirements.txt", "uv.lock", "poetry.lock", "setup.cfg")
    subs = sorted({n.rsplit("/", 1)[0] for n in tar.names if n.count("/") in (1, 2) and n.rsplit("/", 1)[-1] in marks})
    for d in subs:
        if not re.search(fetch.SKIP_DIR, d) and d not in roots and not any(d.startswith(r + "/") for r in roots if r):
            roots.append(d)
    return roots[:6]


def wanted(tar):
    """What the project asks for, as text lines, and notes."""
    lines, notes = [], []
    py = tar.get("pyproject.toml")
    data = {}
    if py:
        try:
            data = tomllib.loads(py)
        except tomllib.TOMLDecodeError:
            notes.append("pyproject.toml unreadable")
    project = data.get("project", {}) if isinstance(data.get("project"), dict) else {}
    lines += [x for x in project.get("dependencies", []) if isinstance(x, str)]
    for k, v in (project.get("optional-dependencies") or {}).items():
        if TEST_GROUPS.match(k) and isinstance(v, list):
            lines += [x for x in v if isinstance(x, str)]
    groups = data.get("dependency-groups") or {}

    def group(k, seen=()):
        out = []
        for x in groups.get(k, []) if isinstance(groups.get(k), list) else []:
            if isinstance(x, str):
                out.append(x)
            elif isinstance(x, dict) and x.get("include-group") not in seen:
                out += group(x.get("include-group"), seen + (k,))
        return out

    for k in groups:
        if TEST_GROUPS.match(k):
            lines += group(k)
    lines += [x for x in (data.get("build-system") or {}).get("requires", []) if isinstance(x, str)]
    poetry = (data.get("tool") or {}).get("poetry") or {}
    tables = [poetry.get("dependencies") or {}] + [g.get("dependencies") or {} for k, g in (poetry.get("group") or {}).items() if TEST_GROUPS.match(k) and isinstance(g, dict)] + [(poetry.get("dev-dependencies") or {})]
    for t in tables:
        for n, v in t.items():
            if norm(n) != "python" and not (isinstance(v, dict) and ("path" in v or "git" in v or "url" in v)):
                lines.append(n + poetry_spec(v))
    cfg = tar.get("setup.cfg")
    if cfg:
        c = configparser.ConfigParser(interpolation=None)
        try:
            c.read_string(cfg)
            lines += [x for x in c.get("options", "install_requires", fallback="").splitlines() if x.strip()]
            if c.has_section("options.extras_require"):
                for k, v in c.items("options.extras_require"):
                    if TEST_GROUPS.match(k):
                        lines += [x for x in v.splitlines() if x.strip()]
        except configparser.Error:
            notes.append("setup.cfg unreadable")
    if "setup.py" in tar.names:
        lines.append("setuptools")
    reqs = sorted(n for n in tar.files if re.fullmatch(r"(requirements[^/]*|[^/]*-requirements|requirements/[^/]+)\.(txt|in)", n) and not re.search(r"(doc|lint|type|mypy|bench)", n))
    seen = set()

    def reqfile(n, depth=0):
        if n in seen or depth > 5 or n not in tar.files:
            return
        seen.add(n)
        for raw in tar.files[n].splitlines():
            x = re.sub(r"(^|\s)#.*", "", raw).split(" --hash")[0].strip().rstrip("\\").strip()
            m = re.match(r"(-r|--requirement)\s*(\S+)", x)
            if m:
                reqfile(re.sub(r"^\./", "", (n.rsplit("/", 1)[0] + "/" if "/" in n else "") + m[2]), depth + 1)
            elif x and not x.startswith("-"):
                lines.append(x)

    for n in reqs:
        reqfile(n)
    has_tests = any(re.match(r"(tests?/|conftest\.py|pytest\.ini|tox\.ini)", n) for n in tar.names)
    if has_tests and not any(norm(str(x)).startswith(("pytest", "unittest2", "nose")) for x in lines):
        lines.append("pytest")
        notes.append("pytest added to run the tests")
    return lines, notes


# ---- wheels ----

def wheel_fits(filename):
    m = re.fullmatch(r"[^-]+-[^-]+(?:-\d[^-]*)?-([^-]+)-([^-]+)-([^-]+)\.whl", filename)
    if not m:
        return 0
    pys, abis, plats = (set(x.split(".")) for x in m.groups())
    py_ok = bool(pys & {"py3", "py312", "cp312", "py2.py3"}) or any(re.fullmatch(r"cp3(\d+)", p) and int(p[3:]) <= 12 and "abi3" in abis for p in pys)
    abi_ok = bool(abis & {"none", "abi3", "cp312"})
    plat = 0
    for p in plats:
        if p == "any":
            plat = max(plat, 1)
        m2 = re.fullmatch(r"manylinux(1|2010|2014|_(\d+)_(\d+))_x86_64", p)
        if m2 and (not m2[2] or (int(m2[2]) == 2 and int(m2[3]) <= GLIBC)):
            plat = max(plat, 2)
    return plat if py_ok and abi_ok else 0


def other_os_only(filenames):
    return filenames and not any(re.search(r"(linux|-any\.whl$)", f) for f in filenames) and all(f.endswith(".whl") for f in filenames)


class Resolver:
    def __init__(self, get):
        self.get, self.cache, self.chosen, self.missing, self.notes = get, {}, {}, set(), []

    def project(self, name, version=None):
        key = (name, version)
        if key not in self.cache:
            url = PYPI + urllib.parse.quote(name) + ("/" + urllib.parse.quote(version) if version else "") + "/json"
            for attempt in range(2):  # PyPI sometimes fails once: ask again
                try:
                    self.cache[key] = json.loads(self.get(url, 40 << 20))
                    break
                except Exception:
                    self.cache[key] = None
            if self.cache[key] is None:
                self.missing.add("Python package not found or PyPI did not answer: " + name)  # said plainly, never silent
        return self.cache[key]

    def pick(self, name, spec):
        p = self.project(name)
        if not p:
            return None, "not on PyPI: " + name
        best = None
        pinned_pre = bool(re.search(r"==\s*\S*(a|b|rc|dev)", spec))
        for v, files in p.get("releases", {}).items():
            x = ver(v)
            if not x or (x[1] and not pinned_pre) or not fits_spec(v, spec):
                continue
            good = [f for f in files if not f.get("yanked") and f.get("packagetype") == "bdist_wheel" and wheel_fits(f["filename"])
                    and fits_spec(".".join(map(str, PY)), f.get("requires_python") or "")]
            if good and (best is None or cmp(x[0], ver(best[0])[0]) > 0):
                best = (v, max(good, key=lambda f: wheel_fits(f["filename"])))
        if best:
            return best, None
        if any(other_os_only([f["filename"] for f in files]) for files in p.get("releases", {}).values() if files):
            return "skip", None
        return None, "no ready-made package for " + name + (" " + spec if spec else "")

    def add(self, line, origin_extras=None):
        r = parse(line)
        if r == "url":
            self.missing.add("package from a link: " + re.sub(r"[^\w.@/:-]", "?", line)[:60])
            return
        if not r:
            return
        name, extras, spec, mk = r
        if mk and not marker(mk, origin_extras or set()):
            return
        if name in self.chosen:
            v, done = self.chosen[name]
            if v != "skip" and not fits_spec(v, spec):
                self.notes.append(f"two versions asked for {name}: kept {v}")
            new = extras - done
            if new and v != "skip":
                done |= new
                self.deps(name, v, new)
            return
        if len(self.chosen) >= MAX:
            raise RuntimeError("too many Python packages")
        best, why = self.pick(name, spec)
        if why:
            self.missing.add(why)
            return
        if best == "skip":
            self.chosen[name] = ("skip", set())
            return
        v, f = best
        if not f["url"].startswith(FILES):
            self.missing.add("odd download place for " + name)
            return
        self.chosen[name] = (v, set(extras))
        self.files.append((name, f["url"], f["digests"]["sha256"]))
        self.deps(name, v, extras)

    def deps(self, name, v, extras):
        p = self.project(name, v)
        for d in (p or {}).get("info", {}).get("requires_dist") or []:
            self.add(d, extras)

    def run(self, lines):
        self.files = []
        for x in lines:
            self.add(x)
        return self.files


def from_uv_lock(text):
    """uv.lock names exact files and fingerprints. Only what the project and
    its test groups need is brought, not the tools for docs or style."""
    by = {}
    for p in tomllib.loads(text).get("package", []):
        by.setdefault(norm(p.get("name", "")), []).append(p)
    roots = [p for ps in by.values() for p in ps if "editable" in p.get("source", {}) or "virtual" in p.get("source", {})]
    todo = []
    for r in roots:
        todo += r.get("dependencies", [])
        for k, v in list((r.get("optional-dependencies") or {}).items()) + list((r.get("dev-dependencies") or {}).items()):
            if TEST_GROUPS.match(k):
                todo += v
    if not roots:  # unusual lock: bring all of it
        todo = [{"name": n} for n in by]
    files, missing, seen = [], set(), set()
    while todo:
        d = todo.pop()
        name = norm(d.get("name", ""))
        if (d.get("marker") and not marker(d["marker"])) or name not in by:
            continue
        extras = tuple(sorted(norm(x) for x in d.get("extra", [])))
        if (name, extras) in seen:
            continue
        first = not any(n == name for n, _ in seen)
        seen.add((name, extras))
        cands = [p for p in by[name] if not ("editable" in p.get("source", {}) or "virtual" in p.get("source", {}))]
        if not cands:
            continue
        p = max(cands, key=lambda p: (ver(p.get("version", "0")) or ((0,), False))[0])
        todo += [] if not first else p.get("dependencies", [])
        for e in extras:
            todo += (p.get("optional-dependencies") or {}).get(e, [])
        if not first:
            continue
        if p.get("source", {}).get("registry", "").rstrip("/") != "https://pypi.org/simple":
            missing.add("package not from PyPI: " + name)
            continue
        wheels = p.get("wheels", [])
        good = [w for w in wheels if wheel_fits(w.get("url", "").rsplit("/", 1)[-1]) and w.get("url", "").startswith(FILES) and str(w.get("hash", "")).startswith("sha256:")]
        if good:
            w = max(good, key=lambda w: wheel_fits(w["url"].rsplit("/", 1)[-1]))
            files.append((name, w["url"], w["hash"][7:]))
        elif not other_os_only([w.get("url", "").rsplit("/", 1)[-1] for w in wheels]):
            missing.add("no ready-made package for " + name)
    return files, missing


def is_python(tar):
    return any(n in tar.names for n in ("pyproject.toml", "setup.py", "setup.cfg", "requirements.txt", "tox.ini", "pytest.ini", "conftest.py", "uv.lock", "poetry.lock")) \
        or any(re.fullmatch(r"(tests?/)?test_[^/]*\.py", n) for n in tar.names)


def one_root(tar, get, where):
    notes, missing = [], set()
    lock = tar.get("uv.lock")
    files = None
    if lock:
        try:
            files, missing = from_uv_lock(lock)
            notes.append("versions from uv.lock" + where)
        except (tomllib.TOMLDecodeError, KeyError, TypeError, AttributeError):
            notes.append("uv.lock unreadable" + where)
    if files is None:
        lines, n2 = wanted(tar)
        notes += [n + where for n in n2]
        r = Resolver(get)
        try:
            files = r.run(lines)
        except RuntimeError as e:
            from fetch import Refused
            raise Refused(str(e))
        missing |= r.missing
        notes += r.notes[:5]
        if lines:
            notes.append("no Python lock file" + where + ": versions chosen today")
    return files, notes, missing


def packages(tar_path, out, get):
    """Downloads wheels into out/w<n>.whl and lists them in out/wheels.json.
    out/pyroots.json lists the Python projects of the repo."""
    tar = Tar(tar_path)
    roots = py_roots(tar)
    json.dump(roots, open(out + "/pyroots.json", "w"))
    if not roots:
        json.dump([], open(out + "/wheels.json", "w"))
        return 0, [], []
    files, notes, missing, seen = [], [], set(), set()
    for d in roots:
        f, n, m = one_root(tar.view(d), get, f" in {d}/" if d else "")
        notes += n
        missing |= m
        for x in f:  # one version of each package: the first project's
            if norm(x[0]) not in seen:
                seen.add(norm(x[0]))
                files.append(x)

    import fetch, hashlib
    count = fetch.Counter(len(files))

    def one(a):
        n, (name, url, sha) = a
        b = fetch.cached("pypi", sha, url, 100 << 20, lambda b: hashlib.sha256(b).hexdigest() == sha)
        count.tick()
        if hashlib.sha256(b).hexdigest() != sha:
            from fetch import Refused
            raise Refused("a Python package does not match its fingerprint: " + name)
        open(f"{out}/w{n}.whl", "wb").write(b)
        return name

    with ThreadPoolExecutor(8) as ex:
        names = list(ex.map(one, enumerate(files)))
    json.dump(names, open(out + "/wheels.json", "w"))
    # name and version of each wheel (from its file name): checked against known malware
    json.dump([[n, u.rsplit("/", 1)[-1].split("-")[1]] for n, u, _ in files], open(out + "/pylist.json", "w"))
    return len(names), notes, sorted(missing)[:10]
