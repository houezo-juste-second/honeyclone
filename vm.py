"""Bait room in a throwaway virtual machine: no network card, no shared folder.
Usage: python3 vm.py build | python3 vm.py scan <folder or GitHub link> | python3 vm.py <repo> [now|jump|skip|YYYY-MM-DD]"""
import io, tarfile, json, os, re, shutil, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
import threading
import fetch, lookout

HERE = os.path.dirname(os.path.abspath(__file__))
# HC_IMAGE: a second image for trials while a long run uses the first
# HC_VM_DIR: where the machine lives (python3 honeyclone.py setup puts it there)
VM_DIR = os.environ.get("HC_VM_DIR") or os.path.expanduser("~/baitroom-vm")
DISK = os.environ.get("HC_IMAGE") or VM_DIR + "/root.sq"
KERNEL = VM_DIR + "/kernel"
# The kernel the machine boots: WSL's own on Windows; elsewhere (GitHub Actions)
# the same file, carried in tools/ci/kernel
WSL_KERNEL = os.environ.get("HC_KERNEL") or "/mnt/c/Program Files/WSL/tools/kernel"
MAX_REPORT = 1 << 20
NODES = {20: os.environ.get("HC_NODE20") or "~/.nvm/versions/node/v20.20.2/bin/node",
         22: os.environ.get("HC_NODE22") or "~/tools/node-v22.23.5-linux-x64/bin/node"}


def put(src, dst):
    """A text file into the machine, with Linux line endings whatever the
    checkout (Git for Windows may give CRLF: a script then cannot start)."""
    open(dst, "wb").write(open(src, "rb").read().replace(b"\r\n", b"\n"))
    shutil.copymode(src, dst)


def build():
    d = os.path.dirname(DISK)
    os.makedirs(d, exist_ok=True)
    os.makedirs(os.path.dirname(KERNEL), exist_ok=True)
    shutil.copy(WSL_KERNEL, KERNEL)
    os.chmod(KERNEL, 0o644)
    st = tempfile.mkdtemp()
    os.chmod(st, 0o755)  # it becomes the root folder of the machine
    for x in ("usr/bin", "usr/lib", "usr/lib64", "proc", "dev", "tmp", "run", "home", "etc", "sys"):
        os.makedirs(f"{st}/{x}")
    for l in ("bin", "lib", "lib64", "sbin"):
        os.symlink("usr/bin" if l == "sbin" else f"usr/{l}", f"{st}/{l}")
    os.symlink("bin", f"{st}/usr/sbin")
    tools = "python3.12 dash bash cat cp ls mkdir rm chmod chown sleep echo env head tail grep sed find tar id uname hostname whoami date ip base64 ldd git curl wget openssl mv ln touch tr cut sort uniq mawk xargs basename dirname readlink stat sha256sum md5sum mktemp ps pkill kill nohup xz gzip file wc du df seq dd tee yes timeout printf nproc free uptime jq".split()
    libs = set()
    for t in tools:
        p = os.path.realpath(shutil.which(t))
        shutil.copy(p, f"{st}/usr/bin/{t}")
        libs.update(re.findall(r"(/\S+\.so\S*)", subprocess.run(["ldd", p], capture_output=True, text=True).stdout))
    # Several Node versions: each project gets the one it asks for (room.pick_node)
    for major, path in NODES.items():
        os.makedirs(f"{st}/usr/node/{major}/bin")
        shutil.copy(os.path.expanduser(path), f"{st}/usr/node/{major}/bin/node")
        libs.update(re.findall(r"(/\S+\.so\S*)", subprocess.run(["ldd", os.path.expanduser(path)], capture_output=True, text=True).stdout))
    node = os.path.expanduser(NODES[max(NODES)])
    os.symlink(f"/usr/node/{max(NODES)}/bin/node", f"{st}/usr/bin/node")
    os.symlink("mawk", f"{st}/usr/bin/awk")
    put(f"{HERE}/unzip_shim.py", f"{st}/usr/bin/unzip")  # second stages often come as a ZIP
    os.chmod(f"{st}/usr/bin/unzip", 0o755)
    # yarn and pnpm, any version: scripts go through npm (see pm_shim.py)
    for name in ("yarn", "yarnpkg", "pnpm"):
        put(f"{HERE}/pm_shim.py", f"{st}/usr/bin/{name}")
        os.chmod(f"{st}/usr/bin/{name}", 0o755)
    # npm itself, for projects whose scripts call "npm run ..."
    shutil.copytree(os.path.dirname(node) + "/../lib/node_modules/npm", f"{st}/usr/lib/node_modules/npm", symlinks=True)
    for name, cli in (("npm", "npm-cli.js"), ("npx", "npx-cli.js")):
        open(f"{st}/usr/bin/{name}", "w").write("#!/bin/sh\nexec node /usr/lib/node_modules/npm/bin/" + cli + ' --offline "$@"\n')
        os.chmod(f"{st}/usr/bin/{name}", 0o755)
    libs.update(re.findall(r"(/\S+\.so\S*)", subprocess.run(["ldd", node], capture_output=True, text=True).stdout))
    put(f"{HERE}/clock.cjs", f"{st}/usr/lib/clock.cjs")
    put(f"{HERE}/use.cjs", f"{st}/usr/lib/use.cjs")  # calls what a package exports
    put(f"{HERE}/vscode-host.cjs", f"{st}/usr/lib/vscode-host.cjs")  # starts a VS Code extension as the editor does
    shutil.copytree(f"{HERE}/pyshim", f"{st}/usr/lib/hcpy", ignore=shutil.ignore_patterns("__pycache__"))  # setuptools stand-in for setup.py
    # The Windows and Mac passes: what scripts are told about the system, and the
    # system commands they call (osfake/)
    import room
    os.makedirs(f"{st}/usr/lib/node", exist_ok=True)
    put(f"{HERE}/osfake/env.cjs", f"{st}/usr/lib/node/env.cjs")
    os.makedirs(f"{st}/usr/lib/hcos", exist_ok=True)
    put(f"{HERE}/osfake/sitecustomize.py", f"{st}/usr/lib/hcos/sitecustomize.py")
    os.makedirs(f"{st}/usr/lib/hcshims", exist_ok=True)
    put(f"{HERE}/osfake/shim.sh", f"{st}/usr/lib/hcshims/.shim")
    os.chmod(f"{st}/usr/lib/hcshims/.shim", 0o755)
    for name in room.SHIMS:
        os.symlink(".shim", f"{st}/usr/lib/hcshims/{name}")
    os.symlink("python3.12", f"{st}/usr/bin/python3")
    for g in ("git-receive-pack", "git-upload-pack", "git-upload-archive"):  # push and fetch, even to a folder
        os.symlink("git", f"{st}/usr/bin/{g}")
    os.symlink("dash", f"{st}/usr/bin/sh")
    shutil.copytree("/usr/lib/python3.12", f"{st}/usr/lib/python3.12", symlinks=True, ignore=shutil.ignore_patterns("test", "__pycache__", "idlelib", "*.a"))
    for so in os.listdir("/usr/lib/python3.12/lib-dynload"):
        libs.update(re.findall(r"(/\S+\.so\S*)", subprocess.run(["ldd", f"/usr/lib/python3.12/lib-dynload/{so}"], capture_output=True, text=True).stdout))
    libs.update(f"/lib/x86_64-linux-gnu/{x}" for x in ("libnss_files.so.2", "libnss_dns.so.2", "libresolv.so.2", "libgcc_s.so.1"))
    # the base libraries of any Linux PC: native npm or Python packages need them
    import glob
    for name in ("libc.so.6", "libm.so.6", "libdl.so.2", "librt.so.1", "libpthread.so.0", "libutil.so.1", "libresolv.so.2",
                 "libgcc_s.so.1", "libstdc++.so.6", "libz.so.1", "libanl.so.1", "libcrypt.so.1", "libnss_files.so.2", "libnss_dns.so.2"):
        libs.update(glob.glob(f"/lib/x86_64-linux-gnu/{name}") + glob.glob(f"/usr/lib/x86_64-linux-gnu/{name}"))
    for l in libs:
        to = f"{st}/usr{l}" if not l.startswith("/usr") else st + l
        os.makedirs(os.path.dirname(to), exist_ok=True)
        if os.path.exists(l):
            shutil.copy(os.path.realpath(l), to)
    home = os.path.expanduser("~")
    # Gno and Go are optional: without them a Gno or Go project is reported
    # "tool not in the machine" (GitHub runners build the machine without Gno)
    if os.path.exists(home + "/go/bin/gno") and os.path.isdir(home + "/tools/gno"):
        shutil.copy(home + "/go/bin/gno", f"{st}/usr/bin/gno")
        shutil.copytree(home + "/tools/gno/gnovm/stdlibs", f"{st}/usr/gno/gnovm/stdlibs")
        shutil.copytree(home + "/tools/gno/gnovm/tests/stdlibs", f"{st}/usr/gno/gnovm/tests/stdlibs")
        shutil.copytree(home + "/tools/gno/examples", f"{st}/usr/gno/examples")
    # The machine's own certificate authority: the fake internet answers HTTPS
    # with certificates it signs, so what code sends there can be read.
    os.makedirs(f"{st}/etc/hc", exist_ok=True)
    os.makedirs(f"{st}/etc/ssl/certs", exist_ok=True)
    os.makedirs(f"{st}/usr/lib/ssl", exist_ok=True)
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "3650", "-subj", "/CN=Awa Laptop Root",
                    "-keyout", f"{st}/etc/hc/ca.key", "-out", f"{st}/etc/hc/ca.pem"], check=True, capture_output=True)
    subprocess.run(["openssl", "genrsa", "-out", f"{st}/etc/hc/leaf.key", "2048"], check=True, capture_output=True)
    os.chmod(f"{st}/etc/hc", 0o700)
    for k in ("ca.key", "leaf.key"):
        os.chmod(f"{st}/etc/hc/{k}", 0o600)
    shutil.copy(f"{st}/etc/hc/ca.pem", f"{st}/etc/ssl/certs/ca-certificates.crt")
    os.symlink("/etc/ssl/certs/ca-certificates.crt", f"{st}/usr/lib/ssl/cert.pem")
    os.symlink("/etc/ssl/certs", f"{st}/usr/lib/ssl/certs")
    shutil.copy("/etc/ssl/openssl.cnf", f"{st}/usr/lib/ssl/openssl.cnf")  # openssl req needs it
    # C and C++ (gcc, g++, make, cmake), from the Ubuntu archive (tools/setup/ccdl.sh)
    cc = home + "/tools/ccroot/usr"
    if os.path.isdir(cc):
        for d, dirs, files in os.walk(cc):
            dirs[:] = [x for x in dirs if x not in ("doc", "man", "info", "locale", "lintian", "bug") and not x.startswith("perl")]
            to = os.path.join(f"{st}/usr", os.path.relpath(d, cc))
            os.makedirs(to, exist_ok=True)
            for x in files + [x for x in dirs if os.path.islink(os.path.join(d, x))]:
                if not os.path.lexists(os.path.join(to, x)):  # what the machine has already stays
                    shutil.copy2(os.path.join(d, x), os.path.join(to, x), follow_symlinks=False)
        for name, to in (("cc", "gcc"), ("c++", "g++"), ("cpp", "cpp-13")):
            if not os.path.lexists(f"{st}/usr/bin/{name}"):
                os.symlink(to, f"{st}/usr/bin/{name}")
    # Rust (tools/setup/rustdl.sh) and Foundry
    for src, to in ((home + "/tools/rust", f"{st}/usr/rust"), (home + "/tools/foundry", f"{st}/usr/foundry")):
        if os.path.isdir(src):
            shutil.copytree(src, to, symlinks=True, ignore=shutil.ignore_patterns("doc", "man"))
    goroot = os.environ.get("HC_GOROOT") or f"{home}/tools/go"
    for x in ("bin", "pkg", "src", "lib", "go.env", "VERSION"):
        y = f"{goroot}/{x}"
        if os.path.isdir(y):
            shutil.copytree(y, f"{st}/usr/go/{x}", symlinks=True, ignore=shutil.ignore_patterns("testdata", "*_test.go"))
        elif os.path.exists(y):
            shutil.copy(y, f"{st}/usr/go/{x}")
    # Go parts built in advance, so that a project starts in time
    go = {"PATH": f"{goroot}/bin:/usr/bin:/bin", "HOME": home, "GOCACHE": f"{st}/usr/gocache", "CGO_ENABLED": "0", "GOTOOLCHAIN": "local", "GOFLAGS": "-mod=mod"}
    for a in (["build"], ["vet"]) if os.path.isdir(f"{goroot}/bin") else ():
        subprocess.run(["go"] + a + ["net/http", "testing", "os/exec", "encoding/json", "crypto/tls", "flag", "log", "testing/internal/testdeps"], env=go, cwd=st, check=True)
    for f in ("guest.py", "room.py", "skip.py"):
        put(f"{HERE}/{f}", f"{st}/{f}")
    os.chmod(f"{st}/guest.py", 0o755)
    open(f"{st}/etc/resolv.conf", "w").write("nameserver 10.66.0.1\n")
    open(f"{st}/etc/passwd", "w").write("root:x:0:0::/:/bin/sh\nawa:x:1000:1000::/home/awa:/bin/sh\n")
    open(f"{st}/etc/hostname", "w").write("awa-ThinkPad-X13-Gen2\n")
    open(f"{st}/etc/hosts", "w").write("127.0.0.1 localhost\n127.0.1.1 awa-ThinkPad-X13-Gen2\n")
    open(f"{st}/etc/nsswitch.conf", "w").write("hosts: files dns\n")
    subprocess.run(["mksquashfs", st, DISK, "-noappend", "-all-root", "-quiet", "-comp", "gzip"], check=True, stdout=subprocess.DEVNULL)
    shutil.rmtree(st)
    print("built", os.path.getsize(DISK) >> 20, "MB")


def run(repo, when="now", wall=150):
    out = tempfile.mkdtemp()
    try:
        fetch.bring(repo, out)
        return boot(out, when, wall)
    finally:
        shutil.rmtree(out)


PER_MACHINE_GB, KEEP_FREE_GB = 1.8, 1.5  # QEMU gets 1.5 GB, plus its own needs; room left for the rest


def machines():
    """Machines at the same time. BR_MACHINES chooses; otherwise counted from
    the free memory (1.8 GB each, 1.5 GB kept free) and the cores (2 each).
    Inside WSL the memory Windows itself uses cannot be seen, and a PC with
    8 GB already ran short with two: there, at most 2 and only with room."""
    if os.environ.get("BR_MACHINES"):
        return max(1, min(10, int(os.environ["BR_MACHINES"])))
    try:
        free = next(int(l.split()[1]) for l in open("/proc/meminfo") if l.startswith("MemAvailable:")) / 1048576
        wsl = "microsoft" in open("/proc/version").read().lower()
    except (OSError, StopIteration, ValueError):
        return 1
    n = min(int((free - KEEP_FREE_GB) // PER_MACHINE_GB), (os.cpu_count() or 2) // 2, 10)
    return max(1, min(n, 2 if wsl and free >= 5 else 1 if wsl else n))


def scan(source, on_pass=None, private=False, quick=False, mine=None):
    """Brings the code once, then tests it in several machines, at several
    dates. on_pass(name, result) is called as soon as each machine ends, so a
    page can show "caught" after the first one, without waiting for all.
    quick: stop after the first two passes when the reading found no sign and
    nothing hinted at Windows, a Mac or a date (the answer says so)."""
    t = time.time()
    out, disk, runs, later = tempfile.mkdtemp(), None, {}, None
    try:
        info = fetch.bring(source, out, private, progress=(lambda d, n: on_pass("progress", {"done": d, "total": n})) if on_pass else None)
        if on_pass:
            on_pass("fetched", {"seconds": round(time.time() - t, 1), **info})
        # 0. This very code already has a circle's alert (Base or Gno): answered at once
        old = lookout.known(info.get("tree"))
        if old:
            if on_pass:
                on_pass("known", old)
            return {"verdict": "CAUGHT", "facts": old["facts"] or "none", "known": old, "suspect": [], **info, "passes": {},
                    "why": "; ".join(info["notes"] + [f"already alerted by the circle {old['circle']} ({old['state']})"]),
                    "partial": info["missing"][:12], "seconds": round(time.time() - t, 1)}
        # 0b. A package it depends on is already known as malware (OSV.dev): answered at once
        bad = lookout.osv_project(out)
        if bad:
            facts = ",".join(f"known-malware:{n}@{v or 'any'}:{i}" for _, n, v, i in bad)[:200]
            if on_pass:
                on_pass("osv", {"bad": bad})
            return {"verdict": "CAUGHT", "facts": facts, "answer": witness_answer("CAUGHT", facts), "known_malware": bad, "suspect": [], **info, "passes": {},
                    "why": "; ".join(info["notes"] + ["a package it depends on is known malware (OSV.dev)"]),
                    "partial": info["missing"][:12], "seconds": round(time.time() - t, 1)}
        # 1. Read without running (under a second): shown at once, never a reason to skip the machine
        read = lookout.read(out + "/repo.tar")
        info["read"] = read
        if on_pass:
            on_pass("read", {"suspect": read, "seconds": round(time.time() - t, 1)})
        hinted = lookout.hints(out + "/repo.tar")
        # a date written in the code: the far machine wakes just after it
        wake = lookout.wake_dates(out + "/repo.tar")
        if wake:
            import datetime
            info["far_date"] = (datetime.date.fromisoformat(wake[-1]) + datetime.timedelta(days=2)).isoformat()
            hinted.add("time")
        info["order"] = order(plan(hinted), hinted, mine)
        info["mine"] = mine
        # The scanner (GuardDog) can take tens of seconds: it runs next to the machines, not before them
        scanner = ThreadPoolExecutor(1)
        later = scanner.submit(scanner_step, out + "/repo.tar", lookout.guarddog_tar, on_pass, t)
        # 2. The machines
        disk = pack(out)

        running, caught = {}, threading.Event()

        def one(w):
            if caught.is_set():
                return None  # already caught: no need to wait for more machines
            # unpacking many packages inside the machine takes time too
            native = 400 if info.get("crates") or info.get("solcs") or info.get("gomods") else 200
            when = w
            if info.get("far_date") and w.split("+")[-1] == "far":  # a date written in the code: wake just after it
                when = w.replace("far", info["far_date"])
            r = boot_disk(disk, when, native + int(0.3 * (info["packages"] + info["wheels"]) + 0.2 * info.get("crates", 0)), running)
            if caught.is_set() and r["verdict"] != "CAUGHT":
                r = {"verdict": "STOPPED", "opened": [], "contacts": [], "secret_sent": False, "output": "stopped: another machine had already caught it"}
            elif r["verdict"] == "CAUGHT" and not caught.is_set():
                caught.set()  # the first catch stops every other machine of this test at once
                for pid in list(running):
                    try:
                        os.killpg(pid, 9)
                    except OSError:
                        pass
            runs[w] = r
            if on_pass:
                on_pass(w, r)
            return r

        with ThreadPoolExecutor(machines()) as ex:
            # Enough machines for every pass (a server): all at once, the time of one pass
            k = 3 if mine and mine in info["order"][:3] else 2  # the person's own system belongs to the first wave
            groups = (info["order"],) if machines() >= len(info["order"]) else (info["order"][:k], info["order"][k:])
            for gi, group in enumerate(groups):
                list(ex.map(one, group))
                if any(r["verdict"] == "CAUGHT" for r in runs.values()):
                    break
                if quick and gi == 0 and len(groups) > 1 and not read and not hinted and all(r["verdict"] == "NOTHING SEEN" for r in runs.values()):
                    info["quick"] = True  # nothing to chase: the other passes are skipped, and the answer says so
                    info["first_wave"] = len(group)
                    break
                # A tool was missing that Honeyclone may bring: bring it, test again
                import toolbox
                lack = {m.split(": ", 1)[1] for r in runs.values() for m in r.get("partial", []) if m.startswith("tool not in the machine: ")}
                extra = {t: "" for t in lack if t in toolbox.ALLOWED and t not in info.get("tools", [])}
                if extra:
                    n, m = toolbox.bring(extra, out, fetch.get)
                    info["notes"] += n
                    info["missing"] += m
                    info["tools"] = sorted(set(info.get("tools", [])) | set(extra))
                    shutil.rmtree(os.path.dirname(disk))
                    disk = pack(out)
                    for w in group:
                        runs.pop(w, None)
                    list(ex.map(one, group))
                    if any(r["verdict"] == "CAUGHT" for r in runs.values()):
                        break
        info["read"] = read + later.result()
    except fetch.Refused as e:
        # A package could not be downloaded (npm and PyPI take malware down): is it known malware?
        bad = lookout.osv_project(out)
        if bad:
            if on_pass:
                on_pass("osv", {"bad": bad})
            return {"verdict": "CAUGHT", "facts": ",".join(f"known-malware:{n}@{v or 'any'}:{i}" for _, n, v, i in bad)[:200], "answer": "caught:known-malware", "known_malware": bad,
                    "suspect": [], "passes": {}, "why": f"{e}; a package it depends on is known malware (OSV.dev)", "seconds": round(time.time() - t, 1)}
        return {"verdict": "NOT TESTED", "why": str(e), "seconds": round(time.time() - t, 1)}
    finally:
        if later:
            later.result()  # the scanner reads the files below: let it end first
            scanner.shutdown()
        shutil.rmtree(out)
        if disk:
            shutil.rmtree(os.path.dirname(disk))
    v = [r["verdict"] for r in runs.values() if r["verdict"] != "STOPPED"]
    full = len(v) == len(info.get("order", PASSES)) or (info.get("quick") and len(v) == info.get("first_wave", 2))
    worst = "CAUGHT" if "CAUGHT" in v else "NOTHING SEEN" if set(v) == {"NOTHING SEEN"} and full else "NOT TESTED"
    if info.get("quick") and worst == "NOTHING SEEN":
        info["notes"].append(f"quick test: {len(v)} of {len(PASSES)} passes (no sign, no hint); without --quick, all of them run")
    # What could not be tried is said plainly, next to the verdict
    info["partial"] = sorted({x for r in runs.values() for x in r.get("partial", [])} | set(info["missing"]))[:12]
    opened = sorted({o for r in runs.values() for o in r["opened"]})
    facts = describe(runs, opened) or ("sent:bait" if worst == "CAUGHT" else "none")
    if info.get("rogue_registries"):  # its own package source: real packages swapped for others
        worst = "CAUGHT"
        facts = ",".join(["registry:" + h for h in info["rogue_registries"]] + ([facts] if facts not in ("none", "sent:bait") else []))[:200]
    suspect = suspects(info.get("read", []), runs)
    if worst != "CAUGHT" and suspect:
        worst = "SUSPECT"
    return {"verdict": worst, "facts": facts, "answer": witness_answer(worst, facts), "suspect": suspect, "why": "; ".join(info["notes"]), **info, "passes": runs, "seconds": round(time.time() - t, 1)}


def scanner_step(path, scan_with, on_pass, t):
    """Runs the scanner while the machines work; its signs are shown when ready."""
    try:
        found = scan_with(path)
    except Exception:  # an optional helper: a crash here must never stop a test
        found = []
    if on_pass:
        on_pass("scanner", {"suspect": found, "seconds": round(time.time() - t, 1)})
    return found


def suspects(read, runs):
    """SUSPECT: what reading found, and what the machines saw that is no proof
    of theft but that code you install has no reason to do."""
    seen = read + [x for r in runs.values() for x in r.get("suspect", [])]
    return list(dict.fromkeys(seen))[:12]


def describe(runs, opened):
    """The facts, in the answer format of the alerts contract (a-z 0-9 . / : , - _)."""
    out = ["read:" + o for o in opened]
    out += ["changed:" + c for c in sorted({c for r in runs.values() for c in r.get("persisted", [])})]
    if any(r.get("spread") for r in runs.values()):
        out.append("spread:other-repos")
    out += ["leaked:machine-name:" + h for h in sorted({h for r in runs.values() for h in r.get("identity", [])})]
    out += ["sent-to:" + c for c in sorted({c for r in runs.values() for c in r.get("collectors", [])})]
    out += ["sent-data-to:" + c for c in sorted({c for r in runs.values() for c in r.get("uploads", [])})]
    out += ["sabotage:" + c for c in sorted({c for r in runs.values() for c in r.get("sabotage", [])})]
    out += ["ran:" + c for c in sorted({c for r in runs.values() for c in r.get("os_attacks", [])})]
    out += ["ran-download:" + c for c in sorted({c for r in runs.values() for c in r.get("ran_downloads", [])})]
    out += ["tests-sent-to:" + c for c in sorted({c for r in runs.values() for c in r.get("uploads_in_tests", [])})]
    return ",".join(re.sub(r"[^a-z0-9./:,_-]", "-", x.lower()) for x in out)[:200]


# The sealed answer of a witness: what kinds of things the code did, not where
# or when. Paths, hosts, the phase (install or tests) and which machine caught
# it first can differ between two honest witnesses; these kinds do not.
# Tests calling their own service are told, not judged: not in the answer.
KINDS = {"read": "secrets", "changed": "persists", "spread": "spreads", "leaked": "machine-name", "sent-to": "collector",
         "sent-data-to": "uploads", "sabotage": "sabotage", "ran": "os-commands", "ran-download": "downloads-code",
         "registry": "registry", "known-malware": "known-malware", "sent": "secrets"}


def witness_answer(verdict, facts):
    """caught:<kinds, sorted> for CAUGHT, none otherwise: the same for every
    honest witness of the same version, so three of them can agree on chain."""
    if verdict != "CAUGHT":
        return "none"
    kinds = {KINDS[f.split(":")[0]] for f in (facts or "").split(",") if f.split(":")[0] in KINDS}
    if len(kinds) > 1:  # an upload's phase (install or tests) can differ between witnesses: kept only when it is the sole reason
        kinds.discard("uploads")
    return "caught:" + (",".join(sorted(kinds)) or "unknown")


def pack(folder):
    """One read-only disk with the code, shared by every machine of a scan."""
    os.chmod(folder, 0o755)  # the ordinary user of the machine must read it
    disk = tempfile.mkdtemp() + "/repo.sq"
    subprocess.run(["mksquashfs", folder, disk, "-noappend", "-all-root", "-quiet", "-comp", "lz4"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return disk


# Days ahead, drawn again for every scan: no fixed date a virus could learn
# and step around (Dec 24 instead of Dec 25), none to update by hand. A virus
# that checks the date again and again is already seen by "skip", where each
# of its waits moves the clock forward.
AHEAD = {"soon": (20, 75), "far": (120, 1100)}
# "win" and "mac": the machine says it is Windows or macOS, for the virus that
# keeps its attack for those systems (osfake/)
PASSES = ["now", "skip", "win", "mac", "soon", "far"]
FIRST = {"win": ["win"], "mac": ["mac"], "time": ["skip", "soon", "far"]}
# A time bomb kept for one system: "win+far" says Windows AND wakes years
# ahead. Added when the code names that system, and always on a machine big
# enough to run them beside the others (they do not lengthen the test).
COMBINED = {"win": ["win+soon", "win+far"], "mac": ["mac+soon", "mac+far"]}


def plan(hinted, room=None):
    """The passes of one test: the six, plus combined ones for a system the
    code names, plus all combined ones when there is room for ten machines."""
    room = machines() if room is None else room
    extra = [w for o in ("win", "mac") if o in hinted for w in COMBINED[o]]
    if room >= 6:
        extra = [w for o in ("win", "mac") for w in COMBINED[o]]
    return PASSES + list(dict.fromkeys(extra))


def order(passes, hinted, mine=None):
    """The machines the code seems to wait for go first (lookout.hints), then
    the one of the person's own system (mine: "win", "mac" or "now"), so the
    answer that matters to them comes early. Only the order changes: all run
    if nothing is caught."""
    first = [w for h in ("win", "mac", "time") if h in hinted for w in FIRST[h] if w in passes]
    first = list(dict.fromkeys(first))[:2]
    if mine in passes and mine not in first:
        first.append(mine)
    return first + [w for w in passes if w not in first]


def my_system():
    """The pass that looks like this person's computer: Windows under WSL (or
    when git.exe makes the clone), a Mac on macOS, Linux otherwise."""
    try:
        if "microsoft" in open("/proc/version").read().lower():
            return "win"
    except OSError:
        pass
    return "mac" if sys.platform == "darwin" else "now"

# If code ever got out of the machine, into QEMU, it would find no network
# (own network space), could start no program (seccomp, spawn=deny), and
# would not see the Windows drives, the WSL bridge to Windows, or the
# person's keys, settings and samples: they are covered by empty folders.
HIDE = (
    'for d in /mnt /run/WSL "$HOME/.ssh" "$HOME/.config" "$HOME/.gnupg" "$HOME/.local" "$HOME/.nvm" "$HOME/bgkeys" '
    '"$HOME/hc-samples" "$HOME/.baitroom-cache" "$HOME/br" "$HOME/brt" "$HOME/brn" "$HOME/tools" "$HOME/go"; do '
    '[ -d "$d" ] && { mount -t tmpfs -o size=1m,mode=000 none "$d" || exit 97; }; done; '
    'for f in "$HOME/.gitconfig" "$HOME/.git-credentials" "$HOME/.bash_history" "$HOME/.baitroom-history.json"; do '
    '[ -f "$f" ] && { mount --bind /dev/null "$f" || exit 97; }; done; '
    'unset WSL_INTEROP WSLENV; exec "$@"')


def scan_sample(zip_path, passes=PASSES[:4], wall=200):
    """A real malware sample from a research collection, still in its
    encrypted ZIP: it is opened only inside the machine (guest.py), never on
    this computer."""
    t = time.time()
    if not os.path.getsize(zip_path):  # an empty file in the collection: there is no virus to test
        return {"verdict": "NOT TESTED", "facts": "none", "passes": {}, "notes": ["the sample file is empty"], "fetch_seconds": 0, "packages": 0, "seconds": 0}
    out, disk, runs = tempfile.mkdtemp(), None, {}
    try:
        for name in ("places.json", "links.json", "wheels.json"):
            open(f"{out}/{name}", "w").write("[]")
        notes = sample_packages(zip_path, out)
        fetched = round(time.time() - t)
        # read first, in memory: the encrypted zip is never unpacked on this computer
        kind = "npm" if re.search(r"/(npm|ide_extensions)/", zip_path) else "pypi" if "/pypi/" in zip_path else None
        read = lookout.read(zip_path)
        passes = order(passes, lookout.hints(zip_path))
        shutil.copy(zip_path, out + "/sample.zip")
        disk = pack(out)
        n = len(json.load(open(out + "/places.json"))) + len(json.load(open(out + "/wheels.json")))
        # two machines at once (1.5 GB each): four passes take the time of two; the scanner runs beside them
        with ThreadPoolExecutor(1) as side, ThreadPoolExecutor(min(2, len(passes))) as ex:
            later = side.submit(scanner_step, zip_path, lambda p: lookout.guarddog(p, kind) if kind else [], None, t)
            for w, r in zip(passes, ex.map(lambda w: boot_disk(disk, w, wall + int(0.3 * n)), passes)):
                runs[w] = r
            read += later.result()
    finally:
        shutil.rmtree(out)
        if disk:
            shutil.rmtree(os.path.dirname(disk))
    v = [r["verdict"] for r in runs.values()]
    opened = sorted({o for r in runs.values() for o in r["opened"]})
    worst = "CAUGHT" if "CAUGHT" in v else "NOTHING SEEN" if set(v) == {"NOTHING SEEN"} else "NOT TESTED"
    if worst == "NOTHING SEEN" and any(m.startswith((GONE, WEB_ONLY, TOO_BIG)) for m in notes):
        worst = "NOT TESTED"  # the part that matters was not there: "nothing seen" would mislead
    suspect = suspects(read, runs)
    if worst != "CAUGHT" and suspect:
        worst = "SUSPECT"
    return {"verdict": worst, "facts": describe(runs, opened) or ("sent:bait" if worst == "CAUGHT" else "none"), "suspect": suspect,
            "passes": runs, "notes": notes, "fetch_seconds": fetched, "packages": n, "seconds": round(time.time() - t, 1)}


GONE = "a package it needs is no longer on npm (npm takes malicious versions down): "
WEB_ONLY = "only a web page: nothing in it runs when a developer installs or loads it"
TOO_BIG = "its packages are too big to bring in time (over 6 minutes): the part that matters may be missing"
FETCH_WALL = 360


class FetchLate(BaseException):
    """The fetch limit. Not an OSError (TimeoutError is one): the download
    code retries on OSError and would swallow it."""


def sample_packages(zip_path, out):
    """The packages a sample needs, as its victim's npm or pip would bring
    them. Only its list of packages is read here (package.json, or the
    requirements written in a Python package): nothing of it runs on this
    computer. npm only resolves versions (--package-lock-only --ignore-scripts)."""
    import zipfile, signal
    work = tempfile.mkdtemp()
    tar = out + "/repo.tar"
    notes = []
    late = None
    try:  # a sample whose packages take too long (huge machine-learning ones) must not stop the others
        def too_long(*a):
            signal.alarm(5)  # if some code swallows it, it comes back
            raise FetchLate()
        late = signal.signal(signal.SIGALRM, too_long)
        signal.alarm(FETCH_WALL)
    except ValueError:  # not the main thread: no limit
        late = None
    try:
        with zipfile.ZipFile(zip_path) as z:
            names = sorted((n for n in z.namelist() if not n.endswith("/") and "/node_modules/" not in n), key=lambda n: n.count("/"))
            pkg = next((n for n in names if n.endswith("/package.json")), None)
            req = next((n for n in names if n.endswith(("egg-info/requires.txt", "/requires.txt"))), None)
            info = next((n for n in names if n.endswith("/PKG-INFO") or n.endswith(".dist-info/METADATA")), None)
            with tarfile.open(tar, "w") as t:
                def put(name, data):
                    i = tarfile.TarInfo(name)
                    i.size = len(data)
                    t.addfile(i, io.BytesIO(data))
                if pkg:
                    data = json.loads(z.read(pkg, pwd=b"infected"))
                    keep = {k: data[k] for k in ("name", "version", "dependencies", "optionalDependencies") if k in data}
                    raw = json.dumps(keep).encode()
                    open(work + "/package.json", "wb").write(raw)
                    npm = os.path.dirname(os.path.expanduser(NODES[max(NODES)]))
                    r = subprocess.run([npm + "/node", npm + "/../lib/node_modules/npm/bin/npm-cli.js", "install", "--package-lock-only", "--ignore-scripts",
                                        "--no-audit", "--no-fund", "--legacy-peer-deps"], cwd=work, capture_output=True, timeout=240,
                                       env={"PATH": npm + ":/usr/bin:/bin", "HOME": work, "npm_config_cache": os.path.expanduser("~/.baitroom-cache/npmcli")})
                    put("package.json", raw)
                    if os.path.exists(work + "/package-lock.json"):
                        put("package-lock.json", open(work + "/package-lock.json", "rb").read())
                    else:
                        err = r.stderr.decode(errors="replace")
                        gone = re.search(r"No matching version found for (\S+?)\.?\s|404 Not Found - GET \S+/(\S+?) - ", err)
                        if gone:
                            # The wrapper is what is left: npm takes malicious versions down
                            notes.append(GONE + (gone.group(1) or gone.group(2)).replace("%2f", "/").replace("%2F", "/"))
                        else:
                            first = next((l for l in err.splitlines() if l.startswith("npm error") and "complete log" not in l), err[-120:])
                            notes.append("its npm packages could not be listed: " + first[:160])
                    # Only a web page (a phishing page hosted on npm, opened in a browser):
                    # nothing in it runs when a developer installs or loads it
                    main = str(data.get("main") or ("index.html" if any(n.endswith("/package/index.html") for n in names) else "index.js"))
                    hooks = [k for k in data.get("scripts", {}) if k in ("preinstall", "install", "postinstall", "prepare", "prepublish")]
                    if not hooks and not data.get("bin") and not data.get("dependencies") and main.lower().endswith((".html", ".htm", ".svg", ".css", ".png", ".jpg")):
                        notes.append(WEB_ONLY)
                lines = []
                if req:
                    lines = [l for l in z.read(req, pwd=b"infected").decode(errors="replace").splitlines() if l and not l.startswith("[")]
                elif info:
                    lines = [m for m in re.findall(r"(?m)^Requires-Dist: *([^;\n]+)$", z.read(info, pwd=b"infected").decode(errors="replace"))]
                if lines:
                    put("requirements.txt", "\n".join(lines[:60]).encode() + b"\n")
        places, n1, m1 = fetch.packages(tar, out)
        json.dump(places, open(out + "/places.json", "w"))
        import pyfetch
        wheels, n2, m2 = pyfetch.packages(tar, out, fetch.get)
        # the sample is the project, at the top: run what its own files ask for
        for name in ("npmroots.json", "pyroots.json"):
            if os.path.exists(f"{out}/{name}"):
                os.remove(f"{out}/{name}")
        return notes + n1 + n2 + m1 + m2
    except FetchLate:
        return notes + [TOO_BIG]
    except (zipfile.BadZipFile, ValueError, KeyError, OSError, subprocess.SubprocessError, fetch.Refused) as e:
        return notes + [f"packages not brought: {type(e).__name__}"]
    finally:
        if late is not None:
            signal.alarm(0)
            signal.signal(signal.SIGALRM, late)
        shutil.rmtree(work, ignore_errors=True)


def boot(folder, when="now", wall=150):
    """when: now; skip = long sleeps are cut short, even of many days;
    jump = idle time is skipped, so a long sleep ends at once; or a date. The
    report comes from inside, so it is never trusted to say "safe"."""
    disk = pack(folder)
    try:
        return boot_disk(disk, when, wall)
    finally:
        shutil.rmtree(os.path.dirname(disk))


def boot_disk(disk, when="now", wall=150, running=None):
    """running: a dict where the machine is listed while it works, so the test
    can stop it at once when another machine has already caught the code."""
    tmp = tempfile.mkdtemp()
    os_ = "linux"
    if "+" in when:  # a combined pass: a system and a date
        os_, when = when.split("+", 1)
    elif when in ("win", "mac"):
        os_ = when
    # A blank disk for the home folder: big projects unpack there, not in memory.
    # Sparse: only what is written takes room. Thrown away with tmp.
    work = tmp + "/work.img"
    with open(work, "wb") as f:
        f.truncate(8 << 30)
    subprocess.run(["/usr/sbin/mkfs.ext4", "-q", "-F", "-m", "0", "-O", "^has_journal", "-E", "lazy_itable_init=1,root_owner=0:0", work], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if when in AHEAD:
        import datetime, secrets
        a, b = AHEAD[when]
        when = (datetime.date.today() + datetime.timedelta(days=a + secrets.randbelow(b - a))).isoformat()
    jump = when == "jump"
    a = ["unshare", "-Urnm", "sh", "-c", HIDE, "sh", "qemu-system-x86_64", "-nodefaults", "-no-user-config", "-display", "none", "-no-reboot", "-m", "1536", "-cpu", "max", "-smp", "1" if when == "jump" else "2", "-net", "none",
         "-sandbox", "on,obsolete=deny,elevateprivileges=deny,spawn=deny,resourcecontrol=deny",
         "-drive", f"file={DISK},format=raw,if=virtio,readonly=on", "-drive", f"file={disk},format=raw,if=virtio,readonly=on", "-drive", f"file={work},format=raw,if=virtio",
         "-kernel", KERNEL, "-serial", f"file:{tmp}/console", "-serial", "stdio",
         "-append", f"console=ttyS0 root=/dev/vda ro rootfstype=squashfs init=/guest.py panic=-1 quiet nowatchdog tsc=reliable clocksource=tsc room.skip={int(when == "skip" or bool(re.fullmatch(r"\d{4}-\d\d-\d\d", when)))} room.os={os_} room.all={300000 if jump else 130} room.seconds={300000 if jump else 25} room.look={600 if jump else 0.3}"]
    a += ["-accel", "tcg", "-icount", "shift=0,sleep=off,align=off"] if jump else ["-accel", "kvm", "-accel", "tcg"]
    if re.fullmatch(r"\d{4}-\d\d-\d\d", when):
        a += ["-rtc", f"base={when}T12:00:00"]
    t = time.time()
    p = subprocess.Popen(a, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
    if running is not None:
        running[p.pid] = p
    late = False
    try:
        out, err = p.communicate(timeout=wall)
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, 9)
        out, err = p.communicate()
        late = True
    try:
        r = json.loads(out[:MAX_REPORT])
    except ValueError:
        tail = open(tmp + "/console", errors="replace").read()[-600:] if os.path.exists(tmp + "/console") else ""
        r = {"verdict": "NO REPORT", "opened": [], "contacts": [], "secret_sent": False, "output": f"late={late} {err.decode()[-200:]} {tail}"}
    if running is not None:
        running.pop(p.pid, None)
    r["seconds"] = round(time.time() - t, 1)
    shutil.rmtree(tmp)
    return r


if __name__ == "__main__":
    if sys.argv[1] == "build":
        build()
    elif sys.argv[1] == "scan":
        print(json.dumps(scan(sys.argv[2]), indent=1))
    else:
        print(json.dumps(run(sys.argv[1], *(sys.argv[2:3] or ["now"])), indent=1))
