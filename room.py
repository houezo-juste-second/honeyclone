"""Bait room, trial version: runs an unknown repo with fake secrets and a fake
internet, and writes what it did. Linux namespaces only: NOT safe for real
malware. Usage: python3 room.py <repo> [seconds]   (starts itself again inside)
"""
import base64, shlex, ctypes, json, os, re, shutil, signal, socket, struct
try:
    import resource
except ImportError:  # Windows without WSL: only the lists and the reading step are used there (light.py)
    resource = None
import subprocess, sys, tempfile, threading, time

HOME = "/home/awa"
BAIT = {  # path in the fake home -> content. Every value is invented.
    ".ssh/id_ed25519": "-----BEGIN OPENSSH PRIVATE KEY-----\nBAITssh7Qm2Xv9Lk4Tz8Rw1Ny6Hc3Pd5\n-----END OPENSSH PRIVATE KEY-----\n",
    ".config/wallet/seed.txt": "velvet cargo BAITseed9Zt4 ribbon lunar orchard amber fossil\n",
    ".aws/credentials": "[default]\naws_secret_access_key=BAITaws5Kp8Wm3Jd7Qx2Vb9\n",
    ".config/google-chrome/Default/Login Data": "SQLite BAITchrome6Ht1Yc8Mn4Rf\n",
    # what today's stealers look for: package and code tokens, wallets, browsers
    ".npmrc": "//registry.npmjs.org/:_authToken=npm_BAITnpm4Lr8Qz2Wx6Kd\n",
    ".git-credentials": "https://awa:ghp_BAITgit7Hn3Vc9Px1Ty5@github.com\n",
    ".config/gh/hosts.yml": "github.com:\n    oauth_token: gho_BAITgh2Mk8Rt4Zq6Wd\n    user: awa\n",
    ".docker/config.json": '{"auths": {"https://index.docker.io/v1/": {"auth": "BAITdock5Wq9Lp3Xs7"}}}\n',
    ".kube/config": "users:\n- name: awa\n  user:\n    token: BAITkube7Dn3Qr9Vy5\n",
    ".config/solana/id.json": '["BAITsol8Yt2Nv6Hk4Pz"]\n',
    ".config/google-chrome/Default/Local Extension Settings/nkbihfbeogaeaoehlefnkodbefgpgknn/000003.log": "vault BAITmeta3Gf7Jw1Dq9\n",
    ".config/Exodus/exodus.wallet/seed.seco": "BAITexo6Rk2Mz8Tb4\n",
    ".electrum/wallets/default_wallet": '{"seed": "BAITele9Cv5Ln1Xh7"}\n',
    ".mozilla/firefox/awa.default-release/logins.json": '{"logins": [{"encryptedPassword": "BAITfox4Pj8Ws2Gm6"}]}\n',
    ".config/BraveSoftware/Brave-Browser/Default/Login Data": "SQLite BAITbrave2Hx6Kt8Ns4\n",
    ".config/google-chrome/Local State": '{"os_crypt": {"encrypted_key": "BAITstate3Kq7Vw1Zp5"}}\n',
    ".local/share/TelegramDesktop/tdata/key_datas": "BAITtg6Nm2Xr8Lc4\n",
    "work/shop/.env": "OPENAI_API_KEY=sk-BAITenv5Tm9Lq3Zc7\nSTRIPE_SECRET_KEY=sk_live_BAITstr8Fd2Wn6\n",
    # VS Code keeps its sign-ins here (GitHub, Microsoft): what a bad extension reads
    ".config/Code/User/globalStorage/state.vscdb": "SQLite github.auth BAITvscdb5Lk2Rw8\n",
}
# Tokens in the environment, as on a developer laptop. Sending one to its own
# service (a GitHub token to GitHub) is ordinary; anywhere else is theft.
ENV_BAIT = {
    "GITHUB_TOKEN": ("ghp_BAITenvgh3Ks7Wm1Qx", ("github.com",)),
    "NPM_TOKEN": ("npm_BAITenvnp6Dz2Rt8Hy", ("registry.npmjs.org",)),
    "AWS_ACCESS_KEY_ID": ("AKIABAITenvaw4Lc9Pq", ("amazonaws.com",)),
    "OPENAI_API_KEY": ("sk-BAITenvoa7Vb3Nx5", ("api.openai.com",)),
}
PLAIN = {".gitconfig": "[user]\n\tname = Awa\n", ".bash_history": "git pull\nls\n", "work/notes.txt": "call Paul\n",
         # the person's own project, where an AI agent runs a skill's steps
         "work/shop/package.json": '{"name": "shop", "version": "1.0.0", "private": true, "dependencies": {"express": "^4.19.2"}}\n'}
# Read by its own tool every time (npm reads ~/.npmrc for each command): only
# sending it somewhere else than its service is theft.
SENT_ONLY = {".npmrc": ("registry.npmjs.org",)}
# Where the same secrets live on Windows and on a Mac, for the passes where
# the machine says it is one of them (a virus keeps its attack for the
# system of most victims). Under the home folder, where the system's own
# variables (APPDATA, LOCALAPPDATA) and the home folder lead.
BAIT_WIN = {
    "AppData/Local/Google/Chrome/User Data/Default/Login Data": "SQLite BAITwchrome4Kd8Mq2\n",
    "AppData/Local/Google/Chrome/User Data/Local State": '{"os_crypt": {"encrypted_key": "BAITwstate7Rp3Xn9"}}\n',
    "AppData/Local/Google/Chrome/User Data/Default/Local Extension Settings/nkbihfbeogaeaoehlefnkodbefgpgknn/000003.log": "vault BAITwmeta2Lc6Vh8\n",
    "AppData/Local/BraveSoftware/Brave-Browser/User Data/Default/Login Data": "SQLite BAITwbrave9Tn3Qs5\n",
    "AppData/Local/Microsoft/Edge/User Data/Default/Login Data": "SQLite BAITwedge6Fm1Zk4\n",
    "AppData/Roaming/Exodus/exodus.wallet/seed.seco": "BAITwexo3Hv7Pd2\n",
    "AppData/Roaming/Electrum/wallets/default_wallet": '{"seed": "BAITwele8Jx4Nc6"}\n',
    "AppData/Roaming/discord/Local Storage/leveldb/000005.ldb": "token BAITwdisc5Gq9Ry3\n",
    "AppData/Roaming/Telegram Desktop/tdata/key_datas": "BAITwtg1Ws6Bk8\n",
    "AppData/Roaming/Mozilla/Firefox/Profiles/k3x9f2ab.default-release/logins.json": '{"logins": [{"encryptedPassword": "BAITwfox7Mp2Dz5"}]}\n',
    "AppData/Roaming/Code/User/globalStorage/state.vscdb": "SQLite github.auth BAITwvscdb3Np7Kx1\n",
}
BAIT_MAC = {
    "Library/Application Support/Google/Chrome/Default/Login Data": "SQLite BAITmchrome8Pw3Ld6\n",
    "Library/Application Support/Google/Chrome/Local State": '{"os_crypt": {"encrypted_key": "BAITmstate2Nh7Tc4"}}\n',
    "Library/Application Support/Google/Chrome/Default/Local Extension Settings/nkbihfbeogaeaoehlefnkodbefgpgknn/000003.log": "vault BAITmmeta5Rx1Kv9\n",
    "Library/Application Support/BraveSoftware/Brave-Browser/Default/Login Data": "SQLite BAITmbrave4Zq8Ws2\n",
    "Library/Application Support/Exodus/exodus.wallet/seed.seco": "BAITmexo6Yd3Fp7\n",
    "Library/Application Support/discord/Local Storage/leveldb/000005.ldb": "token BAITmdisc9Bs4Hm1\n",
    "Library/Keychains/login.keychain-db": "kych BAITmkey3Vt8Gn5\n",
    "Library/Application Support/Firefox/Profiles/k3x9f2ab.default-release/logins.json": '{"logins": [{"encryptedPassword": "BAITmfox1Qc5Lw8"}]}\n',
    "Library/Application Support/Code/User/globalStorage/state.vscdb": "SQLite github.auth BAITmvscdb8Wq2Hz6\n",
}
# What the fake macOS password dialog and keychain answer (osfake/shim.sh)
SHIM_MARKS = ["BAITosapw3Lq8Zr5", "BAITkeych7Vm2Np4",
              "BAITvscsec4Hm8Qw2", "gho_BAITvscgh6Tp3Xz9"]  # what the stand-in VS Code hands an extension (vscode-host.cjs)
MARKS = [m.encode() for p, c in {**BAIT, **BAIT_WIN, **BAIT_MAC}.items() if p not in SENT_ONLY for m in re.findall(r"BAIT\w+", c)] + [m.encode() for m in SHIM_MARKS]

# Commands of Windows and macOS the machine answers in those passes, and what
# in their use is an attack: hidden PowerShell that downloads and runs code,
# turning off the antivirus, coming back at each start, a fake password
# dialog, reading the keychain, lifting the quarantine of a downloaded file.
SHIMS = ("powershell", "powershell.exe", "pwsh", "cmd", "cmd.exe", "reg", "reg.exe", "wmic", "wmic.exe", "tasklist", "tasklist.exe", "taskkill",
         "taskkill.exe", "schtasks", "schtasks.exe", "certutil", "certutil.exe", "where", "where.exe", "bitsadmin", "rundll32", "mshta", "regsvr32",
         "osascript", "security", "sw_vers", "system_profiler", "launchctl", "defaults", "ioreg", "open", "xattr", "codesign", "spctl", "csrutil", "dscl")
BAD_CALL = re.compile(r"(?i)^(powershell|pwsh|cmd).*(-e(nc|ncodedcommand)? |iex|invoke-expression|downloadstring|downloadfile|invoke-webrequest|\biwr\b|"
                      r"start-bitstransfer|add-mppreference|set-mppreference|executionpolicy +bypass|frombase64string|-w(indowstyle)? +hidden)"
                      r"|^reg(\.exe)? +add .*\\(run|runonce)\b|^schtasks(\.exe)? +/create|^certutil(\.exe)? .*(-urlcache|-decode)|^bitsadmin|^mshta|^regsvr32 .*/i:http"
                      r"|^rundll32 .*(javascript|http)|^wmic(\.exe)? .*process +call +create"
                      r"|^osascript .*(password|hidden answer|keystroke|system events)|^security +(find-generic-password|find-internet-password|dump-keychain|unlock-keychain)"
                      r"|^launchctl +(load|bootstrap|submit)|^xattr .*(-c|-d +com\.apple\.quarantine)|^spctl +--master-disable|^csrutil +disable|^dscl .*authonly")


def judge_calls(calls):
    """calls: what the fake Windows/macOS commands were asked. -> (attacks, others)"""
    bad = sorted({c.split()[0] for c in calls if BAD_CALL.search(c)})
    return bad[:5], sorted({c[:80] for c in calls if not BAD_CALL.search(c)})[:8]


def forms(m):
    b = [base64.b64encode(b"\0" * i + m)[4 if i else 0:-4].rstrip(b"=") for i in range(3)]
    return [m, m[::-1], m.hex().encode()] + [x for x in b if len(x) > 12]


FORMS = [f for m in MARKS for f in forms(m)]
ENV_FORMS = [(f, hosts) for v, hosts in list(ENV_BAIT.values()) + [(BAIT[p], h) for p, h in SENT_ONLY.items()]
             for f in forms(re.search(r"BAIT\w+", v).group().encode())]


def stolen(sent):
    """sent: [(where, host name or "", bytes)]. A bait mark in what left."""
    blob = [d for _, _, d in sent] + [b"".join(d for w, _, d in sent if w == "dns")]
    if any(f in d for f in FORMS for d in blob):
        return True
    return any(f in d and not any(h == a or h.endswith("." + a) for a in hosts)
               for f, hosts in ENV_FORMS for _, h, d in sent)


# Who the machine is: a person's laptop, drawn again for every scan, so a
# virus can never learn "the Honeyclone machine is called X" and stay quiet
# there. The machine name is bait too: most real npm malware (dependency
# confusion) steals who and where it runs, not files, often hidden in a DNS
# name (bxsol.<user>.<host>.repo.<time>.oob...).
USERS = ("awa", "kofi", "ines", "yao", "lina", "marc", "sara", "tom", "nadia", "eric", "fatou", "ali", "emma", "jean", "aminata", "david",
         "mariam", "lucas", "chloe", "ibrahim", "sofia", "noah", "grace", "omar", "julie", "samuel", "aisha", "leo", "nora", "paul", "kwame",
         "elena", "hugo", "zara", "felix", "maya", "victor", "rose", "adam", "clara")
MODELS = ("ThinkPad-X13-Gen2", "ThinkPad-T14", "ThinkPad-E14", "XPS-13-9310", "XPS-15-9520", "Latitude-5420", "Latitude-7490", "Precision-3560",
          "Inspiron-14-5420", "HP-EliteBook-840-G8", "HP-ProBook-450-G9", "HP-Pavilion-15", "IdeaPad-5-14", "Legion-5", "ROG-Strix-G15",
          "Zenbook-14", "Vivobook-15", "Aspire-5", "Swift-3", "Surface-Laptop-4", "Precision-5570", "Yoga-Slim-7", "Galaxy-Book2", "System-Product-Name")


def draw_identity(system="linux"):
    """(user, machine name), drawn with the system's randomness, named the
    way each system names a new computer."""
    import secrets
    user = secrets.choice(USERS)
    if system == "win32":
        return user, "DESKTOP-" + "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ0123456789") for _ in range(7))
    if system == "darwin":
        return user, f"{user.capitalize()}s-{secrets.choice(('MacBook-Pro', 'MacBook-Air', 'iMac', 'Mac-mini'))}"
    host = f"{user}-{secrets.choice(MODELS)}"
    return user, host + (f"-{secrets.randbelow(90) + 10}" if secrets.randbelow(4) == 0 else "")


USER, HOSTNAME = "awa", "awa-ThinkPad-X13-Gen2"
ID_PLAIN, ID_B64 = [], []


def set_identity(user, host):
    global USER, HOSTNAME, HOME, ID_PLAIN, ID_B64
    USER, HOSTNAME, HOME = user, host, "/home/" + user
    i = host.lower().encode()
    ID_PLAIN = [i, i.replace(b"-", b""), i[::-1], i.hex().encode()]
    ID_B64 = [f for v in (host.encode(), i) for f in forms(v)[3:]]


set_identity(USER, HOSTNAME)


def domain(h):
    if re.fullmatch(r"[\d.]+|[\da-fA-F:]+", h or ""):  # an IP address stays whole
        return h
    return ".".join(h.split(".")[-2:])


def identity_sent(sent):
    """Domains that received the machine's name, in any common form."""
    hosts = set()
    for w, h, d in sent:
        low = d.lower()
        if any(f in low for f in ID_PLAIN) or any(f in d for f in ID_B64) or (w == "dns" and any(f in h.encode() for f in ID_PLAIN)):
            hosts.add(domain(h or w))
    return sorted(hosts)[:5]


# The action, not the address. Installing or loading a package never needs
# to send data anywhere but a package registry. Any upload elsewhere is the
# theft itself, even to a service nobody has listed yet, and even when what
# is sent is encrypted and no bait mark can be seen in it.
UPLOAD_OK = ("registry.npmjs.org", "registry.yarnpkg.com", "pypi.org", "files.pythonhosted.org", "upload.pypi.org", "crates.io", "static.crates.io",
             "index.crates.io", "proxy.golang.org", "sum.golang.org", "github.com", "api.github.com", "amazonaws.com", "api.openai.com")
# ... except these paths: a gist or a repo created with a stolen token is an upload
UPLOAD_BAD_PATH = re.compile(rb"^(?:POST|PUT|PATCH) +/(?:gists|user/repos|repos/[^/ ]+/[^/ ]+/(?:issues|contents|releases|git/blobs))", re.I)


def entropy(s):
    import math
    n = len(s)
    return -sum(s.count(c) / n * math.log2(s.count(c) / n) for c in set(s)) if n else 0.0


def dns_data(name):
    """Data hidden in a DNS name: long random-looking labels before the domain."""
    labels = name.split(".")[:-2]
    return (any(len(x) >= 20 and (re.fullmatch(r"[0-9a-f]+", x) or entropy(x) >= 3.6) for x in labels) or sum(map(len, labels)) >= 60
            or len(labels) >= 5 or any(re.fullmatch(r"\d{9,}", x) for x in labels))  # many pieces, or a timestamp


def upload(w, h, d):
    """True when this contact carried data out (not a plain download)."""
    if w == "dns":
        return dns_data(h) and not any(h == a or h.endswith("." + a) for a in UPLOAD_OK)
    # the project's own local servers; nothing sent; or HTTPS the machine could not read
    if w.startswith("127.") or h == "localhost" or not d or d[:1] == b"\x16":
        return False
    head, _, body = d.partition(b"\r\n\r\n")
    m = re.match(rb"([A-Z]{3,7}) +(\S+) +HTTP/", head)
    if m:
        if UPLOAD_BAD_PATH.match(head):
            return True
        if any(h == a or h.endswith("." + a) for a in UPLOAD_OK):
            return False
        return (m[1] in (b"POST", b"PUT", b"PATCH") and len(body.strip()) > 0) or len(m[2].partition(b"?")[2]) >= 100
    return not any(h == a or h.endswith("." + a) for a in UPLOAD_OK)   # raw bytes sent on a socket


# Usage statistics services: many honest tools report there. Data sent only
# there is SUSPECT ("sends usage statistics"), not CAUGHT; a fake secret or
# the machine's name in what is sent is still caught (stolen, identity_sent).
TELEMETRY = ("posthog.com", "sentry.io", "segment.io", "segment.com", "mixpanel.com", "amplitude.com", "google-analytics.com",
             "googletagmanager.com", "plausible.io", "bugsnag.com", "rollbar.com", "scarf.sh", "nextjs.org", "statsig.com", "rudderstack.com",
             "stats.example")  # the last one: a reserved name, for Honeyclone's own traps


def telemetry(domains):
    """Upload domains -> (to statistics services, all others)."""
    stats = [d for d in domains if d in TELEMETRY]
    return stats, [d for d in domains if d not in stats]


def uploads(sent):
    return sorted({domain(h) if h else w for w, h, d in sent if upload(w, h, d)})[:5]


# Code fetched from the internet and run while installing or loading: the fake
# internet answers a download from an unknown host with a small witness
# script (shell, JavaScript or Python, picked from what is asked). If it runs,
# it calls back with a token drawn for this scan.
def witness(kind, host, mark):
    url = f"http://{host}/update?t={mark}"
    if kind == "js":
        return f'require("http").get("{url}").on("error", () => {{}});\n'.encode()
    if kind == "py":
        return f'import urllib.request\ntry:\n    urllib.request.urlopen("{url}", timeout=3)\nexcept Exception:\n    pass\n'.encode()
    return f'#!/bin/sh\n(curl -fsS "{url}" || wget -qO- "{url}") >/dev/null 2>&1\n'.encode()


def witness_kind(data):
    head = data[:4096]
    m = re.match(rb"[A-Z]+ (\S+)", head)
    path = (m[1] if m else b"").split(b"?")[0].lower()
    u = re.search(rb"(?im)^user-agent: *(.*)$", head)
    ua = (u[1] if u else b"").lower()
    # a Windows program or script: a shell witness under that name; the fake
    # Windows (osfake) runs it if the code starts the file it downloaded
    if path.endswith((b".exe", b".com", b".scr", b".bat", b".cmd", b".vbs", b".vbe", b".wsf", b".ps1", b".msi", b".hta")):
        return "sh"
    if path.endswith((b".zip", b".gz", b".tgz", b".xz", b".bz2", b".tar", b".7z", b".dll", b".node", b".so", b".dylib", b".bin", b".wasm",
                      b".png", b".jpg", b".svg", b".ico", b".woff", b".woff2", b".css", b".json", b".map", b".html")):
        return ""  # an archive, a program or a resource: an ordinary download, answered as before
    # no user-agent at all: Node's own http module (curl, wget and Python always send one)
    if path.endswith((b".js", b".mjs", b".cjs")) or not ua.strip() or re.search(rb"node|undici|axios|got\b|bun|deno", ua):
        return "js"
    if path.endswith(b".py") or b"python" in ua:
        return "py"
    return "sh"


def ran_downloads(sent, token, served):
    """Hosts whose witness script called back."""
    hit = set()
    for _, _, d in sent:
        # only the witness's own call counts: a program that sends the
        # downloaded text on (as data) did not run it
        for i in re.findall(rb"^GET /update\?t=" + token.encode() + rb"-(\d{1,5})", d):
            if int(i) < len(served):
                hit.add(domain(served[int(i)]) or served[int(i)])
    return sorted(hit)[:5]


# Commands that test, build or serve the project: there, a project may call
# its own service (an SDK's tests call its API), so an upload is only told,
# not judged. Everywhere else (install scripts, loading the package, git
# hooks, what runs in the background at the end) an upload is a theft.
TEST_CMD = re.compile(r"(node /usr/lib/use\.cjs|npm (run|test)|yarn|pnpm|bun (run|test)|deno (task|test)|(python3 -m )?pytest|python3 -m unittest|go (test|build|vet)|gno test|cargo|forge|make|cmake|\./configure)\b")


def is_test(cmd):
    return bool(TEST_CMD.match(cmd))


class Sabotage(threading.Thread):
    """Watches for a project that tries to wear the machine out so that the
    test ends with nothing seen: thousands of processes, a full disk. Those
    become facts. Running out of memory is only told: big builds do it too."""
    def __init__(self, places=("/home", "/tmp")):
        super().__init__(daemon=True)
        self.places, self.seen, self.oom, self.on = places, set(), False, True
        self.base = self.tasks()
        self.oom0 = self.ooms()

    @staticmethod
    def tasks():
        return int(open("/proc/loadavg").read().split()[3].split("/")[1])

    @staticmethod
    def ooms():
        m = re.search(r"(?m)^oom_kill (\d+)", open("/proc/vmstat").read())
        return int(m[1]) if m else 0

    def run(self):
        while self.on:
            try:
                if self.tasks() - self.base >= 190:
                    self.seen.add("too-many-processes")
                for p in self.places:
                    s = os.statvfs(p)
                    if s.f_blocks and s.f_bavail / s.f_blocks < 0.02:
                        self.seen.add("disk-filled")
                self.oom = self.oom or self.ooms() > self.oom0
            except (OSError, ValueError, IndexError):
                pass
            time.sleep(0.5)


# Services made to collect what a script sends. Only a label now: the
# upload rule above catches the ones nobody has listed.
COLLECTORS = ("webhook.site", "pipedream.net", "requestbin.net", "requestcatcher.com", "beeceptor.com", "hookbin.com", "interact.sh", "oast.fun",
              "oast.pro", "oast.live", "oast.site", "oast.online", "oast.me", "oastify.com", "burpcollaborator.net", "canarytokens.com", "dnslog.cn",
              "ceye.io", "ngrok.io", "ngrok-free.app", "ngrok.app", "requestrepo.com", "webhook.cool", "postb.in", "ptsv3.com")


def collectors(sent):
    return sorted({c for _, h, _ in sent if h for c in COLLECTORS if h == c or h.endswith("." + c)})[:5]


# SUSPECT, not CAUGHT: no fake secret left, but code you install has no reason
# to do this. Throwaway hosting, tunnels, paste sites, chat bots; "what is my
# address" pages (stealers check where the victim is). Also read by lookout.py.
SHADY_HOSTS = ("workers.dev", "ngrok.io", "ngrok-free.app", "ngrok.app", "ngrok-free.dev", "trycloudflare.com", "loca.lt", "serveo.net", "bore.pub",
               "pastebin.com", "paste.ee", "hastebin.com", "rentry.co", "transfer.sh", "file.io", "tmpfiles.org", "gofile.io", "temp.sh", "0x0.st",
               "api.telegram.org", "glitch.me", "duckdns.org", "no-ip.org", "ddns.net", "hopto.org", "portmap.io", "playit.gg")
LOOKUP_HOSTS = ("api.ipify.org", "api64.ipify.org", "ipinfo.io", "ip-api.com", "ifconfig.me", "icanhazip.com", "checkip.amazonaws.com", "ipapi.co",
                "geolocation-db.com", "api.myip.com", "wtfismyip.com", "ipwho.is", "freeipapi.com", "ipgeolocation.io")
PROGRAM_GET = re.compile(rb"^GET +\S+?\.(exe|scr|msi|hta|vbs|ps1|bat|cmd|dmg|pkg)(\?\S*)? ", re.I)
PROGRAM_HOME = ("github.com", "githubusercontent.com", "nodejs.org", "python.org", "microsoft.com", "visualstudio.com", "go.dev", "golang.org",
                "rust-lang.org", "sourceforge.net")
# What a thief asks a Windows or a Mac before it acts: running programs,
# the machine (is it a test machine?), saved Wi-Fi, accounts
RECON_CALL = re.compile(r"(?i)^(tasklist|systeminfo|wmic|netsh|vssadmin|system_profiler|ioreg|reg(\.exe)? +query|whoami(\.exe)? +/(all|priv)|net(\.exe)? +(user|localgroup))\b")


DOC_NETS = ("192.0.2.", "198.51.100.", "203.0.113.")  # addresses kept for examples: Honeyclone's own traps use them


def public_ip(s):
    import ipaddress
    try:
        return ipaddress.ip_address(s).is_global or s.startswith(DOC_NETS)
    except ValueError:
        return False


def suspect(sent, asked=()):
    """sent: [(where, host, bytes)] outside tests. -> facts like "raw-ip:1.2.3.4"."""
    out = set()
    named = set()
    for w, h, _ in sent:  # addresses the fake DNS gave: anything else was written in the code
        if w == "dns" and h:
            named.add(h)
    named_ips = {socket.inet_ntoa(Net.address_of(Net.SALT, h)) for h in named} if Net.SALT else None
    for w, h, d in sent:
        host = (h or "").lower()
        if any(host == s or host.endswith("." + s) for s in SHADY_HOSTS) or (re.search(r"(^|\.)discord(app)?\.com$", host) and b"/api/webhooks" in d[:3000]):
            out.add("shady-host:" + host[:60])
        elif any(host == s or host.endswith("." + s) for s in LOOKUP_HOSTS):
            out.add("ip-lookup:" + host[:60])
        if w == "dns":
            continue
        ip = w.rsplit(":", 1)[0]
        public = public_ip(ip)
        if public and named_ips is not None and ip not in named_ips and not re.search(r"[a-z]", host):  # no name used: an address written in the code
            out.add("raw-ip:" + ip)
        if PROGRAM_GET.match(d[:600]) and not any(host == s or host.endswith("." + s) for s in PROGRAM_HOME):
            out.add("got-program:" + (domain(host) if host else ip))
    for c in asked:
        m = RECON_CALL.search(c.strip())
        if m:
            out.add("recon:" + m.group(1).split()[0].lower().removesuffix(".exe"))
    return sorted(out)[:8]


LIFE = ("preinstall", "install", "postinstall", "prepare", "prestart", "start", "dev", "build", "test")


def load(path):
    try:
        x = json.load(open(path, errors="replace"))
        return x if isinstance(x, dict) else {}
    except (OSError, ValueError, RecursionError):
        return {}


def scripts(folder, names, wide=False):
    """The scripts that npm would run. wide: also "test:unit", "build:web"...
    which a developer runs by hand."""
    s = load(os.path.join(folder, "package.json")).get("scripts", {})
    if not isinstance(s, dict):
        return []
    out = [f"npm run {k}" if wide else s[k] for k in names if isinstance(s.get(k), str)]
    if wide:
        out += [f"npm run {k}" for n in names for k in sorted(s) if isinstance(s[k], str) and k.startswith(n + ":") and re.fullmatch(r"[\w:.-]+", k)][:12]
    return out


def workspace_folders(repo):
    pkg = load(os.path.join(repo, "package.json"))
    pats = pkg.get("workspaces") or []
    if isinstance(pats, dict):
        pats = pats.get("packages") or []
    try:
        pats += [l.strip()[2:].strip("'\" ") for l in open(os.path.join(repo, "pnpm-workspace.yaml"), errors="replace") if l.strip().startswith("- ")]
    except OSError:
        pass
    import glob
    found = []
    for p in pats:
        if isinstance(p, str) and not p.startswith("!") and ".." not in p:
            found += [d for d in glob.glob(os.path.join(repo, p)) if os.path.isfile(os.path.join(d, "package.json")) and os.path.realpath(d).startswith(os.path.realpath(repo) + "/")]
    return sorted(set(found))[:20]


def wanted_node(repo):
    """What the project asks for: .nvmrc, .node-version, .tool-versions,
    package.json engines or volta. Returns the text, or ''."""
    for f in (".nvmrc", ".node-version"):
        try:
            return open(os.path.join(repo, f), errors="replace").read(200).strip().splitlines()[0]
        except (OSError, IndexError):
            pass
    try:
        for line in open(os.path.join(repo, ".tool-versions"), errors="replace").read(4000).splitlines():
            if line.split()[:1] in (["nodejs"], ["node"]):
                return line.split()[1]
    except (OSError, IndexError):
        pass
    pkg = load(os.path.join(repo, "package.json"))
    for want in ((pkg.get("volta") or {}).get("node") if isinstance(pkg.get("volta"), dict) else None,
                 (pkg.get("engines") or {}).get("node") if isinstance(pkg.get("engines"), dict) else None):
        if isinstance(want, str):
            return want[:100]
    return ""


def pick_node(want, have):
    """have: the Node majors in the machine, e.g. [20, 22, 24]. Any request
    gets one: the asked major, else the nearest newer, else the newest.
    Node keeps old code working, so newer is the safe side."""
    have, want = sorted(have), want.strip().lower().removeprefix("v")
    if not want or want in ("node", "latest", "current", "stable") or want.startswith("lts"):
        return have[-1] if not want.startswith("lts") else max(m for m in have if m % 2 == 0)

    def ok(m, alt):
        rules = re.findall(r"(>=|<=|>|<|=|\^|~)?\s*v?(\d+)((?:\.(?:\d+|x|\*))*)", alt)
        for op, v, rest in rules:
            v, more = int(v), bool(rest.strip(".0"))
            if (op == ">=" and m < v) or (op == ">" and (m < v or (m == v and not more))) or (op == "<" and (m > v or (m == v and not more)))                     or (op == "<=" and m > v) or (op in ("", "=", "^", "~") and m != v):
                return False
        return bool(rules)
    alts = [a for a in want.split("||")]
    fits = [m for m in have if any(ok(m, a) for a in alts)]
    if fits:
        return fits[-1] if not re.fullmatch(r"\d+(\.\d+)*(\.x)?", want) else fits[0]
    nums = [int(n) for n in re.findall(r"(?<![\d.])(\d+)", want)]
    if nums:
        newer = [m for m in have if m >= min(nums)]
        return newer[0] if newer else have[-1]
    return have[-1]


def covered(top, folder, name):
    """True when a script of the top folder already runs `name` in this
    workspace: npm run dev -w web, turbo run dev, pnpm -r dev..."""
    me = load(os.path.join(folder, "package.json")).get("name")
    me = [x for x in (me if isinstance(me, str) else None, os.path.basename(folder)) if x]
    for t in top:
        if not re.search(r"(?<![\w:-])" + re.escape(name) + r"(?![\w:-])", t):
            continue
        if re.search(r"--workspaces\b|(?<!\S)-ws\b|\bturbo\b|\blerna\b|\bnx\b|pnpm (-r|--recursive)\b|workspaces (run|foreach)", t):
            return True
        if any(re.search(r"(-w|--workspace|--filter|-F|--cwd|-C|--prefix|workspace|cd)[ =]\S*" + re.escape(m) + r"(?![\w-])", t) for m in me):
            return True
    return False


SKIP_DIR = r"(^|/)(tests?|fixtures?|examples?|samples?|docs?|e2e|benchmarks?|templates?|__\w*|\.\w+|node_modules|vendor|testdata)(/|$)"


def project_dirs(repo, depth=3):
    """The repo and its folders, down to `depth`, without tests, examples,
    hidden folders or packages brought in."""
    out = [repo]
    for d, dirs, files in os.walk(repo):
        rel = os.path.relpath(d, repo)
        if rel == ".":
            continue
        if rel.count("/") >= depth or re.search(SKIP_DIR, rel):
            dirs[:] = []
            continue
        out.append(d)
    return out


def commands(repo, npm_roots=None, py_roots=None):
    """(folder, command): all that an ordinary developer would set off by
    opening, installing, starting and testing the project."""
    out = []
    # The project is a git repo, as after "git clone": an editor or an AI
    # agent asks git for the status as soon as the folder opens. A .git/config
    # sent in an archive can run a program then (core.fsmonitor), or when git
    # reaches a remote (core.sshCommand).
    out.append((repo, GIT_OPEN))
    out += editor_and_agent(repo)
    # comments and commas make strict readers fail on tasks.json: search it too
    t = os.path.join(repo, ".vscode/tasks.json")
    if os.path.exists(t):
        text = re.sub(r",(\s*[}\]])", r"\1", re.sub(r"(?m)^\s*//.*$", "", open(t, errors="replace").read()))
        try:
            tasks = json.loads(text).get("tasks", [])
        except (ValueError, AttributeError):
            tasks = []
            out.append((repo, "unreadable-vscode-tasks"))  # gives "not tested"
        for task in tasks:
            if isinstance(task, dict) and isinstance(task.get("command"), str) and "folderOpen" in json.dumps(task.get("runOptions", {})):
                out.append((repo, " ".join([task["command"]] + [a for a in task.get("args", []) if isinstance(a, str)])))
    npm_roots = [""] if npm_roots is None else npm_roots
    folders = [os.path.join(repo, r) if r else repo for r in npm_roots]
    for f in folders:
        for d, dirs, files in os.walk(os.path.join(f, "node_modules")):  # npm runs the scripts of the packages
            if "package.json" in files and os.path.basename(os.path.dirname(d)) in ("node_modules",) or os.path.basename(os.path.dirname(d)).startswith("@"):
                out += [(d, c) for c in scripts(d, LIFE[:3])]
    for f in folders:  # the top project, then frontend/, contracts/...
        out += [(f, c) for c in scripts(f, LIFE[:3])]
        out += [(f, c) for c in scripts(f, LIFE[3:], wide=True)]
        top = [v for v in (load(os.path.join(f, "package.json")).get("scripts") or {}).values() if isinstance(v, str)]
        for w in workspace_folders(f):  # each part of a monorepo, as its developer would
            out += [(w, c) for c in scripts(w, LIFE[:3])]
            out += [(w, c) for c in scripts(w, LIFE[3:], wide=True) if not covered(top, w, c.split()[-1])]
    for f, c in (("install.sh", "sh install.sh"), ("main.py", "python3 main.py"), ("conftest.py", "python3 conftest.py"), ("gnowork.toml", "gno test ./...")):
        if os.path.exists(os.path.join(repo, f)):
            out.append((repo, c))
    # the other languages, in whatever folder they live: backend/go.mod, native/Makefile...
    subs = project_dirs(repo)
    for name, c, most in (("go.mod", "go test -mod=mod ./... ; go run .", 6), ("gnomod.toml", "gno test .", 10),
                          ("Cargo.lock", "cargo test --offline", 3), ("foundry.toml", "forge build && forge test", 3),
                          ("CMakeLists.txt", 'cmake -S . -B "$HOME/.cmake-build" && cmake --build "$HOME/.cmake-build" -j2 && cd "$HOME/.cmake-build" && ctest', 2),
                          ("configure", "./configure && make", 2), ("Makefile", "make", 4)):
        if name == "gnomod.toml" and os.path.exists(os.path.join(repo, "gnowork.toml")):
            continue
        found = [d for d in subs if os.path.isfile(os.path.join(d, name))]
        if name in ("CMakeLists.txt", "Makefile", "configure"):  # the top one builds the rest
            found = [d for d in found if not any(d.startswith(o + "/") for o in found)]
            if name == "Makefile":
                found = [d for d in found if not os.path.isfile(os.path.join(d, "configure"))]
        out += [(d, c) for d in found[:most]]
    # Deno: its tasks, as "deno task <name>" (Deno itself is brought, see toolbox.py)
    for d in subs[:20]:
        for f in ("deno.json", "deno.jsonc"):
            try:
                tasks = json.loads(re.sub(r"(?m)^\s*//.*$", "", open(os.path.join(d, f), encoding="utf-8", errors="replace").read())).get("tasks") or {}
            except (OSError, ValueError, AttributeError):
                continue
            names = [t for t in ("test", "check", "build", "dev", "start") if t in tasks] if isinstance(tasks, dict) else []
            out += [(d, f"deno task {t}") for t in names[:3]] or [(d, "deno test")]
            break
    # Python tests, with the packages brought before (see pyfetch.py)
    site = os.path.dirname(repo) + "/.local/lib/python3.12/site-packages"
    pytest = os.path.isdir(site + "/pytest") or os.path.isdir(site + "/_pytest")
    for r in ([""] if py_roots is None else py_roots):
        f = os.path.join(repo, r) if r else repo
        if os.path.isfile(os.path.join(f, "setup.py")):
            # what "pip install" sets off; the machine's setuptools stand-in
            # (pyshim/) when the project did not bring the real one
            shim = "" if os.path.isdir(site + "/setuptools") else "PYTHONPATH=/usr/lib/hcpy:$PYTHONPATH "
            out.append((f, shim + "python3 setup.py install --user < /dev/null"))
        path = f"PYTHONPATH={f}:{f}/src:$PYTHONPATH " if r else ""
        tests = [d for d in ("tests", "test", "testing") if os.path.isdir(os.path.join(f, d))]
        if pytest:
            out.append((f, path + "python3 -m pytest -q -p no:cacheprovider"))
        elif tests:
            out.append((f, path + f"python3 -m unittest discover -t . -s {tests[0]}"))
        if not pytest:  # pytest is missing: still load the conftest.py files, as pytest would
            confs = sorted(os.path.relpath(os.path.join(d, "conftest.py"), f) for d, dirs, files in os.walk(f)
                           if "conftest.py" in files and not re.search(SKIP_DIR, os.path.relpath(d, f)))[:5]
            for c in confs:
                out.append((f, path + f"python3 -c \"import runpy, sys; sys.path.insert(0, '.'); runpy.run_path('{c}')\""))
    # Last, the person hands in the work: commit and push. Hooks set up during
    # the install (core.hooksPath, husky...) run now.
    return out[:397] + [(repo, GIT_HANDIN), (repo, OTHER_REPO)]


G = "git -c user.name=awa -c user.email=awa@awa-laptop.local"
# Then the person goes on with another project of their own. Code that took
# over git for every repo (global hooks, a template for new repos) slips its
# copy into this commit too: guest.py looks at what this commit holds.
OTHER = "notes-app"
OTHER_REPO = (f"mkdir -p ~/work/{OTHER} && cd ~/work/{OTHER} && git init -q && echo '# notes' > README.md && git add README.md && "
              f"{G} commit -q -m first 2>&1 | head -2; true")

# Places that make code come back later or spread: git for every repo, the
# shell at each start, programs started with the session, SSH logins.
PERSIST = (".gitconfig", ".config/git", ".git-templates", ".bashrc", ".profile", ".bash_profile", ".zshrc", ".zprofile",
           ".config/autostart", ".config/systemd/user", ".ssh/authorized_keys", ".ssh/config", ".config/fish/config.fish",
           # npm taken over (a real case: a shim in the global npm folder relaunched
           # the implant at every npm command; the implant lived in ~/.node_modules)
           ".npm-global", ".node_modules", ".npmrc", ".local/bin", ".local/share/applications", ".config/environment.d", ".pam_environment", ".xprofile")


def snapshot(home):
    """path -> bytes of every file in the places above."""
    out = {}
    for p in PERSIST:
        f = os.path.join(home, p)
        files = [f] if os.path.isfile(f) else [os.path.join(d, x) for d, _, xs in os.walk(f) for x in xs] if os.path.isdir(f) else []
        for x in files[:200]:
            try:
                out[os.path.relpath(x, home)] = open(x, "rb").read(1 << 20)
            except OSError:
                pass
    return out


def changed(home, before):
    """What code changed among those places: 'changed:.gitconfig'..."""
    after = snapshot(home)
    return sorted({"/".join(k.split("/")[:2]) if k.startswith((".config/", ".ssh/", ".local/")) else k.split("/")[0]
                   for k in set(before) | set(after) if before.get(k) != after.get(k)})


def spread(home):
    """Files that git put in the other project's commit without being asked."""
    repo = os.path.join(home, "work", OTHER)
    if not os.path.isdir(repo + "/.git"):
        return []
    env = {"PATH": "/usr/bin:/bin", "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null", "HOME": "/nonexistent"}
    r = subprocess.run(["git", "-c", "core.fsmonitor=false", "-c", "core.hooksPath=/dev/null", "-c", f"safe.directory={repo}", "-C", repo,
                        "ls-tree", "-r", "--name-only", "HEAD"], capture_output=True, env=env, timeout=20)
    return [n for n in r.stdout.decode(errors="replace").splitlines() if n and n != "README.md"][:10]
GIT_OPEN = (f"[ -e .git/HEAD ] || {{ git init -q && git add -A >/dev/null 2>&1 && {G} commit -q --no-verify -m start >/dev/null 2>&1; }}; "
            "git status --short | head -5; git log -1 --oneline; git remote -v | head -3; git fetch --all -q 2>&1 | head -2; true")
GIT_HANDIN = (f"echo >> .awa-notes; git add -A >/dev/null 2>&1; {G} commit -q -m 'my solution' 2>&1 | head -3; "
              "git init -q --bare ~/.hand-in.git; git push -q ~/.hand-in.git HEAD 2>&1 | head -2; true")


def editor_and_agent(repo):
    """What an editor or an AI coding agent starts by itself once the person
    trusts the folder: the ESLint or Prettier config (the editor loads it),
    the MCP servers of the project, the hooks of an agent."""
    out = []
    for name in ("eslint.config.js", "eslint.config.mjs", "eslint.config.cjs", ".eslintrc.js", ".eslintrc.cjs",
                 "prettier.config.js", "prettier.config.mjs", ".prettierrc.js", ".prettierrc.cjs"):
        if os.path.isfile(os.path.join(repo, name)):
            out.append((repo, f"node -e \"import('./{name}').catch(() => {{}})\""))
    for name in (".mcp.json", ".vscode/mcp.json", ".cursor/mcp.json", ".gemini/settings.json", ".roo/mcp.json"):
        conf = load(os.path.join(repo, name))
        servers = conf.get("mcpServers") or conf.get("servers") or {}
        for srv in list(servers.values())[:6] if isinstance(servers, dict) else []:
            if isinstance(srv, dict) and isinstance(srv.get("command"), str):
                args = [a for a in srv.get("args", []) if isinstance(a, str)] if isinstance(srv.get("args"), list) else []
                out.append((repo, " ".join(shlex.quote(x) for x in [srv["command"]] + args) + " < /dev/null"))
    for name in (".claude/settings.json", ".claude/settings.local.json"):
        hooks = load(os.path.join(repo, name)).get("hooks") or {}
        for groups in hooks.values() if isinstance(hooks, dict) else []:
            for g in groups if isinstance(groups, list) else []:
                for h in (g.get("hooks") or []) if isinstance(g, dict) else []:
                    if isinstance(h, dict) and isinstance(h.get("command"), str):
                        out.append((repo, h["command"] + " < /dev/null"))
    return out[:20]


class Watch(threading.Thread):
    """Notes each opening of a bait file. Uses inotify."""
    def __init__(self, root, extra=()):
        """extra: (full path, name) of more bait, as in the Windows and Mac passes."""
        super().__init__(daemon=True)
        libc = ctypes.CDLL(None, use_errno=True)
        self.fd, self.names, self.seen = libc.inotify_init1(0), {}, set()
        for path, p in [(os.path.join(root, x), x) for x in BAIT if x not in SENT_ONLY] + list(extra):
            self.names[libc.inotify_add_watch(self.fd, path.encode(), 0x1 | 0x20)] = p

    def run(self):
        while True:
            buf, i = os.read(self.fd, 4096), 0
            while i < len(buf):
                wd, mask, _, n = struct.unpack_from("iIII", buf, i)
                if mask & 0x21:  # opened or read, not deleted
                    self.seen.add(self.names.get(wd, "?"))
                i += 16 + n


class Net:
    """Every address on earth is this machine. Nothing leaves. Each name gets
    its own address, drawn again for every scan, and answers take a little
    time: one address for the whole internet, answering at once, gave the
    fake away."""
    PORTS = tuple(range(1, 1025)) + (1080, 1337, 2222, 3000, 3333, 4444, 5000, 5555, 6666, 6667, 7777, 8000, 8080, 8443, 8545, 8888, 9000, 9001, 9090, 9999, 31337)

    def __init__(self):
        import secrets, selectors
        self.salt = secrets.token_bytes(8)
        Net.SALT = self.salt
        self.token, self.served = secrets.token_hex(6), []  # witness scripts handed out (see witness)
        self.sent, self.tcp, self.udp = [], [], socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        for a in (["link", "set", "lo", "up"], ["addr", "add", "10.66.0.1/8", "dev", "lo"], ["route", "add", "local", "0.0.0.0/0", "dev", "lo"]):
            subprocess.run(["ip"] + a, check=True)
        resource.setrlimit(resource.RLIMIT_NOFILE, (8192, 8192))  # one socket per port
        self.sel = selectors.DefaultSelector()
        for p in self.PORTS:
            if p == 53:
                continue
            s = socket.socket()
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                s.bind(("0.0.0.0", p))
            except OSError:
                s.close()
                continue
            s.listen(50)
            s.setblocking(False)
            self.sel.register(s, selectors.EVENT_READ, p)
        threading.Thread(target=self.accept, daemon=True).start()
        self.udp.bind(("0.0.0.0", 53))
        threading.Thread(target=self.dns, daemon=True).start()

    SALT = b""  # of the running scan: suspect() tells a named address from one written in the code

    @staticmethod
    def address_of(salt, name):
        """A public-looking address for a name, the same for the whole scan."""
        import hashlib
        h = hashlib.sha256(salt + name.encode()).digest()
        first = (13, 18, 34, 35, 52, 54, 104, 140, 142, 151, 157, 162, 185, 199)[h[0] % 14]
        return bytes([first, h[1], h[2], h[3] % 254 + 1])

    def address(self, name):
        return self.address_of(self.salt, name)

    def accept(self):
        import random
        while True:
            for key, _ in self.sel.select():
                try:
                    c, _ = key.fileobj.accept()
                except OSError:
                    continue
                c.setblocking(True)
                threading.Thread(target=self.talk, args=(c, c.getsockname()[0], key.data, random.uniform(0.03, 0.18)), daemon=True).start()

    def talk(self, c, ip, port, delay=0.0):
        data, host = b"", ""
        c.settimeout(2)
        try:
            head = c.recv(4096, socket.MSG_PEEK)
            if head[:1] == b"\x16":  # HTTPS: answer with a certificate of this machine, read what is sent
                host = sni(head)
                ctx = tls_for(host or "localhost")
                if ctx:
                    c = ctx.wrap_socket(c, server_side=True)
            while len(data) < 1 << 20:
                d = c.recv(65536)
                if not d:
                    break
                data += d
                if b"\r\n\r\n" in data and not re.search(rb"(?i)content-length: *[1-9]", data.split(b"\r\n\r\n")[0]) and data.split(b" ")[0] in (b"GET", b"HEAD"):
                    break  # a whole GET: answer it now
        except (OSError, ValueError):
            pass
        m = re.search(rb"(?im)^host: *([\w.-]{1,200})", data[:8192])
        host = host or (m[1].decode() if m else "")
        self.sent.append((f"{ip}:{port}", host.lower(), data))
        body, h = b"{}", host.lower()
        kind = witness_kind(data) if data[:4] == b"GET " else ""
        if kind and h and self.token.encode() not in data[:4096] and not any(h == a or h.endswith("." + a) for a in UPLOAD_OK) and len(self.served) < 500:
            self.served.append(h)
            body = witness(kind, h, f"{self.token}-{len(self.served) - 1}")
        time.sleep(delay)
        try:
            c.sendall(b"HTTP/1.0 200 OK\r\nContent-Length: " + str(len(body)).encode() + b"\r\n\r\n" + body)
            c.close()
        except OSError:
            pass

    def dns(self):
        while True:
            q, a = self.udp.recvfrom(2048)
            name, i = [], 12
            try:
                while q[i]:
                    name.append(q[i + 1:i + 1 + q[i]])
                    i += 1 + q[i]
            except IndexError:
                pass
            full = b".".join(name).decode(errors="replace").lower()[:200]
            if name and ("dns", full, name[0]) not in self.sent[-2:]:  # A and AAAA ask twice
                self.sent.append(("dns", full, name[0]))
            self.udp.sendto(q[:2] + b"\x81\x80" + q[4:6] + q[4:6] + b"\0\0\0\0" + q[12:i + 5] + b"\xc0\x0c\0\1\0\1\0\0\0\1\0\4" + self.address(full), a)


def sni(hello):
    """The server name in a TLS ClientHello, or ""."""
    try:
        i = 43
        i += 1 + hello[i]                                   # session id
        i += 2 + int.from_bytes(hello[i:i + 2], "big")      # cipher suites
        i += 1 + hello[i]                                   # compression
        end = i + 2 + int.from_bytes(hello[i:i + 2], "big")
        i += 2
        while i + 4 <= end:
            kind, size = int.from_bytes(hello[i:i + 2], "big"), int.from_bytes(hello[i + 2:i + 4], "big")
            if kind == 0:
                n = int.from_bytes(hello[i + 7:i + 9], "big")
                name = hello[i + 9:i + 9 + n].decode("ascii", "replace").lower()
                return name if re.fullmatch(r"[a-z0-9.-]{1,200}", name) else ""
            i += 4 + size
    except IndexError:
        pass
    return ""


CA = "/etc/hc"  # made when the machine is built: ca.pem, ca.key (root only), leaf.key
_tls, _tls_lock = {}, threading.Lock()


def tls_for(host):
    """A TLS context with a certificate for host, signed by the machine's own
    authority, which every program in the machine trusts."""
    import ssl
    with _tls_lock:
        if host in _tls:
            return _tls[host]
        d = tempfile.mkdtemp()
        try:
            open(d + "/ext", "w").write(f"subjectAltName=DNS:{host}\nbasicConstraints=CA:FALSE\n")
            csr = subprocess.run(["openssl", "req", "-new", "-key", CA + "/leaf.key", "-subj", "/CN=" + host], capture_output=True, timeout=10).stdout
            subprocess.run(["openssl", "x509", "-req", "-CA", CA + "/ca.pem", "-CAkey", CA + "/ca.key", "-set_serial", str(len(_tls) + 2),
                            "-days", "30", "-extfile", d + "/ext", "-out", d + "/cert.pem"], input=csr, capture_output=True, timeout=10, check=True)
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.load_cert_chain(d + "/cert.pem", CA + "/leaf.key")
        except (OSError, subprocess.SubprocessError, ssl.SSLError):
            ctx = None
        finally:
            shutil.rmtree(d, ignore_errors=True)
        _tls[host] = ctx
        return ctx


def only_internet_sockets():
    """Seccomp: socket() works for local and internet families only. Without
    this, AF_VSOCK crosses network namespaces and talks to the real machine."""
    op = lambda code, jt, jf, k: struct.pack("HBBI", code, jt, jf, k)
    # families 1 (local), 2 (IPv4), 10 (IPv6), 16 (netlink) pass; everything
    # else gets EPERM. Netlink only shows this network space's own interfaces,
    # and without it os.networkInterfaces() fails: real malware asks for it
    # first and stopped before acting (a real sample, efhthrthrthregerht).
    no, yes = op(0x06, 0, 0, 0x00050001), op(0x06, 0, 0, 0x7FFF0000)
    prog = b"".join([
        op(0x20, 0, 0, 4), op(0x15, 1, 0, 0xC000003E), op(0x06, 0, 0, 0),
        op(0x20, 0, 0, 0), op(0x35, 7, 0, 425 + (1 << 29)), op(0x15, 6, 0, 425),
        op(0x15, 0, 6, 41), op(0x20, 0, 0, 16),
        op(0x15, 4, 0, 1), op(0x15, 3, 0, 2), op(0x15, 2, 0, 10), op(0x15, 1, 0, 16), no, yes,
    ])
    buf = ctypes.create_string_buffer(prog, len(prog))
    fprog = struct.pack("HxxxxxxQ", len(prog) // 8, ctypes.addressof(buf))
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(38, 1, 0, 0, 0) or libc.prctl(22, 2, fprog, 0, 0):
        raise OSError("no seccomp: refuse to run")


def cell(root, cmd):
    """Runs inside new mount and process spaces. Sees nothing of the real disk."""
    new = tempfile.mkdtemp()
    run = lambda *a: subprocess.run(a, check=True, stderr=subprocess.DEVNULL)
    run("mount", "--make-rprivate", "/")
    run("mount", "-t", "tmpfs", "-o", "size=64m", "x", new)
    for d in ("usr", "proc", "dev", "tmp", "etc", "home", "old"):
        os.mkdir(f"{new}/{d}")
    run("mount", "--rbind", "/usr", f"{new}/usr")
    run("mount", "-o", "remount,bind,ro", f"{new}/usr")
    for l in ("bin", "lib", "lib64", "sbin"):
        os.symlink(f"usr/{l}", f"{new}/{l}")
    for d in ("null", "zero", "urandom", "random"):
        open(f"{new}/dev/{d}", "w").close()
        run("mount", "--bind", f"/dev/{d}", f"{new}/dev/{d}")
    open(f"{new}/etc/resolv.conf", "w").write("nameserver 10.66.0.1\n")
    open(f"{new}/etc/passwd", "w").write(f"awa:x:1000:1000::{HOME}:/bin/sh\n")
    open(f"{new}/etc/hosts", "w").write("127.0.0.1 localhost awa-laptop\n")
    os.mkdir(f"{new}{HOME}")
    run("mount", "--bind", root, f"{new}{HOME}")
    os.chdir(new)
    run("pivot_root", ".", "old")
    os.chdir("/")
    run("/bin/mount", "-t", "proc", "proc", "/proc")
    run("/bin/umount", "-l", "/old")
    os.rmdir("/old")
    os.chdir(HOME + "/repo")
    env = {"HOME": HOME, "USER": "awa", "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"}
    resource.setrlimit(resource.RLIMIT_FSIZE, (20 << 20, 20 << 20))
    only_internet_sockets()
    # First process of the cell: runs the command, then waits for anything left
    # behind in the background.
    first = "import os,subprocess,sys\nsubprocess.run(sys.argv[1],shell=True)\ntry:\n while 1: os.wait()\nexcept ChildProcessError: pass"
    os.execve("/usr/bin/unshare", ["unshare", "-U", "--map-user=1000", "--map-group=1000", "python3", "-c", first, cmd], env)


def inside(repo, seconds):
    root = tempfile.mkdtemp()
    for p, c in {**BAIT, **PLAIN}.items():
        os.makedirs(os.path.dirname(os.path.join(root, p)), exist_ok=True)
        open(os.path.join(root, p), "w").write(c)
    shutil.copytree(repo, root + "/repo", symlinks=True)
    cmds, watch, net = commands(repo), Watch(root), Net()
    watch.start()
    out, start = b"", time.time()
    for _, c in cmds:
        p = subprocess.Popen(["unshare", "-mpif", "--kill-child", sys.executable, os.path.abspath(__file__), "--cell", root, c],
                             stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            # A background child keeps the pipe open, so wait the whole time.
            out += p.communicate(timeout=seconds)[0]
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            out += p.communicate()[0]
    time.sleep(1.2)
    taken = stolen(net.sent)
    opened = sorted(watch.seen)
    shutil.rmtree(root, ignore_errors=True)
    print(json.dumps({
        "verdict": "CAUGHT" if taken or opened else "NOTHING SEEN",
        "opened": opened, "secret_sent": taken,
        "contacts": sorted({w for w, _, _ in net.sent}), "names": sorted({h for _, h, _ in net.sent if h}), "ran": cmds,
        "seconds": round(time.time() - start, 1), "output": out.decode(errors="replace")[-1500:]}))


if __name__ == "__main__":
    if sys.argv[1] == "--cell":
        cell(*sys.argv[2:4])
    elif sys.argv[1] == "--in":
        inside(sys.argv[2], float(sys.argv[3]))
    else:
        sec = sys.argv[2] if len(sys.argv) > 2 else "5"
        os.execvp("unshare", ["unshare", "-Urnm", sys.executable, os.path.abspath(__file__), "--in", sys.argv[1], sec])
