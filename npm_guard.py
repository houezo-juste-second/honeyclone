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


def project_key(folder):
    """What decides if this project changed: the files git would keep (no
    node_modules, no ignored files), or package.json and the lock files."""
    h = hashlib.sha256()
    try:
        files = subprocess.run(["git", "-C", folder, "ls-files", "-co", "--exclude-standard", "-z"],
                               capture_output=True, timeout=60, check=True).stdout.split(b"\0")
        names = sorted(f.decode(errors="replace") for f in files if f)
    except (subprocess.SubprocessError, OSError):
        names = [n for n in ("package.json", "package-lock.json", "npm-shrinkwrap.json", "yarn.lock", "pnpm-lock.yaml", ".npmrc")]
    for n in names:
        p = os.path.join(folder, n)
        if n.split("/")[0] == "node_modules" or not os.path.isfile(p) or os.path.islink(p):
            continue
        h.update(n.encode() + b"\0")
        with open(p, "rb") as f:
            h.update(hashlib.sha256(f.read()).digest())
    return "project:" + h.hexdigest()


def copy_project(folder):
    """A copy of the project without node_modules and ignored files: what a
    fresh clone would hold, so the machine installs everything itself."""
    out = tempfile.mkdtemp(prefix="hc-npm-")
    dest = os.path.join(out, os.path.basename(os.path.abspath(folder)) or "project")
    try:
        files = subprocess.run(["git", "-C", folder, "ls-files", "-co", "--exclude-standard", "-z"],
                               capture_output=True, timeout=60, check=True).stdout.split(b"\0")
        names = [f.decode(errors="replace") for f in files if f]
    except (subprocess.SubprocessError, OSError):  # not a git project: every file but node_modules and .git
        names = []
        for root, dirs, fs in os.walk(folder):
            dirs[:] = [d for d in dirs if d not in ("node_modules", ".git")]
            names += [os.path.relpath(os.path.join(root, f), folder).replace(os.sep, "/") for f in fs]
    for n in names:
        if n.split("/")[0] == "node_modules":
            continue
        src, dst = os.path.join(folder, n), os.path.join(dest, n)
        if os.path.isfile(src) and not os.path.islink(src):
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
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
    return out, dest


def remembered(key):
    try:
        v = json.load(open(CACHE)).get(key)
    except (OSError, ValueError):
        return None
    if v and time.time() - v["at"] < KEEP.get(v["verdict"], 0):
        return v
    return None


def remember(key, verdict, what):
    if verdict not in KEEP:
        return  # SUSPECT and NOT TESTED are asked again each time
    try:
        data = json.load(open(CACHE))
    except (OSError, ValueError):
        data = {}
    data[key] = {"verdict": verdict, "at": int(time.time()), "what": what}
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
    try:
        old = remembered(key)
        if old:
            when = time.strftime("%Y-%m-%d", time.localtime(old["at"]))
            if old["verdict"] == "NOTHING SEEN":
                print(honeyclone.paint("32", "Honeyclone:") + f" {what} was already tested ({when}): nothing seen. npm runs.")
                return 0
            print(honeyclone.paint("1;91", "Honeyclone:") + f" {what} was CAUGHT on {when}. npm was not run.")
            return 0 if force else 2
        print(honeyclone.paint("1", "Honeyclone") + f" tests {what} before npm {cmd} runs it. Nothing runs on this computer yet.")
        start = time.time()
        r = vm.scan(folder, on_pass=honeyclone.stepper(start), quick=quick, mine=vm.my_system())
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
        remember(key, v, what)
    if v == "CAUGHT":
        if not force:
            print("\n" + honeyclone.paint("1;91", "npm was not run.") + f" If you are sure (to study it in a safe place): npm {cmd} ... --hc-force")
            return 2
        print("\n" + honeyclone.paint("1;91", "--hc-force: running npm on code that was CAUGHT."))
        return 0
    if v in ("SUSPECT", "NOT TESTED") and not force and not ask("\nRun npm anyway?"):
        print("npm was not run.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
