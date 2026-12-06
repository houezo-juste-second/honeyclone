"""Tools the machine does not hold, brought when a project needs them.

A closed list of official sources, each file checked against the fingerprint
its maker publishes. The project never chooses a source or a file: it can
only make Honeyclone see that it needs Go, Bun or Deno. Everything is
downloaded on this computer, kept in a cache, and given to the machine,
which still has no network.
"""
import hashlib, io, json, os, re, shutil, tarfile, time, urllib.error, urllib.parse, urllib.request, zipfile

CACHE = os.path.expanduser("~/.baitroom-cache/tools")
HAVE_GO = (1, 27, 4)  # the Go inside the machine (vm.py)
ALLOWED = ("go", "bun", "deno")  # what the person allowed Honeyclone to bring


def ver(s):
    return tuple(int(x) for x in re.findall(r"\d+", s)[:3])


def wanted(files, missing=()):
    """files: {path: text} of the project (fetch.project_files), missing: tool
    names the machine reported as absent. -> {tool: version wish or ""}."""
    out = {}
    for path, text in files.items():
        if not isinstance(text, str):
            continue
        name = path.rsplit("/", 1)[-1]
        if name == "go.mod":
            m = re.search(r"(?m)^toolchain\s+go(\d+\.\d+(?:\.\d+)?)", text) or re.search(r"(?m)^go\s+(\d+\.\d+(?:\.\d+)?)", text)
            if m and ver(m[1]) > HAVE_GO:
                out["go"] = max(out.get("go", ""), m[1], key=lambda v: ver(v) if v else ())
        elif name in ("bun.lock", "bun.lockb", "bunfig.toml"):
            out.setdefault("bun", "")
        elif name in ("deno.json", "deno.jsonc", "deno.lock"):
            out.setdefault("deno", "")
        elif name == "package.json":
            m = re.search(r'"packageManager"\s*:\s*"bun@(\d+\.\d+\.\d+)', text)
            if m:
                out["bun"] = m[1]
            elif re.search(r'"(?:[^"]+)"\s*:\s*"[^"]*\bbun (?:run|test|install|x)\b', text):
                out.setdefault("bun", "")
            if re.search(r'"(?:[^"]+)"\s*:\s*"[^"]*\bdeno (?:run|task|test)\b', text):
                out.setdefault("deno", "")
    for t in missing:
        if t in ALLOWED:
            out.setdefault(t, "")
    return {t: v for t, v in out.items() if t in ALLOWED}


def _latest_github(repo, get):
    day = time.strftime("%Y-%m-%d")
    path = f"{CACHE}/{repo.replace('/', '_')}-{day}.json"
    if not os.path.exists(path):
        os.makedirs(CACHE, exist_ok=True)
        open(path, "wb").write(get(f"https://api.github.com/repos/{repo}/releases/latest", 2 << 20))
    return json.load(open(path))["tag_name"]


def _go(version, get):
    """The newest Go release of the wanted line (1.28 -> 1.28.x)."""
    rel = json.loads(get("https://go.dev/dl/?mode=json&include=all", 8 << 20))
    want = ver(version)
    best = None
    for r in rel:
        v = ver(r["version"])
        if r.get("stable") and v[:2] == want[:2] and v >= want and (best is None or v > ver(best["version"])):
            best = r
    if not best:
        raise LookupError(f"Go {version} is not on go.dev")
    f = next(f for f in best["files"] if f["os"] == "linux" and f["arch"] == "amd64" and f["kind"] == "archive")
    return best["version"], "https://go.dev/dl/" + f["filename"], f["sha256"]


def _bun(version, get):
    tag = "bun-v" + version if version else _latest_github("oven-sh/bun", get)
    base = f"https://github.com/oven-sh/bun/releases/download/{tag}/"
    sums = get(base + "SHASUMS256.txt", 1 << 20).decode()
    m = re.search(r"(?m)^([0-9a-f]{64})\s+bun-linux-x64-baseline\.zip$", sums)
    if not m:
        raise LookupError("no fingerprint for Bun " + tag)
    return tag, base + "bun-linux-x64-baseline.zip", m[1]


def _deno(version, get):
    tag = "v" + version if version else _latest_github("denoland/deno", get)
    base = f"https://github.com/denoland/deno/releases/download/{tag}/"
    m = re.search(r"\b([0-9a-f]{64})\b", get(base + "deno-x86_64-unknown-linux-gnu.zip.sha256sum", 1 << 16).decode())
    if not m:
        raise LookupError("no fingerprint for Deno " + tag)
    return tag, base + "deno-x86_64-unknown-linux-gnu.zip", m[1]


SOURCES = {"go": _go, "bun": _bun, "deno": _deno}
# Official sources send downloads on to their file hosts: only these are followed.
FILE_HOSTS = ("go.dev", "dl.google.com", "github.com", "api.github.com", "objects.githubusercontent.com", "release-assets.githubusercontent.com")


class _Follow(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        host = urllib.parse.urlsplit(newurl).hostname or ""
        if urllib.parse.urlsplit(newurl).scheme != "https" or host not in FILE_HOSTS:
            raise ValueError("a download was sent to an unknown host: " + host)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_WEB = urllib.request.build_opener(_Follow)


def get(url, most):
    for n in range(3):
        try:
            parts, size = [], 0
            with _WEB.open(urllib.request.Request(url, headers={"User-Agent": "honeyclone"}), timeout=60) as r:
                while chunk := r.read(1 << 20):
                    size += len(chunk)
                    if size > most:
                        raise ValueError("file too big")
                    parts.append(chunk)
            return b"".join(parts)
        except (OSError, urllib.error.URLError) as e:
            if n == 2:
                raise
            time.sleep(3)


def bring(tools, out, _unused=None):
    """Puts each tool under out/tools/ (go/ and bin/). Returns (notes, missing)."""
    notes, missing = [], []
    for tool, version in sorted(tools.items()):
        try:
            tag, url, sha = SOURCES[tool](version, get)
            path = f"{CACHE}/{sha}"
            if not os.path.exists(path):
                data = get(url, 400 << 20)
                if hashlib.sha256(data).hexdigest() != sha:
                    raise ValueError(f"{tool} does not match its published fingerprint")
                os.makedirs(CACHE, exist_ok=True)
                open(path + ".part", "wb").write(data)
                os.replace(path + ".part", path)
            data = open(path, "rb").read()
            if hashlib.sha256(data).hexdigest() != sha:
                raise ValueError(f"{tool} in the cache does not match its fingerprint")
            os.makedirs(out + "/tools/bin", exist_ok=True)
            if tool == "go":
                with tarfile.open(fileobj=io.BytesIO(data)) as t:
                    t.extractall(out + "/tools", filter="data")  # -> tools/go
            else:
                with zipfile.ZipFile(io.BytesIO(data)) as z:
                    name = next(n for n in z.namelist() if n.rsplit("/", 1)[-1] == tool)
                    open(f"{out}/tools/bin/{tool}", "wb").write(z.read(name))
                    os.chmod(f"{out}/tools/bin/{tool}", 0o755)
                if tool == "bun":
                    os.symlink("bun", out + "/tools/bin/bunx")
            notes.append(f"{tool} {tag.lstrip('bun-v').lstrip('v')} brought from its official source, fingerprint checked")
        except Exception as e:
            missing.append(f"{tool} could not be brought: {str(e)[:80]}")
    return notes, missing
