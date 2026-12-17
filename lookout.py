"""The first look, before any machine starts: Honeyclone reads the code
without running it (seconds), and asks whether this very code is already
known as bad. Never a reason to skip the machine: the repos of the fake job
interviews had no antivirus detection at all. Its findings are SUSPECT, not
CAUGHT: reading shows what code could do, only the machine shows what it does.

    known(tree)          -> the alert of a circle on Gno for this code, or None
    read(path)           -> [short facts]  (repo.tar, a sample's zip, a folder)
    guarddog(path, kind) -> [short facts]  (Datadog's free scanner, if installed)

Everything is read in memory, nothing is unpacked or run.
"""
import base64, io, ipaddress, json, os, re, shutil, signal, subprocess, tarfile, tempfile, urllib.request, zipfile

MAX_FILE, MAX_FILES, MAX_TOTAL = 1 << 20, 6000, 60 << 20
ARCHIVES = (".tgz", ".tar.gz", ".tar", ".zip", ".whl", ".egg", ".vsix", ".crx")
CODE = re.compile(r"(?i)\.(js|cjs|mjs|jsx|ts|tsx|py|pyw|sh|bash|zsh|ps1|psm1|bat|cmd|vbs|php|rb|pl)$")
AUTO = re.compile(r"(?i)(^|/)(package\.json|setup\.py|setup\.cfg|pyproject\.toml|tasks\.json|SKILL\.md|Makefile|\.npmrc|install\.sh|postinstall\.\w+|preinstall\.\w+)$")
import room
from room import SHADY_HOSTS, LOOKUP_HOSTS  # the same lists as the machine
WEBHOOK = re.compile(r"discord(?:app)?\.com/api/webhooks/\d+|api\.telegram\.org/bot\d+:")
# Places where a computer keeps what thieves want
SECRET_PLACES = re.compile(r"(?i)Login Data|Local Extension Settings|nkbihfbeogaeaoehlefnkodbefgpgknn|bfnaelmomeimhlpmgjnjophhpkkoljpa|"
                           r"exodus[/\\. ]wallet|Electrum[/\\]wallets|\.ssh[/\\]id_(?:rsa|ed25519)|login\.keychain|logins\.json|key4\.db|"
                           r"Telegram Desktop[/\\]tdata|discord[/\\]Local Storage|solana[/\\]id\.json|Local State['\"]|Ethereum[/\\]keystore|Cookies['\"]")
SECRET_WORDS = ("login data", "local extension settings", "nkbihfbeogaeaoehlefnkodbefgpgknn", "bfnaelmomeimhlpmgjnjophhpkkoljpa", "wallet", "id_rsa",
                "id_ed25519", "keychain", "logins.json", "key4.db", "tdata", "local storage", "id.json", "local state", "keystore", "cookies")
PIPE_SHELL = re.compile(r"(?i)\b(curl|wget)\b[^|\n;]{0,300}\|\s*(sudo\s+)?(ba|z|da)?sh\b|(iwr|irm|invoke-webrequest|invoke-restmethod|downloadstring)\b[^\n]{0,300}\|\s*iex\b|\biex\s*\(\s*\(?new-object")
EVAL_DECODED = re.compile(r"(?:\beval|\bnew Function|\bFunction)\s*\([^\n]{0,400}?(atob\(|Buffer\.from\([^)]{0,200}base64|fromCharCode|\\x[0-9a-f]{2}\\x)"
                          r"|\b(exec|eval)\s*\([^\n]{0,400}?(b64decode|a85decode|b32decode|zlib\.decompress|marshal\.loads|bytes\.fromhex|codecs\.decode|urlopen\(|requests\.get\()")
MANGLED = re.compile(r"\b_0x[0-9a-f]{4,6}\b")
PERSIST = re.compile(r"(?i)CurrentVersion\\{1,2}Run\b|schtasks(\.exe)?\s+/create|Library/LaunchAgents/[\w.-]+\.plist|launchctl\s+(load|bootstrap)")
PROGRAM_URL = re.compile(r"(?i)https?://[^\s'\"`]{3,200}\.(exe|scr|msi|hta|vbs|ps1)\b")
IP_URL = re.compile(r"(?i)\b(?:https?|wss?|tcp)://(\d{1,3}(?:\.\d{1,3}){3})\b")
PLAIN_IPS = {"93.184.216.34", "8.8.8.8", "8.8.4.4", "1.1.1.1", "1.0.0.1", "9.9.9.9", "208.67.222.222", "0.0.0.0", "255.255.255.255"}
TEST_DIR = re.compile(r"(?i)(^|/)(tests?|__tests__|spec|fixtures?|examples?|docs?|testdata|benchmarks?)/")


def public_ip(s):
    return room.public_ip(s) and s not in PLAIN_IPS


def host_in(h, hosts):
    h = (h or "").lower()
    return any(h == x or h.endswith("." + x) for x in hosts)


def files_of(path, password=b"infected"):
    """(name, bytes) of every small text file: a tar, a zip (a research
    sample, opened with its password), and the archives inside them (an npm
    .tgz, a Python wheel or sdist), or a folder. Read in memory only."""
    out, total = [], [0]

    def keep(name, data):
        if len(out) < MAX_FILES and total[0] < MAX_TOTAL and len(data) <= MAX_FILE:
            total[0] += len(data)
            out.append((name, data))

    def wanted(name, size):
        """Opened only when it may matter: code, what runs by itself, archives."""
        name = name.split("!")[-1]
        low = name.lower()
        if low.endswith(ARCHIVES):
            return size <= MAX_FILE * 16
        return size <= MAX_FILE and bool(CODE.search(low) or AUTO.search(name) or (low.endswith(".json") and "node_modules/" not in low))

    def walk(name, data, depth):
        low = name.lower()
        if depth < 3 and low.endswith(ARCHIVES):
            try:
                if low.endswith((".zip", ".whl", ".egg", ".vsix", ".crx")):
                    z = zipfile.ZipFile(io.BytesIO(data))
                    for i in z.infolist()[:MAX_FILES]:
                        if not i.is_dir() and wanted(i.filename, i.file_size):  # decrypting is slow: only what matters
                            walk(name + "!" + i.filename, z.read(i, pwd=password), depth + 1)
                else:
                    with tarfile.open(fileobj=io.BytesIO(data)) as t:
                        for i in t:
                            if i.isfile() and wanted(i.name, i.size):
                                walk(name + "!" + i.name, t.extractfile(i).read(), depth + 1)
                return
            except (zipfile.BadZipFile, tarfile.TarError, RuntimeError, EOFError, OSError, ValueError, NotImplementedError):
                pass
        if wanted(name, len(data)) and not low.endswith(ARCHIVES):
            keep(name, data)

    if os.path.isdir(path):
        for d, dirs, names in os.walk(path):
            dirs[:] = [x for x in dirs if x not in (".git", "node_modules")]
            for n in names:
                p = os.path.join(d, n)
                if not os.path.islink(p) and wanted(os.path.relpath(p, path), os.path.getsize(p)):
                    walk(os.path.relpath(p, path), open(p, "rb").read(), 0)
    else:
        walk(os.path.basename(path), open(path, "rb").read(), 0)
    return out


def short(name):
    """A file name as a fact: the last part, in the Gno answer format."""
    n = name.split("!")[-1].replace("\\", "/")
    n = "/".join(n.split("/")[-2:])
    return re.sub(r"[^a-z0-9./_-]", "-", n.lower())[:60]


def read(path):
    """Facts from reading the code (format of the machine's facts: kind:detail)."""
    found = []

    def say(kind, detail=""):
        f = f"{kind}:{detail}" if detail else kind
        if f not in found:
            found.append(f)

    for name, data in files_of(path):
        text = data[:MAX_FILE].decode("utf-8", errors="replace")
        inner = name.split("!")[-1]
        base = inner.rsplit("/", 1)[-1]
        auto = bool(AUTO.search(inner))
        # what runs by itself: install hooks, a VS Code task at folder open, a skill's steps
        if base == "package.json":
            try:
                scripts = (json.loads(text).get("scripts") or {})
            except (ValueError, AttributeError):
                scripts = {}
            for k in ("preinstall", "install", "postinstall", "prepare"):
                v = str(scripts.get(k, "")) if isinstance(scripts, dict) else ""
                if re.search(r"(?i)\b(curl|wget|powershell|iwr|certutil|bitsadmin)\b|base64", v):
                    say("install-runs", k)
        if base == "tasks.json" and re.search(r'"runOn"\s*:\s*"folderOpen"', text):
            say("runs-at-folder-open", short(name))
        low = text.lower()  # cheap word checks first: the patterns run only where a word was seen
        if auto and "|" in text and any(w in low for w in ("curl", "wget", "iex")) and PIPE_SHELL.search(text) \
                and not (inner.lower().endswith(".md") and base != "SKILL.md"):
            say("runs-download", short(name))
        if not CODE.search(inner) and not auto:
            continue
        if ("eval" in text or "Function" in text or "exec" in text) and EVAL_DECODED.search(text):
            say("runs-hidden-code", short(name))
        if text.count("_0x") >= 30 and len(MANGLED.findall(text)) >= 30:
            say("obfuscated", short(name))
        if len(text) > 4000 and re.search(r"\b(exec|eval)\s*\(", text) and re.search(r"b64decode|atob\(|Buffer\.from\(|decompress|fromhex", text) \
                and re.search(r"[A-Za-z0-9+/]{4000,}", text):
            say("hidden-blob", short(name))
        if sum(w in low for w in SECRET_WORDS) >= 2:
            places = {m.group(0).lower() for m in SECRET_PLACES.finditer(text)}
            if len(places) >= 2:
                say("looks-for-secrets", short(name))
        if any(w in low for w in ("currentversion", "schtasks", "launchagents", "launchctl")) and PERSIST.search(text):
            say("starts-with-system", short(name))
        if "webhooks/" in low or "api.telegram.org/bot" in low:
            for m in WEBHOOK.finditer(text):
                say("chat-webhook", "discord" if "discord" in m.group(0) else "telegram")
        named = []
        for h in SHADY_HOSTS + LOOKUP_HOSTS:
            if h in low and h != "api.telegram.org":  # Telegram bot libraries: only a bot address counts (chat-webhook)
                m = re.search(r"(?<![\w.-])((?:[a-z0-9-]+\.)*" + re.escape(h) + r")(?![\w-])", low)
                if m:
                    named.append(("shady-host" if h in SHADY_HOSTS else "ip-lookup", m.group(1)[:60]))
        if len(named) <= 2:  # three or more: a list of such services (a security tool), not their use
            for k, h in named:
                say(k, h)
        if not TEST_DIR.search(inner) and "://" in text:
            for ip in IP_URL.findall(text):
                if public_ip(ip):
                    say("raw-ip", ip)
            for m in PROGRAM_URL.finditer(text) if any(x in low for x in (".exe", ".scr", ".hta", ".vbs")) else ():
                if public_ip(re.sub(r"(?i)^\w+://([^/:]+).*", r"\1", m.group(0))):  # a program from a bare address
                    say("gets-program", short(m.group(0)))
        if len(found) >= 12:
            break
    return found[:12]


# Datadog's scanner, when installed (pip install guarddog). Only its rules
# that name a threat, not a capability: "can read files" is every program.
GUARDDOG_RULES = ("threat-process-download-exec", "threat-runtime-obfuscation-base64exec", "threat-runtime-obfuscation-dynamic-eval",
                  "threat-runtime-obfuscation-js-mangling", "threat-runtime-obfuscation-hidden-code", "threat-runtime-obfuscation-chr",
                  "threat-runtime-obfuscation-pyarmor", "threat-runtime-obfuscation-steganography", "threat-network-exfil-messenger",
                  "threat-network-exfil-sysinfo", "threat-network-dns-exfil", "threat-network-reverse-shell", "threat-filesystem-autostart",
                  "threat-runtime-keylogging", "threat-process-injection-dll", "threat-process-powershell-encoded", "threat-runtime-dynamic-loader",
                  "threat-runtime-self-propagation", "threat-setup-network-in-install", "threat-npm-dependency-confusion", "threat-runtime-screencapture",
                  "threat-process-cryptomining", "threat-filesystem-destruction")


# Which machine to start with: words that only matter on one system, or a
# wait / a date before acting. A hint changes the ORDER only: every machine
# still runs while nothing is caught, so a false hint costs a minute, no more.
HINTS = {
    "win": re.compile(r"(?i)\bpowershell\b|\btasklist\b|%appdata%|%localappdata%|process\.env\.(local)?appdata|platform\(\)\s*===?\s*['\"]win32|platform\s*===?\s*['\"]win32|os\.name\s*==\s*['\"]nt|sys\.platform\s*==\s*['\"]win32|\breg(\.exe)?\s+(add|query)\b|\\\\appdata\\\\|winreg|\bwmic\b|\.ps1\b"),
    "mac": re.compile(r"(?i)\bosascript\b|platform\(\)\s*===?\s*['\"]darwin|platform\s*===?\s*['\"]darwin|sys\.platform\s*==\s*['\"]darwin|library/keychains|find-generic-password|library/application support|launchagents"),
    "time": re.compile(r"setTimeout\([^)]{0,200}?\b\d{7,}\b|setInterval\([^)]{0,200}?\b\d{8,}\b|time\.sleep\(\s*\d{3,}|new Date\(\s*['\"]?20\d\d|Date\.now\(\)\s*[<>]=?\s*\d{12,}|datetime\(\s*20\d\d\s*,|getFullYear\(\)\s*[<>]=?\s*20\d\d"),
}


def hints(path):
    """{"win", "mac", "time"}: what the code seems to wait for (see HINTS)."""
    seen = set()
    for name, data in files_of(path):
        if "node_modules/" in name or "/test" in name.lower():
            continue
        text = data[:MAX_FILE].decode("utf-8", errors="replace")
        seen |= {k for k, rx in HINTS.items() if k not in seen and rx.search(text)}
        if len(seen) == len(HINTS):
            break
    return seen


# A date written in the code next to a clock: the day a time bomb may wake.
EPOCH = re.compile(r"(?i)(?:time|date|now|clock)[^\n]{0,60}?\b(1[7-9]\d{8})(\d{3})?\b|\b(1[7-9]\d{8})(\d{3})?\b[^\n]{0,60}?(?:time|date|now|clock)")
ISO = re.compile(r"(?i)(date|time)[^\n]{0,40}?['\"(]\s*(20[2-4]\d)([-, ])\s*(\d{1,2})[-, ]\s*(\d{1,2})")


def wake_dates(path, years=5):
    """Future dates (ISO) the code compares the clock with, up to `years` ahead:
    the far machine is set just after the latest, instead of a random day."""
    import datetime
    today = datetime.date.today()
    found = set()
    for name, data in files_of(path):
        if "node_modules/" in name:
            continue
        text = data[:MAX_FILE].decode("utf-8", errors="replace")
        for m in EPOCH.finditer(text):
            secs = int(m[1] or m[3])
            found.add(datetime.date.fromtimestamp(secs))
        for m in ISO.finditer(text):
            # JavaScript counts months from 0: Date.UTC(2027, 3, 1) is the 1st of April
            js = re.search(r"(Date\.UTC|new Date)\(\s*$", text[max(0, m.start(2) - 14):m.start(2)])
            month = int(m[4]) + (1 if m[3] == "," and js else 0)
            try:
                found.add(datetime.date(int(m[2]), month, int(m[5])))
            except ValueError:
                pass
    return sorted(d.isoformat() for d in found if today < d <= today + datetime.timedelta(days=365 * years))


def guarddog_cmd():
    return os.environ.get("HC_GUARDDOG") or shutil.which("guarddog") or next((p for p in (os.path.expanduser("~/gd/bin/guarddog"),) if os.path.exists(p)), None)


GUARDDOG_SECONDS = 240


def guarddog(path, kind):
    """kind: npm or pypi. -> ["scanner:<rule>"]. Empty when not installed."""
    gd = guarddog_cmd()
    if not gd:
        return []
    cmd = [gd, kind, "scan", path, "--output-format", "json"]
    for r in GUARDDOG_RULES:
        cmd += ["-r", r]
    if path.endswith(".zip"):
        cmd += ["--zip-password", "infected"]
    # Its own process group: at the time limit GuardDog AND the programs it
    # started (semgrep) are stopped. subprocess.run alone kills only GuardDog,
    # then waits forever for a child still holding the output (seen: 7 hours).
    try:
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        return []
    try:
        stdout, _ = p.communicate(timeout=GUARDDOG_SECONDS)
        out = json.loads(stdout.decode(errors="replace") or "{}")
    except (subprocess.TimeoutExpired, ValueError):
        return []
    finally:
        try:
            os.killpg(p.pid, signal.SIGKILL)  # what is left of the group, if anything
        except (ProcessLookupError, PermissionError):
            pass
        p.stdout.close()
        try:
            p.wait(timeout=10)
        except subprocess.TimeoutExpired:
            pass
    res = out.get("results") if isinstance(out, dict) else None
    if not isinstance(res, dict):
        return []
    return [f"scanner:{k}" for k, v in sorted(res.items()) if v and k in GUARDDOG_RULES][:6]


def guarddog_tar(tar_path):
    """A project (repo.tar): unpacked in a folder of its own (files only, no
    links, nothing run), scanned as npm and as Python."""
    if not guarddog_cmd():
        return []
    d = tempfile.mkdtemp()
    try:
        with tarfile.open(tar_path) as t:
            t.extractall(d, members=[m for m in t if m.isfile() and m.size <= MAX_FILE and ".." not in m.name.split("/") and not m.name.startswith("/")
                                     and "node_modules/" not in m.name], filter="data")
        kinds = (["npm"] if any(f == "package.json" for _, _, fs in os.walk(d) for f in fs) else []) + \
                (["pypi"] if any(f in ("setup.py", "pyproject.toml") or f.endswith(".py") for _, _, fs in os.walk(d) for f in fs) else [])
        return sorted({f for k in kinds for f in guarddog(d, k)})
    except (tarfile.TarError, OSError):
        return []
    finally:
        shutil.rmtree(d, ignore_errors=True)


# ---------- already known: the circles' alerts on Gno ----------
RPC = os.environ.get("HC_RPC", "https://rpc.onyx.testnets.gno.land")
ALERTS = os.environ.get("HC_ALERTS", "gno.land/r/g103kg8hm52cs0qnf2ldv6h8h86wdwcnqxdqk6kk/honeyclone/alerts")


def qeval(expr, timeout=6):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "abci_query",
                       "params": ["vm/qeval", base64.b64encode(f"{ALERTS}.{expr}".encode()).decode(), "0", False]}).encode()
    req = urllib.request.Request(RPC, body, {"Content-Type": "application/json", "User-Agent": "honeyclone"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        res = json.load(r)["result"]["response"]["ResponseBase"]
    if res.get("Error"):
        raise ValueError("refused")
    text = base64.b64decode(res.get("Data") or "").decode()
    m = re.match(r'^\("((?:[^"\\]|\\.)*)" string\)', text, re.S)
    return json.loads(f'"{m[1]}"') if m else text


# ---------- the same alerts on Base (evm/src/HoneycloneAlerts.sol) ----------
EVM_RPC = os.environ.get("HC_EVM_RPC", "https://sepolia.base.org")
EVM_ALERTS = os.environ.get("HC_EVM_ALERTS", "")  # the contract address, once deployed
EVM_CIRCLE = re.compile(r"(0x[0-9a-fA-F]{40}):([a-z0-9-]{3,32})")
GNO_CIRCLE = re.compile(r"g1[0-9a-z]{38}:[a-z0-9-]{3,32}")
LOOK = bytes.fromhex("2be7556d")  # look(address,string,bytes32): cast sig


def _word(n):
    return n.to_bytes(32, "big")


def look_data(owner, name, tree):
    """The call data of look(owner, name, tree), encoded by hand (no web3)."""
    t = tree + "0" * (64 - len(tree))  # a sha1 git tree fills the left 20 bytes
    b = name.encode()
    return LOOK + _word(int(owner, 16)) + _word(0x60) + bytes.fromhex(t) + _word(len(b)) + b + b"\0" * (-len(b) % 32)


def strings(ret, n):
    """n dynamic strings returned by a contract (ABI), checked."""
    out = []
    for i in range(n):
        at = int.from_bytes(ret[32 * i:32 * i + 32], "big")
        size = int.from_bytes(ret[at:at + 32], "big")
        if at + 32 + size > len(ret) or size > 4096:
            raise ValueError("bad answer")
        out.append(ret[at + 32:at + 32 + size].decode())
    return out


def eth_call(data, timeout=6):
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "eth_call",
                       "params": [{"to": EVM_ALERTS, "data": "0x" + data.hex()}, "latest"]}).encode()
    req = urllib.request.Request(EVM_RPC, body, {"Content-Type": "application/json", "User-Agent": "honeyclone"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        res = json.load(r)
    if "error" in res or not str(res.get("result", "")).startswith("0x"):
        raise ValueError("refused")
    return bytes.fromhex(res["result"][2:])


def look_evm(circle, tree):
    owner, name = EVM_CIRCLE.fullmatch(circle).groups()
    state, facts = strings(eth_call(look_data(owner, name, tree)), 2)
    return {"state": state, "facts": facts}


def known(tree, circles=None):
    """The first circle (HC_CIRCLES: ids separated by commas) with an alert
    about this code. A circle on Base is 0x<owner>:<name> (needs
    HC_EVM_ALERTS), one on Gno g1<owner>:<name>. None when nobody knows it, or
    the chain does not answer: the test goes on as usual."""
    ids = [c.strip() for c in (circles if circles is not None else os.environ.get("HC_CIRCLES", "").split(","))]
    ids = [c for c in ids if (EVM_CIRCLE.fullmatch(c) and EVM_ALERTS) or GNO_CIRCLE.fullmatch(c)]
    if not tree or not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", tree):
        return None
    for c in ids[:5]:
        try:
            r = look_evm(c, tree) if c.startswith("0x") else json.loads(qeval(f'Code("{c}", "{tree}")'))
        except Exception:
            continue
        if isinstance(r, dict) and r.get("state") in ("alert", "disputed"):
            return {"circle": c, "state": r["state"], "facts": str(r.get("facts", ""))[:300]}
    return None


OSV = "https://api.osv.dev/v1/querybatch"


def osv(pairs, timeout=20):
    """Known malware among packages, from OSV.dev (OpenSSF's public list of
    malicious npm and PyPI packages, the MAL-... entries). pairs: (ecosystem
    "npm" or "PyPI", name, version or None for any version). Returns
    [(ecosystem, name, version, "MAL-...")]. OSV not answering: [] (the
    test goes on as usual; this is a shortcut, never the only check)."""
    import urllib.request
    pairs = [(e, n, v) for e, n, v in pairs if n and re.fullmatch(r"[@\w./~+-]{1,214}", n)]
    found = []
    for i in range(0, len(pairs), 500):
        chunk = pairs[i:i + 500]
        body = json.dumps({"queries": [{"package": {"name": n, "ecosystem": e}, **({"version": v} if v else {})} for e, n, v in chunk]}).encode()
        try:
            req = urllib.request.Request(OSV, data=body, headers={"Content-Type": "application/json", "User-Agent": "honeyclone"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                results = json.loads(r.read(4 << 20)).get("results", [])
        except Exception:
            return found
        for (e, n, v), res in zip(chunk, results):
            for vuln in (res or {}).get("vulns", []) or []:
                if str(vuln.get("id", "")).startswith("MAL-"):
                    found.append((e, n, v, vuln["id"]))
                    break
    return found


def osv_project(out):
    """The packages a project brought (npmlist.json, pylist.json in its folder
    for the machine), checked against known malware."""
    pairs = []
    for f, eco in (("npmlist.json", "npm"), ("pylist.json", "PyPI")):
        try:
            pairs += [(eco, n, v or None) for n, v in json.load(open(os.path.join(out, f)))]
        except (OSError, ValueError, TypeError):
            pass
    return osv(pairs)


if __name__ == "__main__":
    import sys
    for p in sys.argv[1:]:
        print(p, read(p))
