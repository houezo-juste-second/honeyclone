"""Gets this computer ready for Honeyclone, in one command:

    python3 honeyclone.py setup              # check, get the machine, give it its own keys
    python3 honeyclone.py setup --scanner    # also install GuardDog (free) for the reading step
    python3 honeyclone.py setup --build      # build the machine here instead of downloading it
    python3 honeyclone.py setup --git-guard  # also: `git clone` tests the project first (bash, zsh)
    python3 honeyclone.py setup --git-guard-off
    python3 honeyclone.py setup --npm-guard  # also: npm install, ci, test, start, run test the code first
    python3 honeyclone.py setup --npm-guard-off
    python3 honeyclone.py setup --tools-guard  # also: npx, yarn, pnpm, pip, cargo, go, forge, make
    python3 honeyclone.py setup --tools-guard-off
    python3 honeyclone.py setup --agent-guard  # prints the hook and MCP settings for AI agents (changes nothing)
    python3 honeyclone.py setup --guards     # every guard at once: git, npm and the other tools
    python3 honeyclone.py status             # what is on and ready

1. Checks what the computer needs: Linux or WSL 2, KVM, QEMU, squashfs-tools.
   What is missing is named, with the command that installs it: nothing is
   installed as root behind your back.
2. Downloads the ready-made machine from the Honeyclone release named in
   machine.json and checks its SHA-256 fingerprint. A file that does not
   match is deleted, never used.
3. Gives the machine its own keys: the certificate authority of its fake
   internet is made again on this computer, so no two copies share it and
   malware cannot learn it from the published file.
4. Puts a `honeyclone` command in ~/.local/bin.
"""
import hashlib, json, os, platform, re, shutil, subprocess, sys, tempfile, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
NEEDED = {"qemu-system-x86_64": "qemu-system-x86", "mksquashfs": "squashfs-tools", "unsquashfs": "squashfs-tools",
          "openssl": "openssl", "git": "git", "file": "file"}
DONE = ".keys-made-here"


def say(s):
    print(s, flush=True)


def check():
    """What this computer lacks, as plain sentences (empty: ready)."""
    lack = []
    if platform.system() != "Linux":
        system = platform.system()
        return [f"Honeyclone runs on Linux. On Windows, use WSL 2 (wsl --install), then run this in Ubuntu."
                if system == "Windows" else f"{system} is not supported yet: the machine needs Linux on x86-64 (WSL 2 on Windows)."]
    if platform.machine() not in ("x86_64", "AMD64"):
        lack.append(f"the machine is built for x86-64; this computer is {platform.machine()}")
    if not os.path.exists("/dev/kvm"):
        lack.append("no /dev/kvm: turn on virtualization (VT-x / AMD-V) in the BIOS; on WSL 2, nested virtualization must be on")
    elif not os.access("/dev/kvm", os.R_OK | os.W_OK):
        lack.append("/dev/kvm is there but not usable by you: sudo usermod -aG kvm $USER, then open a new terminal")
    missing = sorted({pkg for tool, pkg in NEEDED.items() if not shutil.which(tool)})
    if missing:
        lack.append("missing tools: sudo apt-get install -y " + " ".join(missing))
    if not (os.environ.get("HC_NODE20") or shutil.which("node")):
        lack.append("Node is not installed: it lists a project's npm packages (any Node 20 or newer)")
    return lack


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def download(url, to, size):
    """Into to.part, then renamed: a cut download never looks finished."""
    part = to + ".part"
    req = urllib.request.Request(url, headers={"User-Agent": "honeyclone-setup"})
    with urllib.request.urlopen(req, timeout=60) as r, open(part, "wb") as f:
        got, shown = 0, -1
        while block := r.read(1 << 20):
            f.write(block)
            got += len(block)
            if size and got * 10 // size != shown:
                shown = got * 10 // size
                say(f"  {got >> 20} of {size >> 20} MB")
    os.replace(part, to)


def get_machine(vm_dir, spec):
    """The ready-made machine, checked against machine.json. True when in place."""
    disk = os.path.join(vm_dir, "root.sq")
    want = spec.get("root.sq") or {}
    url = os.environ.get("HC_IMAGE_URL") or want.get("url")
    if not url or not want.get("sha256"):
        say("No ready-made machine is published yet. Build it here: python3 honeyclone.py setup --build")
        return False
    if os.path.exists(os.path.join(vm_dir, DONE)) and os.path.exists(disk):
        say("The machine is already here, with its own keys.")
        return True
    say(f"Downloading the machine ({want.get('size', 0) >> 20} MB)...")
    download(url, disk, want.get("size", 0))
    got = sha256(disk)
    if got != want["sha256"]:
        os.remove(disk)
        say(f"The file does not match its fingerprint (got {got[:16]}..., want {want['sha256'][:16]}...). Deleted, not used.")
        return False
    say("Fingerprint checked: it is the published machine.")
    return True


def new_keys(vm_dir):
    """The fake internet's certificate authority, made again here. The read-only
    image is unpacked, given new keys, and packed again (about a minute)."""
    disk = os.path.join(vm_dir, "root.sq")
    need = max(os.path.getsize(disk) * 6, 3 << 30)  # unpacked (about 1.8 GB) and packed again
    if shutil.disk_usage(vm_dir).free < need:
        raise SystemExit(f"Not enough free disk space to give the machine its own keys: {need >> 20} MB needed.")
    say("Giving the machine its own keys...")
    work = tempfile.mkdtemp(dir=vm_dir)
    try:
        st = os.path.join(work, "root")
        subprocess.run(["unsquashfs", "-q", "-n", "-d", st, disk], check=True, stdout=subprocess.DEVNULL)
        hc = os.path.join(st, "etc/hc")
        subj = subprocess.run(["openssl", "x509", "-noout", "-subject", "-nameopt", "compat", "-in", f"{hc}/ca.pem"],
                              capture_output=True, text=True, check=True).stdout.strip().removeprefix("subject=")
        for k in ("ca.key", "ca.pem", "leaf.key"):
            os.remove(f"{hc}/{k}")
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "3650", "-subj", subj,
                        "-keyout", f"{hc}/ca.key", "-out", f"{hc}/ca.pem"], check=True, capture_output=True)
        subprocess.run(["openssl", "genrsa", "-out", f"{hc}/leaf.key", "2048"], check=True, capture_output=True)
        for k in ("ca.key", "leaf.key"):
            os.chmod(f"{hc}/{k}", 0o600)
        shutil.copy(f"{hc}/ca.pem", os.path.join(st, "etc/ssl/certs/ca-certificates.crt"))
        new = os.path.join(work, "root.sq")
        subprocess.run(["mksquashfs", st, new, "-noappend", "-all-root", "-quiet", "-comp", "gzip"], check=True, stdout=subprocess.DEVNULL)
        os.replace(new, disk)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    open(os.path.join(vm_dir, DONE), "w").write("the certificate authority of this machine was made on this computer\n")


def scanner():
    """GuardDog (Datadog, free, Apache 2.0) in its own folder, ~/gd."""
    venv = os.path.expanduser("~/gd")
    if os.path.exists(f"{venv}/bin/guarddog"):
        say("GuardDog is already installed.")
        return
    say("Installing GuardDog in ~/gd...")
    if subprocess.run([sys.executable, "-m", "venv", venv]).returncode:
        raise SystemExit("python3 -m venv failed: sudo apt-get install -y python3-venv, then try again.")
    subprocess.run([f"{venv}/bin/pip", "install", "-q", "guarddog"], check=True)


def command():
    """A `honeyclone` command, so the tool runs from any folder."""
    bin_dir = os.path.expanduser("~/.local/bin")
    os.makedirs(bin_dir, exist_ok=True)
    path = os.path.join(bin_dir, "honeyclone")
    open(path, "w").write(f'#!/bin/sh\nexec python3 "{HERE}/honeyclone.py" "$@"\n')
    os.chmod(path, 0o755)
    say(f"Command ready: honeyclone <link or folder>" + ("" if bin_dir in os.environ.get("PATH", "").split(":") else f"  (add {bin_dir} to your PATH)"))


GUARD = ("# >>> honeyclone git guard >>>", "# <<< honeyclone git guard <<<")
NPM_GUARD = ("# >>> honeyclone npm guard >>>", "# <<< honeyclone npm guard <<<")
TOOLS_GUARD = ("# >>> honeyclone tools guard >>>", "# <<< honeyclone tools guard <<<")
TOOLS = ("npx", "yarn", "pnpm", "pip", "pip3", "uv", "uvx", "cargo", "go", "forge", "make")


def shell_block(marks, func, comment, on=True):
    """A function in bash and zsh (scripts are not affected), between two
    marker lines only, so it can be removed cleanly."""
    for rc in ("~/.bashrc", "~/.zshrc"):
        path = os.path.expanduser(rc)
        if not os.path.exists(path) and not (on and rc == "~/.bashrc"):
            continue
        text = open(path).read() if os.path.exists(path) else ""
        text = re.sub(re.escape(marks[0]) + r".*?" + re.escape(marks[1]) + r"\n?", "", text, flags=re.S)
        if on:
            text = text.rstrip("\n") + f"\n{marks[0]}\n# {comment}\n{func}\n{marks[1]}\n"
        open(path, "w").write(text)
        say(f"{'Guard on' if on else 'Guard removed'} in {rc}" + (" (open a new terminal)" if on else ""))


def git_guard(on=True):
    """git clone tested first."""
    func = (f'git() {{ if [ "$1" = clone ]; then shift; python3 "{HERE}/honeyclone.py" clone "$@"; '
            f'elif [ "$1" = pull ] || [ "$1" = merge ]; then python3 "{HERE}/honeyclone.py" "$@" || return $?; local a=(); '
            'for x in "$@"; do case "$x" in --hc-*) ;; *) a+=("$x") ;; esac; done; command git "${a[@]}"; '
            'else command git "$@"; fi; }')
    shell_block(GUARD, func, "git clone, pull and merge are tested by Honeyclone first. Skip it once: command git ...", on)
    if on:
        say("On Windows (PowerShell), add this line to your profile (notepad $PROFILE):")
        say(f"  . \"{HERE.replace('/mnt/c/', 'C:/')}/tools/guard/git-guard.ps1\"")


def npm_guard(on=True):
    """npm install, ci, test, start, run ... tested first (npm_guard.py decides,
    then the real npm runs, without the --hc-... words that are Honeyclone's)."""
    func = (f'npm() {{ python3 "{HERE}/honeyclone.py" npm "$@" || return $?; local a=(); '
            'for x in "$@"; do case "$x" in --hc-*) ;; *) a+=("$x") ;; esac; done; command npm "${a[@]}"; }')
    shell_block(NPM_GUARD, func, "npm runs code only once Honeyclone tested it. Skip it once: command npm ...", on)
    if on:
        say("On Windows (PowerShell), the same file guards npm too:")
        say(f"  . \"{HERE.replace('/mnt/c/', 'C:/')}/tools/guard/git-guard.ps1\"")


def tools_guard(on=True):
    """npx, yarn, pnpm, pip, cargo, go, forge and make, tested first (run_guard.py
    decides; the real tool runs after, without the --hc-... words)."""
    funcs = "\n".join(
        f'{t}() {{ python3 "{HERE}/honeyclone.py" guard {t} "$@" || return $?; local a=(); '
        f'for x in "$@"; do case "$x" in --hc-*) ;; *) a+=("$x") ;; esac; done; command {t} "${{a[@]}}"; }}' for t in TOOLS)
    # python -m pip: only that use of python goes through Honeyclone; any other python starts at once
    funcs += "\n" + "\n".join(
        f'{py}() {{ if [ "$1" = -m ] && [ "$2" = pip ]; then python3 "{HERE}/honeyclone.py" guard pip "${{@:3}}" || return $?; '
        f'local a=(); for x in "$@"; do case "$x" in --hc-*) ;; *) a+=("$x") ;; esac; done; command {py} "${{a[@]}}"; else command {py} "$@"; fi; }}'
        for py in ("python", "python3"))
    shell_block(TOOLS_GUARD, funcs, "these tools run code only once Honeyclone tested it. Skip it once: command <tool> ...", on)
    if on:
        say("On Windows (PowerShell), the same git-guard.ps1 line guards them too.")


def agent_guard():
    """Prints what to paste for AI agents: nothing is written to their settings,
    the person adds it where they want it."""
    py = f"{HERE}/honeyclone.py"
    win = HERE.startswith("/mnt/")
    native = os.name == "nt"  # Windows without WSL: light mode, with Python for Windows
    py = py.replace("\\", "/")
    run = (lambda a: f"python {py} {a}") if native else (lambda a: f"wsl.exe -d Ubuntu --exec python3 {py} {a}") if win else (lambda a: f"python3 {py} {a}")
    say("AI agents: paste these where you want Honeyclone (nothing was changed for you).")
    say("\nClaude Code, in ~/.claude/settings.json (a hook: refuses CAUGHT, asks for SUSPECT):")
    say(json.dumps({"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": run("agent claude"), "timeout": 900}]}]}}, indent=2))
    say("\nCursor, in ~/.cursor/hooks.json:")
    say(json.dumps({"version": 1, "hooks": {"beforeShellExecution": [{"command": run("agent cursor")}]}}, indent=2))
    cmd, args = (("python", [py, "mcp"]) if native else ("wsl.exe", ["-d", "Ubuntu", "--exec", "python3", py, "mcp"]) if win else ("python3", [py, "mcp"]))
    say("\nAny MCP client (Claude Desktop, Cursor, Windsurf...), the honeyclone_test tool:")
    say(json.dumps({"mcpServers": {"honeyclone": {"command": cmd, "args": args}}}, indent=2))


def status():
    """What is on and ready on this computer, in plain words."""
    import vm
    rc = "".join(open(os.path.expanduser(f)).read() for f in ("~/.bashrc", "~/.zshrc") if os.path.exists(os.path.expanduser(f)))
    ready = os.path.exists(vm.DISK) and os.path.exists(vm.KERNEL)
    say("Honeyclone on this computer:")
    say(f"  sealed machine      {'ready' if ready else 'not ready: run  honeyclone setup'}")
    say(f"  machines at a time  {vm.machines()} (counted from free memory; BR_MACHINES sets it)")
    for marks, what in ((GUARD, "git clone, pull, merge"), (NPM_GUARD, "npm"), (TOOLS_GUARD, "npx, yarn, pnpm, pip, uv, cargo, go, forge, make")):
        say(f"  guard {what:50} {'on' if marks[0] in rc else 'off'}  (bash, zsh)")
    try:
        data = json.load(open(os.path.expanduser("~/.honeyclone/verdicts.json")))
    except (OSError, ValueError):
        data = {}
    counts = {}
    for v in data.values():
        counts[v.get("verdict")] = counts.get(v.get("verdict"), 0) + 1
    say(f"  verdicts kept       {len(data)}" + (" (" + ", ".join(f"{n} {k.lower()}" for k, n in sorted(counts.items())) + ")" if counts else ""))
    say("  Windows PowerShell: the guards are on when your profile loads tools/guard/git-guard.ps1")
    return 0


def main(args):
    if args[:1] == ["--status"]:
        return status()
    if "--guards" in args:  # every guard at once
        args = list(args) + ["--git-guard", "--npm-guard", "--tools-guard"]
    if "--agent-guard" in args:
        agent_guard()
        return 0
    if any(a in args for a in ("--git-guard-off", "--npm-guard-off", "--tools-guard-off")):
        if "--git-guard-off" in args:
            git_guard(False)
        if "--npm-guard-off" in args:
            npm_guard(False)
        if "--tools-guard-off" in args:
            tools_guard(False)
        return 0
    import vm
    lack = check()
    if lack:
        say("This computer is not ready yet:")
        for x in lack:
            say("  - " + x)
        return 1
    say("Computer ready: Linux, KVM, QEMU, squashfs-tools, Node.")
    os.makedirs(vm.VM_DIR, exist_ok=True)
    if "--build" in args:
        vm.build()
        open(os.path.join(vm.VM_DIR, DONE), "w").write("built on this computer\n")
    elif os.path.exists(vm.DISK) and os.path.exists(vm.KERNEL):  # already here: kept (setup --build makes it again)
        say("Sealed machine already here: kept.")
    else:
        spec = json.load(open(os.path.join(HERE, "machine.json")))
        if not get_machine(vm.VM_DIR, spec):
            return 1
        if not os.path.exists(os.path.join(vm.VM_DIR, DONE)):
            new_keys(vm.VM_DIR)
        shutil.copy(os.path.join(HERE, "tools/ci/kernel"), vm.KERNEL)  # the kernel it boots on (GPL, see tools/ci/KERNEL-NOTICE.md)
        os.chmod(vm.KERNEL, 0o644)
    if "--scanner" in args:
        scanner()
    command()
    if "--git-guard" in args:
        git_guard()
    if "--npm-guard" in args:
        npm_guard()
    if "--tools-guard" in args:
        tools_guard()
    if "--guards" in args:
        say("For AI agents, see:  honeyclone setup --agent-guard")
    say("Done. Try it: honeyclone https://github.com/<name>/<project>")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
