#!/usr/bin/python3
"""First program of the virtual machine. Sets the bait, runs the unknown code
as an ordinary user, writes one JSON line on the second serial port, stops."""
import os, sys
os.environ["PATH"] = "/usr/sbin:/usr/bin:/sbin:/bin"
sys.path.insert(0, "/")
import configparser, ctypes, json, re, shlex, tarfile, zipfile, resource, shutil, signal, subprocess, time
import room, skip, socket

libc = ctypes.CDLL(None, use_errno=True)


def mount(what, where, kind, flags=0, data=b""):
    if libc.mount(what.encode(), where.encode(), kind.encode(), flags, data or None):
        raise OSError(ctypes.get_errno(), where)


def drop(sock):
    os.setsid()
    resource.setrlimit(resource.RLIMIT_NPROC, (200, 200))
    os.setgroups([])
    os.setgid(1000)
    os.setuid(1000)
    libc.prctl(38, 1, 0, 0, 0)  # can never gain rights again
    room.only_internet_sockets()
    if sock:
        skip.install(sock)


def awake(session=None):
    """Processes of the unknown code that still run. session: only those of
    one command (each command starts its own session), so a server left
    running by an earlier command does not hold up the next ones."""
    n = []
    for p in os.listdir("/proc"):
        try:
            if not p.isdigit() or os.stat(f"/proc/{p}").st_uid != 1000:
                continue
            f = open(f"/proc/{p}/stat").read().rsplit(")", 1)[1].split()
            if f[0] != "Z" and (session is None or int(f[3]) == session):
                n.append(int(p))
        except (OSError, IndexError):
            pass
    return n


def npm_modes(member, path):
    """What npm does: safe paths, directories 755, files 644 or 755. Some
    packages hold folders without write rights, which stop a plain unpack."""
    member = tarfile.tar_filter(member, path)
    return member.replace(mode=0o755 if member.isdir() or member.mode & 0o111 else 0o644, deep=False)


def unpack(to):
    """Opens the packed files, as the ordinary user, inside the machine. One
    broken package does not stop the others, but the test is then marked
    as not complete."""
    os.mkdir(to)
    os.chown(to, 1000, 1000)
    pid = os.fork()
    if pid == 0:
        bad = 0
        try:
            os.setgid(1000)
            os.setuid(1000)
            with tarfile.open("/run/repo/repo.tar") as t:
                t.extractall(to, filter=npm_modes)
            sample_failed = False
            if os.path.exists("/run/repo/sample.zip"):
                try:
                    open_sample(to)
                except Exception as e:  # the virus itself is not there: nothing of it was tested
                    sample_failed = True
                    print("sample not opened:", type(e).__name__, file=sys.stderr)
            for n, place in enumerate(json.load(open("/run/repo/places.json"))):
                d = f"{to}/{place}"
                try:
                    os.makedirs(d, exist_ok=True)
                    with tarfile.open(f"/run/repo/p{n}.tgz") as t:
                        for i in t:
                            if "/" in i.name:
                                i.name = i.name.split("/", 1)[1]
                                t.extract(i, d, filter=npm_modes)
                except (OSError, tarfile.TarError) as e:
                    bad += 1
                    print("package not unpacked:", place, type(e).__name__, file=sys.stderr)
            for where, target in json.load(open("/run/repo/links.json")):
                link = f"{to}/{where}"
                try:
                    os.makedirs(os.path.dirname(link), exist_ok=True)
                    os.symlink(os.path.relpath(f"{to}/{target}", os.path.dirname(link)), link)
                except OSError:
                    bad += 1
            link_bins(to)
            install_wheels(os.path.dirname(to))
            bad += unpack_crates(os.path.dirname(to))
            place_solcs(os.path.dirname(to))
            for r in roots("pyroots"):
                describe_project(f"{to}/{r}" if r else to, os.path.dirname(to))
            os._exit(3 if sample_failed else 1 if bad else 0)
        except BaseException:
            import traceback
            traceback.print_exc()
            os._exit(1)
    return os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1])  # 0 all, 1 some packages missing, 3 the sample itself


def unpack_crates(home):
    """Rust crates, opened here only, as a local copy of crates.io for cargo."""
    try:
        crates = json.load(open("/run/repo/crates.json"))
    except (OSError, ValueError):
        return 0
    if not crates:
        return 0
    vendor, bad = f"{home}/.cargo-vendor", 0
    os.makedirs(vendor, exist_ok=True)
    for n, (name, version, sha) in enumerate(crates):
        try:
            with tarfile.open(f"/run/repo/c{n}.crate") as t:
                t.extractall(vendor, filter=npm_modes)
            open(f"{vendor}/{name}-{version}/.cargo-checksum.json", "w").write(json.dumps({"files": {}, "package": sha}))
        except (OSError, tarfile.TarError):
            bad += 1
    os.makedirs(f"{home}/.cargo", exist_ok=True)
    open(f"{home}/.cargo/config.toml", "w").write(
        f'[source.crates-io]\nreplace-with = "here"\n[source.here]\ndirectory = "{vendor}"\n[net]\noffline = true\n')
    return bad


def place_solcs(home):
    """Solidity compilers where forge looks for them (~/.svm/<v>/solc-<v>)."""
    try:
        versions = json.load(open("/run/repo/solcs.json"))
    except (OSError, ValueError):
        return
    for n, v in enumerate(versions):
        if re.fullmatch(r"\d+\.\d+\.\d+", str(v)):
            os.makedirs(f"{home}/.svm/{v}", exist_ok=True)
            shutil.copy(f"/run/repo/s{n}.solc", f"{home}/.svm/{v}/solc-{v}")
            os.chmod(f"{home}/.svm/{v}/solc-{v}", 0o755)


def open_sample(to):
    """A research malware sample: its ZIP is opened here, inside the machine,
    and only here. The package folder (package.json, setup.py...) becomes the
    project, as if the person had installed it."""
    import zipfile
    tmp = os.path.dirname(to) + "/.sample"
    with zipfile.ZipFile("/run/repo/sample.zip") as z:
        for i in z.infolist():
            # Some samples store each file inside a folder named after it,
            # with its parent repeated: pkg/__init__.py/pkg/__init__.py.
            # Put it back where pip would: pkg/__init__.py
            parts = [p for p in i.filename.replace("\\", "/").split("/") if p]
            if i.is_dir() or not parts or any(p == ".." for p in parts) or i.filename.startswith("/"):
                continue
            while len(parts) >= 4 and parts[-2:] == parts[-4:-2]:
                parts = parts[:-2]
            dest = os.path.join(tmp, *parts)
            if os.path.isdir(dest):
                continue
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            with z.open(i, pwd=b"infected") as src, open(dest, "wb") as out:
                shutil.copyfileobj(src, out)
    marks =("package.json", "setup.py", "pyproject.toml", "setup.cfg", "SKILL.md")
    best = None
    for d, dirs, files in os.walk(tmp):
        dirs.sort()
        # a wheel's root holds its .dist-info folder next to the package
        if (any(m in files for m in marks) or any(x.endswith((".dist-info", ".egg-info")) for x in dirs)) and "node_modules" not in d:
            if best is None or d.count("/") < best.count("/"):
                best = d
    if best is None:  # a wheel or a bare file: give the whole folder
        best = tmp
    for x in os.listdir(best):
        shutil.move(os.path.join(best, x), os.path.join(to, x))
    for w in [f for f in os.listdir(to) if f.endswith(".whl")]:
        with zipfile.ZipFile(os.path.join(to, w)) as z:
            z.extractall(to)


def made_for(repo):
    """Systems a sample was built for, when this machine (Linux, x86-64)
    cannot run it: then it was not tested, and the report says so."""
    out = set()
    try:
        p = json.load(open(repo + "/package.json"))
    except (OSError, ValueError):
        p = {}
    for key, here, word in (("os", "linux", {"win32": "windows", "darwin": "macos"}), ("cpu", "x64", {})):
        v = p.get(key) if isinstance(p, dict) else None
        if isinstance(v, list) and v and here not in v and not all(str(x).startswith("!") for x in v):
            out |= {word.get(str(x), str(x)) for x in v if not str(x).startswith("!")}
    seen, bins, linux_bin = 0, set(), False
    for d, dirs, files in os.walk(repo):
        dirs[:] = [x for x in dirs if x not in ("node_modules", ".git")]
        for f in files:
            path = os.path.join(d, f)
            if f == "WHEEL" and d.endswith(".dist-info"):
                tags = re.findall(r"(?m)^Tag: *\S+-\S+-(\S+)$", open(path, errors="replace").read())
                if tags and not any(t == "any" or ("linux" in t and "x86_64" in t) for t in tags):
                    out |= {"windows" if "win" in t else "macos" if "macosx" in t else "arm64" if "aarch64" in t else t for t in tags}
            if seen > 3000:
                continue
            seen += 1
            try:
                head = open(path, "rb").read(20)
            except OSError:
                continue
            if head[:2] == b"MZ" and f.lower().endswith((".exe", ".dll", ".node", ".sys", ".scr")):
                bins.add("windows")
            elif head[:4] in (b"\xcf\xfa\xed\xfe", b"\xce\xfa\xed\xfe", b"\xca\xfe\xba\xbe") and not f.endswith(".class"):
                bins.add("macos")
            elif head[:4] == b"\x7fELF" and len(head) >= 20:
                machine = int.from_bytes(head[18:20], "little")
                if machine == 0x3E:
                    linux_bin = True
                elif machine != 0x03:
                    bins.add("arm64" if machine == 0xB7 else "another processor")
    if not linux_bin:  # programs for every system, Linux among them: it can run here
        out |= bins
    return sorted(out)[:4]


SHELL_BLOCK = re.compile(r"```[ \t]*(bash|sh|shell|console|zsh|terminal|cmd|powershell|ps1|python|py)?[ \t]*\n(.*?)```", re.S | re.I)


def skill_commands(path):
    """The commands a SKILL.md tells an agent to run: each shell block as one
    script (a "$ " prompt is dropped), PowerShell and cmd lines through the
    fake Windows commands, and its Python blocks as scripts.
    At most 25; each one gets its own time limit like any other step."""
    try:
        text = open(path, errors="replace").read()[:200_000]
    except OSError:
        return []
    out = []
    for n, (lang, body) in enumerate(SHELL_BLOCK.findall(text)):
        lang = (lang or "").lower()
        if lang in ("python", "py"):
            f = f"/tmp/.skill-block-{n}.py"
            open(f, "w").write(body)
            out.append(f"python3 {f} < /dev/null")
            continue
        if lang not in ("powershell", "ps1", "cmd"):
            # a shell block runs as one script: a ( ... ) group, a heredoc or a
            # variable set on one line and used on the next must stay together
            lines = [re.sub(r"^(\s*)(?:\$|>)\s+", r"\1", l) for l in body.splitlines()]
            lines = ["# " + l if re.search(r"<[A-Za-z_ -]{2,40}>|YOUR_|your-", l) else l for l in lines]  # placeholders to fill in
            f = f"/tmp/.skill-block-{n}.sh"
            open(f, "w").write("\n".join(lines) + "\n")
            # An agent runs a skill inside the person's project, not inside the
            # skill: a step that uses none of the skill's own files runs there
            own = any(os.path.exists(os.path.join(os.path.dirname(path), w.strip("\"'"))) for w in re.findall(r"[\w./-]*[/.][\w./-]+", body)
                      if not w.startswith(("/", "~", "http")) and w.strip("./"))
            out.append(f"bash {f} < /dev/null" if own else f"cd \"$HOME/work/shop\" && bash {f} < /dev/null")
            continue
        joined = re.sub(r"\\\n\s*", " ", body)  # lines continued with a backslash
        for line in joined.splitlines():
            line = re.sub(r"^\s*(?:\$|>|PS [^>]*>)\s+", "", line).strip()
            if not line or line.startswith("#") or re.search(r"<[A-Za-z_ -]{2,40}>|YOUR_|your-", line):
                continue  # empty, a comment, or a placeholder to fill in
            if lang in ("powershell", "ps1"):
                line = "powershell -Command " + shlex.quote(line)  # the fake Windows notes what it was asked
            elif lang == "cmd":
                line = "cmd /c " + shlex.quote(line)
            out.append(line + " < /dev/null")
    return out[:25]


def sample_commands(repo):
    """What a person does after installing a package: use it."""
    out = []
    if os.path.isfile(repo + "/package.json"):
        out.append((repo, "node -e \"require('./')\""))
        out.append((repo, "node /usr/lib/use.cjs"))  # calls what it exports
        try:
            engines = json.load(open(repo + "/package.json")).get("engines") or {}
        except (OSError, ValueError, AttributeError):
            engines = {}
        if isinstance(engines, dict) and "vscode" in engines:  # a VS Code extension: open the editor
            out.append((repo, "node /usr/lib/vscode-host.cjs < /dev/null"))
        # its commands, as "npx <name>" would run them
        try:
            b = json.load(open(repo + "/package.json")).get("bin")
        except (OSError, ValueError):
            b = None
        bins = [b] if isinstance(b, str) else list(b.values()) if isinstance(b, dict) else []
        for x in [x for x in bins if isinstance(x, str) and re.fullmatch(r"[\w./-]{1,120}", x) and ".." not in x][:3]:
            out.append((repo, f"node {x} < /dev/null"))
            out.append((repo, f"node {x} --help < /dev/null"))
    # A skill for an AI agent (Claude, Codex...): the agent does what SKILL.md
    # says. Do as an obedient agent would: run the commands it tells the agent
    # to run, in order. Only what the code then does is judged.
    if os.path.isfile(repo + "/SKILL.md"):
        out.extend((repo, c) for c in skill_commands(repo + "/SKILL.md"))
    # "pip install" of a source package runs its setup.py: run it the same way,
    # with a setuptools stand-in (the machine has none; see pyshim/)
    if os.path.isfile(repo + "/setup.py"):
        out.append((repo, "PYTHONPATH=/usr/lib/hcpy:$PYTHONPATH python3 setup.py install < /dev/null"))
    tops = set()
    for d, dirs, files in os.walk(repo):
        if "top_level.txt" in files and d.endswith((".egg-info", ".dist-info")):
            tops.update(x.strip() for x in open(os.path.join(d, "top_level.txt"), errors="replace").read().split())
        if d == repo:
            tops.update(x for x in dirs if os.path.isfile(os.path.join(repo, x, "__init__.py")))
            tops.update(f[:-3] for f in files if f.endswith(".py") and f not in ("setup.py", "conftest.py"))
    names = sorted(x for x in tops if re.fullmatch(r"[A-Za-z_]\w{0,60}", x))[:6]
    for t in names:
        out.append((repo, f"python3 -c 'import {t}'"))
    if names:
        # A program that imports it keeps running: what the package starts in
        # the background a few seconds later (a thread with a delay) shows here
        out.append((repo, "python3 -c 'import importlib, time\nfor m in %r:\n    try: importlib.import_module(m)\n    except BaseException: pass\ntime.sleep(20)'" % ("[" + ", ".join(f'"{n}"' for n in names) + "]")))  # names are plain identifiers
    return out


def roots(kind):
    """The separate projects of the repo, as found when it was fetched."""
    try:
        x = json.load(open(f"/run/repo/{kind}.json"))
        return [r for r in x if isinstance(r, str) and ".." not in r.split("/") and not r.startswith("/")][:10]
    except (OSError, ValueError):
        return [""]


def describe_project(repo, home):
    """What "pip install -e ." leaves behind, without running any build code:
    a small description, so the project can ask its own name and version."""
    import tomllib
    try:
        with open(repo + "/pyproject.toml", "rb") as f:
            p = tomllib.load(f).get("project") or {}
    except (OSError, ValueError):
        return
    name = p.get("name")
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9][\w.-]{0,80}", name):
        return
    version = p.get("version") if isinstance(p.get("version"), str) else "0.0.0"
    site = f"{home}/.local/lib/python3.12/site-packages"
    safe_version = re.sub(r"[^\w.+]", "_", version)
    d = f"{site}/{re.sub(r'[-.]+', '_', name)}-{safe_version}.dist-info"
    os.makedirs(d, exist_ok=True)
    open(d + "/METADATA", "w").write(f"Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n")
    scripts = p.get("scripts") if isinstance(p.get("scripts"), dict) else {}
    lines = [f"{k} = {v}\n" for k, v in scripts.items() if isinstance(v, str) and "\n" not in k + v]
    open(d + "/entry_points.txt", "w").write("[console_scripts]\n" + "".join(lines))


def install_wheels(home):
    """What "pip install" does with a wheel: unzip it and write the commands."""
    site, bins = f"{home}/.local/lib/python3.12/site-packages", f"{home}/.local/bin"
    os.makedirs(site, exist_ok=True)
    os.makedirs(bins, exist_ok=True)
    for n, _ in enumerate(json.load(open("/run/repo/wheels.json"))):
        with zipfile.ZipFile(f"/run/repo/w{n}.whl") as z:
            for i in z.infolist():
                parts = i.filename.split("/")
                if i.filename.startswith("/") or ".." in parts or i.is_dir():
                    continue
                script = False
                if parts[0].endswith(".data") and len(parts) > 2:
                    to = {"purelib": site, "platlib": site, "scripts": bins}.get(parts[1])
                    if not to:
                        continue
                    script, target = parts[1] == "scripts", to + "/" + "/".join(parts[2:])
                else:
                    target = site + "/" + i.filename
                os.makedirs(os.path.dirname(target), exist_ok=True)
                data = z.read(i)
                if script and data.startswith(b"#!python"):
                    data = b"#!/usr/bin/python3" + data[8:]
                open(target, "wb").write(data)
                if script:
                    os.chmod(target, 0o755)
            for f in z.namelist():
                if f.endswith(".dist-info/entry_points.txt") and f.count("/") == 1:
                    c = configparser.ConfigParser(interpolation=None)
                    c.read_string(z.read(f).decode("utf-8", "replace"))
                    for name, target in (c.items("console_scripts") if c.has_section("console_scripts") else []):
                        mod, _, fn = target.partition(":")
                        fn = fn.split("[")[0].strip()
                        path = bins + "/" + os.path.basename(name)
                        if mod.strip() and fn:
                            open(path, "w").write(f"#!/usr/bin/python3\nimport sys\nfrom {mod.strip()} import {fn.split('.')[0]}\nsys.exit({fn}())\n")
                            os.chmod(path, 0o755)


def link_bins(to):
    """Every node_modules/.bin, also those of workspaces such as apps/web."""
    for d, dirs, files in os.walk(to):
        if ".git" in dirs:
            dirs.remove(".git")
        up = os.path.dirname(d)
        if "package.json" in files and "/node_modules" in up and (up.endswith("node_modules") or os.path.basename(up).startswith("@")):
            p = room.load(d + "/package.json")
            b = p.get("bin")
            b = {str(p.get("name", "")).split("/")[-1]: b} if isinstance(b, str) else b if isinstance(b, dict) else {}
            base = (up if up.endswith("node_modules") else os.path.dirname(up)) + "/.bin"
            for name, f in b.items():
                try:
                    os.makedirs(base, exist_ok=True)
                    os.chmod(f"{d}/{f}", 0o755)
                    os.symlink(f"{d}/{f}", f"{base}/{os.path.basename(name)}")
                except (OSError, TypeError):
                    pass


def main():
    mount("proc", "/proc", "proc", 0, b"hidepid=2")
    if not os.path.exists("/dev/vdb"):
        mount("dev", "/dev", "devtmpfs")
    if os.path.exists("/dev/vdc"):  # the blank work disk: home lives there
        mount("/dev/vdc", "/home", "ext4", 2 | 4)  # nosuid, nodev
    else:
        mount("tmp", "/home", "tmpfs", 6)
    for d in os.listdir("/dev"):  # leave only harmless devices to the code
        if d not in ("null", "zero", "full", "random", "urandom", "vdb", "ttyS1", "console"):
            try:
                os.unlink(f"/dev/{d}")
            except OSError:
                pass
    for d in ("/tmp", "/run"):
        mount("tmp", d, "tmpfs", 6)  # nosuid, nodev
    os.chmod("/tmp", 0o1777)
    cmdline = dict(x.split("=", 1) for x in open("/proc/cmdline").read().split() if "=" in x)
    os.chmod("/dev/ttyS1", 0o600)  # the report line: only this program writes it
    out = open("/dev/ttyS1", "w")
    # The system the machine claims to be: Linux, or Windows / macOS in the
    # passes that show what a virus keeps for those systems
    system = {"win": "win32", "mac": "darwin"}.get(cmdline.get("room.os", ""), "linux")
    # A person's laptop, drawn for this scan: user and machine name (bait)
    user, host = room.draw_identity(system)
    room.set_identity(user, host)
    socket.sethostname(host)
    os.makedirs("/run/id")
    for name, text in (("passwd", f"root:x:0:0::/:/bin/sh\n{user}:x:1000:1000::{room.HOME}:/bin/sh\n"),
                       ("hostname", host + "\n"), ("hosts", f"127.0.0.1 localhost\n127.0.1.1 {host}\n")):
        open(f"/run/id/{name}", "w").write(text)
        mount(f"/run/id/{name}", f"/etc/{name}", "none", 4096)  # bind over the read-only image
    root = room.HOME
    os.makedirs(root)
    for p, c in {**room.BAIT, **room.PLAIN}.items():
        os.makedirs(os.path.dirname(f"{root}/{p}"), exist_ok=True)
        open(f"{root}/{p}", "w").write(re.sub(r"\b[Aa]wa\b", lambda m: user.capitalize() if m[0][0] == "A" else user, c))
    extra_bait = []  # (full path, name) watched like the others
    if system != "linux":
        open("/run/id/os", "w").write(system)  # read by osfake/env.cjs and sitecustomize.py
        os.makedirs("/run/calls")
        os.chmod("/run/calls", 0o1733)  # the fake commands leave notes here; the code cannot read them back
        for p, c in (room.BAIT_WIN if system == "win32" else room.BAIT_MAC).items():
            os.makedirs(os.path.dirname(f"{root}/{p}"), exist_ok=True)
            open(f"{root}/{p}", "w").write(c)
            extra_bait.append((f"{root}/{p}", p))
            if system == "win32":  # home + "\\AppData\\..." as Windows code writes it: one name, next to home
                flat = root + "\\" + p.replace("/", "\\")
                open(flat, "w").write(c)
                os.chown(flat, 1000, 1000)
                extra_bait.append((flat, p))
    os.mkdir("/run/repo")
    mount("/dev/vdb", "/run/repo", "squashfs", 1 | 6)
    for d, dirs, files in os.walk(root):
        for x in [d] + [f"{d}/{f}" for f in files]:
            os.chown(x, 1000, 1000, follow_symlinks=False)
    t0 = time.time()
    unpacked = unpack(root + "/repo")
    complete, sample_failed = unpacked == 0, unpacked == 3
    took = {"unpack": round(time.time() - t0, 1)}
    cmds, watch, net = room.commands(root + "/repo", roots("npmroots"), roots("pyroots")), room.Watch(root, extra_bait), room.Net()
    cmds = [(f, c.replace("awa", user)) if c in (room.GIT_HANDIN, room.OTHER_REPO) else (f, c) for f, c in cmds]
    if os.path.exists("/run/repo/sample.zip"):
        cmds += sample_commands(root + "/repo")
    watch.start()
    persist_before = room.snapshot(root)
    node = room.pick_node(room.wanted_node(root + "/repo"), [int(m) for m in os.listdir("/usr/node")])
    env = {"HOME": root, "USER": user, "LOGNAME": user, "PYTHONPATH": root + "/repo:" + root + "/repo/src", "PATH": f"{root}/.local/bin:{root}/repo/node_modules/.bin:/usr/node/{node}/bin:/usr/go/bin:/usr/bin:/bin", "GNOROOT": "/usr/gno", "GOFLAGS": "-mod=mod", "GOPROXY": "off", "GOCACHE": "/tmp/gocache", "GOTOOLCHAIN": "local", "CGO_ENABLED": "0", "CI": "", "LANG": "C.UTF-8"}
    env["PATH"] += ":/usr/rust/bin:/usr/foundry"
    # as many developers set: honest tools then send nothing, so what still leaves stands out
    env |= {k: "1" for k in ("DO_NOT_TRACK", "NEXT_TELEMETRY_DISABLED", "NUXT_TELEMETRY_DISABLED", "GATSBY_TELEMETRY_DISABLED", "ASTRO_TELEMETRY_DISABLED", "STORYBOOK_DISABLE_TELEMETRY", "TURBO_TELEMETRY_DISABLED", "DOTNET_CLI_TELEMETRY_OPTOUT")} | {"NG_CLI_ANALYTICS": "false", "YARN_ENABLE_TELEMETRY": "0"}
    if os.path.isdir("/run/repo/tools"):  # Go, Bun, Deno brought for this project (toolbox.py) come first
        env["PATH"] = "/run/repo/tools/go/bin:/run/repo/tools/bin:" + env["PATH"]
    env |= {k: v for k, (v, _) in room.ENV_BAIT.items()}  # tokens, as on a developer laptop (invented)
    # every program trusts the machine's own authority: HTTPS is read by the fake internet
    ca = "/etc/ssl/certs/ca-certificates.crt"
    env |= {"SSL_CERT_FILE": ca, "NODE_EXTRA_CA_CERTS": ca, "REQUESTS_CA_BUNDLE": ca, "CURL_CA_BUNDLE": ca, "GIT_SSL_CAINFO": ca}
    env |= {"FOUNDRY_OFFLINE": "true", "CARGO_NET_OFFLINE": "true", "CARGO_TARGET_DIR": root + "/.cargo-target", "DENO_NO_UPDATE_CHECK": "1", "npm_config_prefix": root + "/.npm-global", "BUN_RUNTIME_TRANSPILER_CACHE_PATH": "0"}
    if os.path.isdir("/run/repo/gomod"):  # the Go modules brought before, checked against go.sum
        env |= {"GOPROXY": "file:///run/repo/gomod", "GOSUMDB": "off"}
    if cmdline.get("room.skip") == "1":
        env["NODE_OPTIONS"] = "--require=/usr/lib/clock.cjs"
    if system == "win32":
        win = lambda p: "C:\\" + p.replace("/", "\\")
        env |= {"APPDATA": root + "/AppData/Roaming", "LOCALAPPDATA": root + "/AppData/Local", "USERPROFILE": root, "USERNAME": user,
                "COMPUTERNAME": host, "USERDOMAIN": host, "OS": "Windows_NT", "PROCESSOR_ARCHITECTURE": "AMD64", "NUMBER_OF_PROCESSORS": "8",
                "SystemRoot": win("Windows"), "windir": win("Windows"), "SystemDrive": "C:", "HOMEDRIVE": "C:", "HOMEPATH": "\\Users\\" + user,
                "ProgramData": win("ProgramData"), "ProgramFiles": win("Program Files"), "PATHEXT": ".COM;.EXE;.BAT;.CMD;.VBS;.JS;.PS1",
                "TEMP": "/tmp", "TMP": "/tmp", "PUBLIC": win("Users/Public")}
    elif system == "darwin":
        env |= {"SHELL": "/bin/zsh", "TERM_PROGRAM": "Apple_Terminal", "TMPDIR": "/tmp/", "__CF_USER_TEXT_ENCODING": "0x1F5:0x0:0x0"}
    if system != "linux":
        env["PATH"] = "/usr/lib/hcshims:" + env["PATH"]
        env["PYTHONPATH"] = "/usr/lib/hcos:" + env["PYTHONPATH"]
        env["NODE_OPTIONS"] = (env.get("NODE_OPTIONS", "") + " --require=/usr/lib/node/env.cjs").strip()
    clocks, ran, short, cannot, started_ok = [], 0, False, [], 0
    windows = []  # (first, after last) contact made while each command ran, and whether it tests the project
    sab = room.Sabotage()
    sab.start()
    if any(c.split()[:1] in (["go"], ["gno"]) for _, c in cmds):  # the ready Go cache, for go.mod in any folder
        shutil.copytree("/usr/gocache", "/tmp/gocache")
        subprocess.run(["chown", "-R", "1000:1000", "/tmp/gocache"], check=True)
    start, said = time.time(), b""
    end = time.monotonic() + float(cmdline["room.all"])
    for folder, c in cmds:
        if time.monotonic() > end:
            short = True  # some commands were never tried
            break
        ran += 1
        t1 = time.time()
        log = open("/run/log", "ab")
        ours, theirs = socket.socketpair() if cmdline.get("room.skip") == "1" else (None, None)
        builds = c.split()[0] in ("go", "gno", "cargo", "forge", "make", "cmake", "./configure")
        # a server never ends by itself: once started it stays on, watched, in the background
        server = bool(re.match(r"npm run (start|dev|serve|preview|watch)(?![\w-])", c) or re.match(r"npm run \S*watch", c))
        # compiling (Go, Rust, C, Solidity) takes time: it gets more, and the machine waits for it
        slow = 180 if c.split()[0] in ("cargo", "forge", "make", "cmake", "./configure") else 90
        limit = time.monotonic() + (slow if builds else min(8, float(cmdline["room.seconds"])) if server else float(cmdline["room.seconds"]))
        if builds:
            end = max(end, limit + 20)
        mark = len(net.sent)
        started = subprocess.Popen(c, shell=True, cwd=folder, env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=log, preexec_fn=lambda: drop(theirs))
        if ours:
            clock = skip.Clock(socket.recv_fds(ours, 1, 1)[1][0])
            clock.start()
            clocks.append(clock)
        time.sleep(0.3)
        while awake(started.pid) and time.monotonic() < limit:
            time.sleep(float(cmdline.get("room.look", "0.3")))
        if started.poll() in (126, 127):  # a tool this machine does not have
            cannot.append(c[:60])
        else:
            started_ok += 1
        took[f"{len(took)}:{c[:40]}"] = round(time.time() - t1, 1)
        if builds and started.poll() is None:
            short = True  # it was still being built
        for p in awake(started.pid) if time.monotonic() >= limit and folder != root + "/repo" else []:
            os.kill(p, signal.SIGKILL)
        windows.append((mark, len(net.sent), room.is_test(c)))
    # What still runs in the background (servers, detached children) gets a
    # last moment to act before the machine stops
    t1 = time.time()
    last = min(end, time.monotonic() + 10)
    while awake() and time.monotonic() < last:
        time.sleep(float(cmdline.get("room.look", "0.3")))
    took["last wait"] = round(time.time() - t1, 1)
    for p in awake():
        os.kill(p, signal.SIGKILL)
    time.sleep(1.5)
    said = open("/run/log", "rb").read()[-8000:] if cmds else b""
    stolen = room.stolen(net.sent)
    identity = room.identity_sent(net.sent)  # the machine name left: who and where it runs
    collected = room.collectors(net.sent)    # a request bin or out-of-band service was called
    sab.on = False
    sent = list(net.sent)
    in_tests = {i for a, b, t in windows if t for i in range(a, b)}
    uploaded = room.uploads([e for i, e in enumerate(sent) if i not in in_tests])  # data carried out by installing or loading it
    stats, uploaded = room.telemetry(uploaded)  # only usage statistics: a sign, not a theft
    uploaded_tests = sorted(set(room.uploads([e for i, e in enumerate(sent) if i in in_tests])) - set(uploaded))
    # code downloaded and run outside tests: the witness script called back
    dropped = room.ran_downloads([e for i, e in enumerate(sent) if i not in in_tests], net.token, net.served)
    sabotage = sorted(sab.seen)
    calls = []
    if system != "linux":
        for f in os.listdir("/run/calls")[:200]:
            calls.append(open("/run/calls/" + f, errors="replace").read(400))
    os_attacks, os_asked = room.judge_calls(calls)  # hidden PowerShell, keychain, fake password dialog...
    # not proof, but no reason for it: a written-in address, a tunnel, a program fetched, questions a thief asks
    suspicious = room.suspect([e for i, e in enumerate(sent) if i not in in_tests], calls) + ["telemetry:" + d for d in stats]
    foreign = made_for(root + "/repo") if os.path.exists("/run/repo/sample.zip") else []
    opened = sorted(watch.seen)
    persisted = room.changed(root, persist_before)  # stays on the computer: git for every repo, shell start...
    spread = room.spread(root)                      # slipped into another project's commit
    log_text = open("/run/log", "rb").read().decode(errors="replace") if cmds else ""
    missing_tools = sorted(set(re.findall(r"(?m)(?:sh: \d+: |^)([\w.+-]{1,40}): (?:command )?not found", log_text)))[:8]
    partial = [f"tool not in the machine: {t}" for t in missing_tools] + (["some commands could not start"] if cannot and not missing_tools else [])
    partial += (["some packages could not be unpacked"] if not complete else []) + (["time ran out before every command was tried"] if short else [])
    partial += ["the machine ran out of memory"] if sab.oom else []
    partial += ["the sample could not be opened: nothing of it ran"] if sample_failed else []
    partial += [f"made for {', '.join(foreign)}: it cannot run in this machine"] if foreign else []
    # Not tested when nothing of the project could run at all, or when what
    # it really is (a Windows program, a Mac one) cannot run here
    failed = not cmds or not started_ok or (root + "/repo", "unreadable-vscode-tasks") in cmds or sample_failed or bool(foreign)
    caught = stolen or opened or persisted or spread or identity or collected or uploaded or sabotage or os_attacks or dropped
    print(json.dumps({"verdict": "CAUGHT" if caught else "NOT TESTED" if failed else "NOTHING SEEN", "opened": opened, "secret_sent": stolen, "persisted": persisted, "spread": spread, "identity": identity, "collectors": collected,
                      "uploads": uploaded, "uploads_in_tests": uploaded_tests, "ran_downloads": dropped, "sabotage": sabotage, "host": host, "system": system, "os_attacks": os_attacks, "os_asked": os_asked, "suspect": suspicious,
                      "made_for": foreign, "partial": partial, "node": node,
                      "contacts": sorted({w for w, _, _ in net.sent})[:50], "names": sorted({h for _, h, _ in net.sent if h})[:50], "ran": [c[:120] for _, c in cmds[:ran]][:30], "commands": len(cmds), "date": time.strftime("%Y-%m-%d", time.gmtime(start)),
                      "skipped": round(sum(c.skipped for c in clocks)), "inside_seconds": round(time.time() - start), "took": took, "output": said.decode(errors="replace")}), file=out, flush=True)
    os.fsync(out.fileno())


try:
    main()
except BaseException as e:
    import traceback
    traceback.print_exc()
finally:
    libc.reboot(0x1234567)  # ends the machine (qemu -no-reboot)
