"""npm, tested first. Once the guard is on (honeyclone setup --npm-guard),
the npm commands that run code are checked before npm runs them:

  npm install / ci / update / rebuild / test / start / run ...  -> this project is tested
  npm install <package> ...  (also add, -g)                      -> the new packages are tested
  anything else (view, ls, config, login ...)                   -> straight to npm

  CAUGHT       -> npm does not run. --hc-force runs it anyway, after a loud warning;
  SUSPECT      -> the signs are shown and you are asked; --hc-force skips the question;
  NOT TESTED   -> the reasons are shown and you are asked;
  NOTHING SEEN -> npm runs.

A version already tested is not tested again: the answer is kept in
~/.honeyclone/verdicts.json (NOTHING SEEN for 30 days, CAUGHT for good), so
the second npm install of the same project is instant.

    honeyclone npm <npm arguments> [--hc-force] [--hc-quick]   exit 0: run npm; 1: do not; 2: CAUGHT

(--hc-... and not --force: npm has its own --force, which means something else.)
    command npm ...  (bash, zsh)  or  npm.cmd ...  (PowerShell): skips the guard

This file only decides; the shell function (or PowerShell) runs the real npm
when the answer is 0, so npm keeps its own terminal, colors and prompts.
"""
import hashlib, json, os, re, shutil, subprocess, sys, tempfile, time

INSTALL = {"install", "i", "in", "ins", "inst", "insta", "instal", "isnt", "isnta", "isntal", "isntall", "add",
           "ci", "clean-install", "ic", "install-clean", "isntall-clean", "install-ci-test", "cit", "it", "install-test",
           "update", "up", "upgrade", "udpate", "rebuild", "rb"}
RUNS = {"test", "t", "tst", "start", "restart", "stop", "run", "run-script", "rum", "urn"}
# npm options followed by a value in the next argument
WITH_VALUE = {"--registry", "--prefix", "-C", "--cache", "--userconfig", "--tag", "--workspace", "-w", "--omit", "--include",
              "--install-strategy", "--before", "--loglevel", "--script-shell"}
CACHE = os.path.expanduser("~/.honeyclone/verdicts.json")
KEEP = {"NOTHING SEEN": 30 * 86400, "CAUGHT": 10 ** 10}


def split(args):
    """npm arguments -> (the command, the package specs after it, global?)."""
    cmd, specs, glob, i = None, [], False, 0
    while i < len(args):
        a = args[i]
        if a in ("-g", "--global", "--location=global"):
            glob = True
        elif a in WITH_VALUE:
            i += 1
        elif a.startswith("-"):
            pass
        elif cmd is None:
            cmd = a
        else:
            specs.append(a)
        i += 1
    return cmd, specs, glob


SKIP_DIRS = ("node_modules", ".git", ".venv", "venv", "target", "__pycache__", ".tox", "dist", "build")


def project_files(folder):
    """The files a fresh clone of this project would hold: what git keeps
    (no ignored files), or every file but installed packages and build output."""
    try:
        out = subprocess.run(["git", "-C", folder, "ls-files", "-co", "--exclude-standard", "-z"],
                             capture_output=True, timeout=60, check=True).stdout.split(b"\0")
        names = [f.decode(errors="replace") for f in out if f]
    except (subprocess.SubprocessError, OSError):
        names = []
        for root, dirs, fs in os.walk(folder):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
            names += [os.path.relpath(os.path.join(root, f), folder).replace(os.sep, "/") for f in fs]
    return sorted(n for n in names if n.split("/")[0] != "node_modules"
                  and os.path.isfile(os.path.join(folder, n)) and not os.path.islink(os.path.join(folder, n)))


def project_key(folder):
    """What decides if this project must be tested again: the files that can
    run code (changes.py: manifests, lock files, build scripts, hooks, editor
    and CI settings), and the commits written by someone else. Your own edits
    and commits do not change it: a project you work on is not tested at
    every npm test, but a git pull of a colleague's commits is."""
    import changes
    h = hashlib.sha256()
    for n in project_files(folder):
        if not changes.why(n):
            continue
        h.update(n.encode() + b"\0")
        with open(os.path.join(folder, n), "rb") as f:
            h.update(hashlib.sha256(f.read()).digest())
    try:
        me = subprocess.run(["git", "-C", folder, "config", "user.email"], capture_output=True, text=True, timeout=20).stdout.strip().lower()
        log = subprocess.run(["git", "-C", folder, "log", "-n", "2000", "--format=%H %ae"], capture_output=True, text=True, timeout=60).stdout
        for line in log.splitlines():  # commits by others: arrived with a clone, a pull or a merge
            commit, _, email = line.partition(" ")
            if not me or email.lower() != me:
                h.update(commit.encode())
    except (subprocess.SubprocessError, OSError):
        pass
    return "project:" + os.path.abspath(folder) + ":" + h.hexdigest()


def copy_project(folder):
    """A copy of those files, so the machine installs and builds everything itself."""
    out = tempfile.mkdtemp(prefix="hc-guard-")
    dest = os.path.join(out, os.path.basename(os.path.abspath(folder)) or "project")
    for n in project_files(folder):
        dst = os.path.join(dest, n)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(os.path.join(folder, n), dst)
    if os.path.isdir(os.path.join(folder, ".git")):  # its hooks and settings run with git too: they go into the machine
        shutil.copytree(os.path.join(folder, ".git"), os.path.join(dest, ".git"), symlinks=True, ignore=shutil.ignore_patterns("objects", "lfs"))
    return out, dest


def package_project(specs):
    """A small project whose only dependencies are the packages asked for:
    installing it runs their install scripts, in the machine."""
    out = tempfile.mkdtemp(prefix="hc-npm-")
    dest = os.path.join(out, "new-packages")
    os.makedirs(dest)
    deps = {}
    for s in specs:
        m = re.match(r"^(@[^/@]+/[^@]+|[^@]+)(?:@(.+))?$", s)
        if not m or re.match(r"^(\.|/|~|[A-Za-z]:|file:|git\+|git:|https?:|github:)", s):
            return out, None  # a folder, a file or a git link: tested as it is below
        deps[m.group(1)] = m.group(2) or "latest"
    json.dump({"name": "new-packages", "version": "1.0.0", "private": True, "dependencies": deps}, open(os.path.join(dest, "package.json"), "w"), indent=1)
    json.dump([["npm", n, None if v in ("latest", "*") or not re.fullmatch(r"[\w.+-]+", v) else v] for n, v in deps.items()], open(os.path.join(out, "osv.json"), "w"))
    return out, dest


def remembered(key):
    try:
        v = json.load(open(CACHE)).get(key)
    except (OSError, ValueError):
        return None
    if v and time.time() - v["at"] < KEEP.get(v["verdict"], 0):
        return v
    return None


def remember(key, verdict, what, details=None):
    if verdict not in KEEP:
        return  # SUSPECT and NOT TESTED are asked again each time
    try:
        data = json.load(open(CACHE))
    except (OSError, ValueError):
        data = {}
    data[key] = {"verdict": verdict, "at": int(time.time()), "what": what, **(details or {})}
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    tmp = CACHE + ".tmp"
    json.dump(data, open(tmp, "w"), indent=1)
    os.replace(tmp, CACHE)


def ask(question):
    """Yes only when a person types it. No terminal (a script, a pipe): no."""
    if not sys.stdin.isatty():
        print("No terminal to ask in: npm was not run. Add --hc-force to run it anyway.")
        return False
    try:
        return input(question + " [y/N] ").strip().lower() in ("y", "yes", "o", "oui")
    except EOFError:
        return False


def main(args):
    import vm, honeyclone
    sys.stdout.reconfigure(line_buffering=True)
    force = "--hc-force" in args
    quick = "--hc-quick" in args
    args = [a for a in args if not a.startswith("--hc-")]
    cmd, specs, glob = split(args)
    if cmd not in INSTALL and cmd not in RUNS:
        return 0  # nothing of a stranger runs: straight to npm
    here = os.getcwd()
    if cmd in INSTALL and specs:
        key = "npm:" + " ".join(sorted(specs))
        what = "the package" + ("s " if len(specs) > 1 else " ") + ", ".join(specs)
        tmp, folder = package_project(specs)
        if folder is None:  # npm install ./folder, a tarball or a git link
            target = specs[0]
            folder = target if os.path.isdir(target) else None
            if folder is None:
                shutil.rmtree(tmp, ignore_errors=True)
                print(f"Honeyclone tests npm packages by name and folders; {target} is neither, so it was not tested.")
                return 0 if force or ask("Run npm anyway?") else 1
            shutil.rmtree(tmp, ignore_errors=True)
            key, what = project_key(folder), f"the folder {target}"
            tmp, folder = copy_project(folder)
    elif glob:
        return 0  # npm install -g with no package: nothing new
    else:
        if not os.path.isfile(os.path.join(here, "package.json")):
            return 0  # not a project: npm will say so itself
        key, what = project_key(here), "this project"
        tmp, folder = copy_project(here)
    return judge(key, what, tmp, folder, "npm", cmd, force, quick)


def latest(ecosystem, name):
    """The version npm or pip would install today; "gone" when the registry no
    longer has the package (taken down), "" when it cannot be asked."""
    import urllib.request, urllib.error, urllib.parse
    url = (f"https://registry.npmjs.org/{name.replace('/', '%2F')}/latest" if ecosystem == "npm"
           else f"https://pypi.org/pypi/{urllib.parse.quote(name)}/json")
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "honeyclone"}), timeout=15) as r:
            d = json.loads(r.read(8 << 20))
        v = str(d.get("version") if ecosystem == "npm" else d["info"]["version"])
        return "gone" if v.endswith("-security") else v  # npm's placeholder for a package taken down as malware
    except urllib.error.HTTPError as e:
        return "gone" if e.code == 404 else ""
    except Exception:
        return ""


def known_first(tmp):
    """The packages asked for by name (osv.json beside the test folder), checked
    against known malware BEFORE anything is downloaded: npm and PyPI take
    malware down, so it may not even download any more, but OSV.dev keeps it."""
    import lookout
    try:
        pairs = [tuple(x) for x in json.load(open(os.path.join(tmp, "osv.json")))]
    except (OSError, ValueError, TypeError):
        return None
    # No exact version asked: the version that would be installed, so a library
    # hijacked once (some bad versions on OSV) is not blamed for its clean ones.
    # Gone from the registry altogether: the name alone is checked.
    pairs = [(e, n, v or latest(e, n)) for e, n, v in pairs]
    bad = lookout.osv([(e, n, None if v == "gone" else v) for e, n, v in pairs if v])
    if not bad:
        return None
    facts = ",".join(f"known-malware:{n}@{v or 'any'}:{i}" for _, n, v, i in bad)[:200]
    return {"verdict": "CAUGHT", "facts": facts, "suspect": [], "why": "known malware on OSV.dev, checked before any download", "passes": {}}


def judge(key, what, tmp, folder, tool, cmd, force=False, quick=False):
    """Tests folder (a copy, thrown away after) unless this version was tested
    already, prints the answer and says if the tool may run: 0 yes, 1 no, 2 CAUGHT.
    Shared by every guard: npm here, npx, yarn, pnpm, pip, cargo, go, forge, make (run_guard.py)."""
    import vm, honeyclone
    try:
        old = remembered(key)
        if old:
            when = time.strftime("%Y-%m-%d", time.localtime(old["at"]))
            if old["verdict"] == "NOTHING SEEN":
                print(honeyclone.paint("32", "Honeyclone:") + f" {what} was already tested ({when}): nothing seen. {tool} runs.")
                return 0
            print(honeyclone.paint("1;91", "Honeyclone:") + f" {what} was CAUGHT on {when}. {tool} was not run.")
            return 0 if force else 2
        print(honeyclone.paint("1", "Honeyclone") + f" tests {what} before {tool} {cmd} runs it. Nothing runs on this computer yet.")
        start = time.time()
        r = known_first(tmp) or vm.scan(folder, on_pass=honeyclone.stepper(start), quick=quick, mine=vm.my_system())
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    v = r["verdict"]
    print()
    print(honeyclone.verdict(v, r.get("quick")))
    for s in honeyclone.plain(r.get("facts")):
        print("  -", s)
    if r.get("suspect"):
        print("Signs (not proof):")
        for s in honeyclone.signs(r["suspect"]):
            print(honeyclone.paint("33", "  - " + s))
    if r.get("why"):
        print("Notes:", r["why"])
    print(f"Tested in {round(time.time() - start)} s.")
    if not r.get("quick"):
        remember(key, v, what, {"facts": honeyclone.plain(r.get("facts")), "signs": honeyclone.signs(r.get("suspect") or []), "why": r.get("why") or ""})
    if v == "CAUGHT":
        if not force:
            print("\n" + honeyclone.paint("1;91", f"{tool} was not run.") + f" If you are sure (to study it in a safe place): {tool} {cmd} ... --hc-force")
            return 2
        print("\n" + honeyclone.paint("1;91", f"--hc-force: running {tool} on code that was CAUGHT."))
        return 0
    if v in ("SUSPECT", "NOT TESTED") and not force and not ask(f"\nRun {tool} anyway?"):
        print(f"{tool} was not run.")
        return 1
    return 0


def check(folder, quick=False):
    """For editors (the VS Code extension): test a folder without asking
    anything, print the steps on stderr and the answer as one JSON line on
    stdout. The verdict is kept like the guards keep it, and a folder already
    tested answers at once."""
    import vm, honeyclone
    folder = os.path.abspath(folder)
    key = project_key(folder)
    old = remembered(key)
    if old:
        print(json.dumps({"verdict": old["verdict"], "cached": True, "at": old["at"], "facts": old.get("facts", []), "signs": old.get("signs", []), "why": old.get("why", "")}))
        return 2 if old["verdict"] == "CAUGHT" else 0
    tmp, copy = copy_project(folder)
    start = time.time()
    out = sys.stdout
    sys.stdout = sys.stderr  # the steps go to the editor's log, the answer stays alone on stdout
    try:
        r = vm.scan(copy, on_pass=honeyclone.stepper(start), quick=quick, mine=vm.my_system())
    finally:
        sys.stdout = out
        shutil.rmtree(tmp, ignore_errors=True)
    said = {"facts": honeyclone.plain(r.get("facts")), "signs": honeyclone.signs(r.get("suspect") or []), "why": r.get("why") or ""}
    if not r.get("quick"):
        remember(key, r["verdict"], "the folder " + folder, said)
    print(json.dumps({"verdict": r["verdict"], "cached": False, "seconds": round(time.time() - start), "quick": bool(r.get("quick")), **said}))
    return 2 if r["verdict"] == "CAUGHT" else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
