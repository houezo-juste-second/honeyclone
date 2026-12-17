"""Light mode: for a computer that cannot run the sealed machine (Windows
without WSL, a Mac for now). Nothing of the code runs: it is only read.

  1. its dependencies (package-lock.json, npm-shrinkwrap.json, requirements*.txt,
     uv.lock, poetry.lock) and named packages against known malware (OSV.dev);
  2. its exact version against the alerts of the circles you trust (HC_CIRCLES);
  3. the code read for signs (the same rules as the machine's reading step).

    honeyclone light <folder | git link | npm:<package> | pypi:<package>>

Answers: CAUGHT (known malware or a circle's alert), SUSPECT (signs when reading),
or NOTHING FOUND, which only means nothing was found by reading: the code was
not run. Exit codes: 2 CAUGHT, 1 SUSPECT, 0 otherwise.
"""
import json, os, re, shutil, subprocess, sys, tarfile, tempfile, time

SKIP = {"node_modules", ".git", ".venv", "venv", "target", "__pycache__", "dist", "build"}


def lock_packages(folder):
    """(ecosystem, name, version) from the lock files a project carries."""
    out = []
    for lock in ("package-lock.json", "npm-shrinkwrap.json"):
        p = os.path.join(folder, lock)
        if os.path.isfile(p):
            try:
                for where, info in (json.load(open(p, encoding="utf-8")).get("packages") or {}).items():
                    if "node_modules/" in where and isinstance(info, dict) and info.get("version") and not info.get("link"):
                        out.append(("npm", where.rsplit("node_modules/", 1)[-1], str(info["version"])))
            except (OSError, ValueError):
                pass
    y = os.path.join(folder, "yarn.lock")
    if os.path.isfile(y):  # yarn v1 ("name@range":) and berry ("name@npm:range":), then a version line
        name = None
        for line in open(y, encoding="utf-8", errors="replace"):
            if line and not line[0].isspace() and line.rstrip().endswith(":"):
                first = line.strip().rstrip(":").split(",")[0].strip().strip('"')
                name = first[: first.index("@", 1)] if "@" in first[1:] else None
            elif name and line.strip().startswith("version"):
                v = line.split(None, 1)[1].strip().strip('"') if len(line.split()) > 1 else ""
                if v:
                    out.append(("npm", name, v))
                name = None
    p = os.path.join(folder, "pnpm-lock.yaml")
    if os.path.isfile(p):  # keys like  /name@1.2.3:  or  name@1.2.3:  or  '@scope/name@1.2.3':
        for line in open(p, encoding="utf-8", errors="replace"):
            m = re.match(r"^\s{2}'?/?((?:@[^/@\s]+/)?[^@/\s']+)[@/](\d[^:('\s]*)", line)
            if m:
                out.append(("npm", m.group(1), m.group(2)))
    for root, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if d not in SKIP]
        for f in files:
            if re.fullmatch(r"requirements[^/]*\.txt", f):
                for line in open(os.path.join(root, f), encoding="utf-8", errors="replace"):
                    m = re.match(r"^\s*([A-Za-z0-9._-]+)(?:\[[^\]]*\])?\s*==\s*([\w.+-]+)", line)
                    if m:
                        out.append(("PyPI", m.group(1), m.group(2)))
            elif f in ("uv.lock", "poetry.lock"):
                try:
                    import tomllib
                    for pkg in tomllib.loads(open(os.path.join(root, f), encoding="utf-8").read()).get("package", []):
                        if pkg.get("name") and pkg.get("version"):
                            out.append(("PyPI", pkg["name"], str(pkg["version"])))
                except Exception:
                    pass
    return list(dict.fromkeys(out))


def pack(folder):
    """The project as a tar, for the reading step (no installed packages, no .git)."""
    fd, tar = tempfile.mkstemp(suffix=".tar")
    os.close(fd)
    with tarfile.open(tar, "w") as t:
        t.add(folder, arcname=".", filter=lambda i: None if set(i.name.split("/")) & SKIP else i)
    return tar


def check_folder(folder, label):
    found, signs, start = look(folder)
    return answer(label, found, signs, start)


def check_json(folder):
    """For editors without the sealed machine: the answer as one JSON line."""
    found, signs, start = look(os.path.abspath(folder))
    v = "CAUGHT" if found else "SUSPECT" if signs else "NOTHING FOUND"
    print(json.dumps({"verdict": v, "cached": False, "light": True, "seconds": round(time.time() - start), "facts": found, "signs": signs,
                      "why": "light mode: known malware, circle alerts and the code read; the code was not run"}))
    return {"CAUGHT": 2, "SUSPECT": 1}.get(v, 0)


def look(folder):
    import lookout, fetch
    start = time.time()
    found, signs = [], []
    bad = lookout.osv([(e, n, v) for e, n, v in lock_packages(folder)])
    found += [f"depends on {n}@{v}, known malware ({i} on osv.dev)" for _, n, v, i in bad]
    tar = pack(folder)
    try:
        tree = fetch.from_folder(folder, tar + ".fp").get("tree")  # the same fingerprint as the witnesses'
    except Exception:
        tree = ""
    old = lookout.known(tree) if tree else None
    if old:
        found.append(f"witnesses of a circle you trust have an {old['state']} about this exact version (circle {old['circle']})")
    try:
        import honeyclone
        signs = honeyclone.signs(lookout.read(tar))
    finally:
        for f in (tar, tar + ".fp"):
            if os.path.exists(f):
                os.remove(f)
    return found, signs, start


def check_package(eco, name):
    import lookout, npm_guard
    start = time.time()
    v = npm_guard.latest(eco, name.split("@")[0] if eco == "PyPI" else name)
    bad = lookout.osv([(eco, name, None if v in ("gone", "") else v)])
    found = [f"{n}{'@' + v if v and v != 'gone' else ''} is known malware ({i} on osv.dev)" for _, n, _, i in bad]
    if v == "gone" and not found:
        found.append(f"{name} was taken down by the registry")
    return answer(f"the package {name}", found, [], start, read=False)


def answer(label, found, signs, start, read=True):
    import honeyclone
    v = "CAUGHT" if found else "SUSPECT" if signs else "NOTHING FOUND"
    LAST.update(found=list(found), signs=list(signs))
    word = honeyclone.paint({"CAUGHT": "1;97;41", "SUSPECT": "1;30;43"}.get(v, "1;30;42"), f" {v} ")
    say = {"CAUGHT": "do not install, build or open it.",
           "SUSPECT": "reading it found signs of danger: do not open it before you read them.",
           "NOTHING FOUND": ("nothing found by reading it." if read else "not known as malware (osv.dev).")
                            + " Light mode: the code was NOT run, so this is no test of what it does."}[v]
    print(f"\n{word} {label}: {say}")
    for f in found:
        print("  - " + f)
    if signs:
        print("Signs (not proof):")
        for s in signs:
            print(honeyclone.paint("33", "  - " + s))
    print(f"Checked in {round(time.time() - start)} s (light mode: known malware, circle alerts, reading; no sealed machine here).")
    return {"CAUGHT": 2, "SUSPECT": 1}.get(v, 0)


def main(target):
    if target.startswith("npm:"):
        return check_package("npm", target[4:])
    if target.startswith("pypi:"):
        return check_package("PyPI", target[5:])
    if re.match(r"(https://|git@)", target):
        tmp = tempfile.mkdtemp(prefix="hc-light-")
        try:
            # files only: git runs nothing of the repository when it clones (no hooks come with it)
            r = subprocess.run(["git", "clone", "--depth", "1", "--quiet", target, os.path.join(tmp, "repo")], capture_output=True, text=True, timeout=600)
            if r.returncode:
                print("Could not download " + target + ": " + r.stderr.strip()[:200])
                return 0
            return check_folder(os.path.join(tmp, "repo"), target)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    if os.path.isdir(target):
        return check_folder(target, "the folder " + target)
    print("Give a folder, a git link (https://...), npm:<package> or pypi:<package>.")
    return 0


def guard(tool, args):
    """The guards' choice of what a command would run (the same rules as with
    the sealed machine), then the light check on it. For PowerShell without WSL:
    exit 0 the tool may run, 1 signs (the shell asks), 2 CAUGHT."""
    import agent_guard, run_guard, npm_guard
    here = os.getcwd()
    args = [a for a in args if not a.startswith("--hc-")]
    if tool == "git" and args[:1] == ["clone"]:
        p = agent_guard.clone_plan(args[1:])
    elif tool == "git":
        return 0  # pull and merge need the machine to test what arrives: in light mode they go on
    elif tool == "npm":
        p = agent_guard.npm_plan(args, here)
    else:
        p = run_guard.plan(tool, args, here)
    if p is None:
        return 0
    if isinstance(p, str):
        print("Honeyclone (light mode) could not check " + p.split(":", 1)[1] + ".")
        return 1
    return run_plan(p, here)


def needed():
    """No sealed machine here: native Windows, or HONEYCLONE_LIGHT=1."""
    return os.name == "nt" or os.environ.get("HONEYCLONE_LIGHT") == "1"


def run_plan(p, here):
    """The light check of one guard plan. Exit code as guard(); LAST keeps what was found."""
    key, _, tmp, folder, _ = p
    try:
        kind, _, rest = key.partition(":")
        if kind in ("npm", "npx", "pip"):
            eco = "PyPI" if kind == "pip" else "npm"
            names = [re.split(r"[=<>~!\[ ]", x)[0] if eco == "PyPI" else x for x in rest.split()]
            codes, found = [], []
            for n in names:
                codes.append(check_package(eco, n))
                found += LAST["found"]
            LAST["found"] = found
            return max(codes) if codes else 0
        if kind == "clone":
            return main(rest.split("#")[0])
        return check_folder(here, "this project")
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)


LAST = {"found": [], "signs": []}


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
