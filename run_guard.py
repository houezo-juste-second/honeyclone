"""The other tools, tested first: npx, yarn, pnpm, pip, cargo, go, forge, make.
Each command that runs code of a project or of new packages is checked in the
sealed machine before the tool runs it (npm has its own file: npm_guard.py).

  npx <pkg> / yarn dlx / pnpm dlx  -> the package is installed AND its program run, in the machine
  yarn, pnpm (install, add, test, start, run ...)  -> like npm
  pip install <pkg> / -r / -e / .  -> the packages, or this project (setup.py runs at install)
  uv pip install, uv add, uvx <pkg> -> as with pip; uv sync, run, build -> this project
  cargo build, check, test, run, bench           -> this project (build.rs and macros run at build)
  cargo install <crate>                           -> the crate, built in the machine
  go test, run, generate                          -> this project (go build alone runs nothing)
  forge build, test, script, coverage             -> this project (ffi can run programs)
  make                                            -> this project (a Makefile runs any command)

    honeyclone guard <tool> <arguments> [--hc-force] [--hc-quick]
    exit 0: run the tool; 1: do not; 2: CAUGHT. The shell function runs the real tool.
"""
import json, os, re, shutil, sys, tempfile

import npm_guard as g

YARN_INSTALL = {"install", "add", "up", "upgrade", "upgrade-interactive", "import"}
YARN_RUNS = {"test", "start", "run", "exec", "node"}
PNPM_INSTALL = {"install", "i", "add", "update", "up", "upgrade", "rebuild", "rb", "import", "fetch"}
PNPM_RUNS = {"test", "t", "tst", "start", "run", "run-script", "exec"}
CARGO = {"build", "b", "check", "c", "test", "t", "run", "r", "bench", "doc", "clippy", "install", "fix"}
GO = {"test", "run", "generate"}
FORGE = {"build", "b", "compile", "test", "t", "script", "coverage", "snapshot"}
PIP_WITH_VALUE = {"-r", "--requirement", "-c", "--constraint", "-e", "--editable", "-t", "--target", "-i", "--index-url",
                  "--extra-index-url", "-f", "--find-links", "--prefix", "--root", "--platform", "--python-version", "--src"}
WITH_VALUE = {"--cwd", "--filter", "-F", "-C", "--dir", "--registry", "-p", "--package", "--manifest-path", "--target-dir",
              "--features", "--bin", "--example", "--test", "--root", "--version", "--git", "--branch", "--tag", "--rev",
              "-f", "--file", "--prefix"}


def positional(args, with_value=WITH_VALUE):
    out, i = [], 0
    while i < len(args):
        a = args[i]
        if a == "--":
            out += args[i + 1:]
            break
        if a in with_value:
            i += 2
            continue
        if not a.startswith("-"):
            out.append(a)
        i += 1
    return out


def program_project(spec, folder_name="new-program"):
    """npx, yarn dlx, pnpm dlx: a small project that installs the package and
    runs its program (with --help), so what the program does is seen too."""
    tmp, dest = g.package_project([spec])
    if dest is None:
        return tmp, None
    p = json.load(open(os.path.join(dest, "package.json")))
    name = list(p["dependencies"])[0]
    p["scripts"] = {"test": f"npm exec --offline --yes -- {name} --help"}
    json.dump(p, open(os.path.join(dest, "package.json"), "w"), indent=1)
    return tmp, dest


def python_project(specs):
    """pip install <packages>: a small project that needs only them."""
    tmp = tempfile.mkdtemp(prefix="hc-guard-")
    dest = os.path.join(tmp, "new-packages")
    os.makedirs(dest)
    open(os.path.join(dest, "requirements.txt"), "w").write("\n".join(specs) + "\n")
    pairs = []
    for s in specs:
        m = re.match(r"^([A-Za-z0-9._-]+)(?:\[[^\]]*\])?\s*(?:==\s*([\w.+-]+))?", s)
        if m:
            pairs.append(["PyPI", m.group(1), m.group(2)])
    json.dump(pairs, open(os.path.join(tmp, "osv.json"), "w"))  # checked against known malware before any download
    return tmp, dest


def crate_project(name, version=None):
    """cargo install <crate>: a small program that depends on it, with its
    Cargo.lock made here by cargo generate-lockfile, which only lists versions
    (no build script or macro of the crate runs on this computer). The machine
    then builds it, and its build.rs and macros run there."""
    import shutil as sh, subprocess
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", name) or (version and not re.fullmatch(r"[\w.+^~=<>*, -]{1,40}", version)):
        return None, None
    cargo = sh.which("cargo") or os.path.expanduser("~/.cargo/bin/cargo")
    tmp = tempfile.mkdtemp(prefix="hc-guard-")
    dest = os.path.join(tmp, "crate-" + name)
    os.makedirs(os.path.join(dest, "src"))
    open(os.path.join(dest, "Cargo.toml"), "w").write(
        f'[package]\nname = "hc-install"\nversion = "0.1.0"\nedition = "2021"\n\n[dependencies]\n{name} = "{version or "*"}"\n')
    open(os.path.join(dest, "src", "main.rs"), "w").write("fn main() {}\n")
    try:
        subprocess.run([cargo, "generate-lockfile", "--quiet"], cwd=dest, check=True, capture_output=True, timeout=180)
    except (OSError, subprocess.SubprocessError):
        sh.rmtree(tmp, ignore_errors=True)
        return None, None
    return tmp, dest


def repo_plan(link, ref=None, cmd="install"):
    """A git link given to pip, uv or cargo (git+https://host/name/project@ref,
    cargo install --git URL): the repository behind it is tested, as git clone does."""
    link = re.sub(r"^git\+", "", link)
    link, _, frag = link.partition("#")  # pip's #egg=... or #subdirectory=...: not a branch
    if not ref and re.match(r"^https://", link) and link.count("@") == 1:
        link, _, ref = link.rpartition("@")  # git+https://host/x/y@v1.2
    if not re.match(r"^(https://|git@)", link):
        return None
    tmp = tempfile.mkdtemp(prefix="hc-guard-")  # nothing in it: the code is fetched from the link
    source = link + ("#" + ref if ref else "")
    return "clone:" + source, f"the repository {link}" + (f" ({ref})" if ref else ""), tmp, source, cmd


def this_project(here, marks):
    """The project in this folder, if it has one of the files the tool reads."""
    if not any(os.path.exists(os.path.join(here, m)) for m in marks):
        return None
    tmp, folder = g.copy_project(here)
    return g.project_key(here), "this project", tmp, folder


def plan(tool, args, here):
    """-> None (straight to the tool), "unknown:<what>" (could not be tested),
    or (cache key, what, temporary folder, folder to test, the command word)."""
    pos = positional(args)
    cmd = pos[0] if pos else ""
    if tool == "npx" or (tool in ("yarn", "pnpm") and cmd == "dlx"):
        rest = [a for a in args if a not in ("-y", "--yes", "--no", "-q", "--quiet")]
        pkg_args = positional(rest)
        if tool != "npx":
            pkg_args = pkg_args[1:]
        pkg = next((a.split("=", 1)[1] for a in args if a.startswith("--package=")), None) or (pkg_args[0] if pkg_args else "")
        if not pkg:
            return None
        if os.path.isfile(os.path.join(here, "node_modules", ".bin", pkg)):
            return None  # a program this project already installed (tested at its npm install)
        tmp, folder = program_project(pkg)
        if folder is None:
            return f"unknown:{pkg}"
        return "npx:" + pkg, f"the package {pkg} and its program", tmp, folder, "dlx" if tool != "npx" else pkg
    if tool in ("yarn", "pnpm"):
        install, runs = (YARN_INSTALL, YARN_RUNS) if tool == "yarn" else (PNPM_INSTALL, PNPM_RUNS)
        if cmd == "add" or (tool == "pnpm" and cmd in ("i", "install") and len(pos) > 1):  # new packages
            specs = pos[1:]
            if specs:
                tmp, folder = g.package_project(specs)
                if folder is None:
                    return f"unknown:{' '.join(specs)}"
                return "npm:" + " ".join(sorted(specs)), "the package" + ("s " if len(specs) > 1 else " ") + ", ".join(specs), tmp, folder, cmd
        if cmd in install or cmd in runs or cmd == "" or (tool == "yarn" and cmd not in ("info", "why", "list", "config", "cache", "login", "logout", "version", "help", "init", "remove", "outdated", "audit")):
            t = this_project(here, ("package.json",))
            return t + (cmd or "install",) if t else None
        return None
    if tool in ("pip", "pip3"):
        if cmd != "install":
            return None
        reqs = [args[i + 1] for i, a in enumerate(args[:-1]) if a in ("-r", "--requirement")]
        edit = [args[i + 1] for i, a in enumerate(args[:-1]) if a in ("-e", "--editable")]
        specs = positional(args[1:] if args[:1] == ["install"] else args, PIP_WITH_VALUE)
        specs = [s for s in specs if s != "install"]
        local = [s for s in specs + edit if s in (".", "..") or os.path.isdir(os.path.join(here, s)) or re.match(r"^(\.|/|~)", s)]
        if reqs or local:  # a requirements file or a folder: the project around it
            folder = os.path.abspath(os.path.join(here, local[0])) if local else os.path.dirname(os.path.abspath(os.path.join(here, reqs[0])))
            tmp, copy = g.copy_project(folder)
            return g.project_key(folder), "this project" if folder == here else f"the folder {folder}", tmp, copy, "install"
        links = [s for s in specs if re.match(r"^git\+", s)]
        if links:  # a git link: the repository is tested (the other names come with it if any)
            return repo_plan(links[0]) or f"unknown:{links[0]}"
        names = [s for s in specs if not re.match(r"^(git\+|https?:|file:)", s)]
        if not names:
            return f"unknown:{' '.join(specs)}" if specs else None
        tmp, folder = python_project(names)
        return "pip:" + " ".join(sorted(names)), "the Python package" + ("s " if len(names) > 1 else " ") + ", ".join(names), tmp, folder, "install"
    if tool == "uvx" or (tool == "uv" and cmd == "tool" and len(pos) > 2 and pos[1] in ("run", "install")):
        pkg = pos[0] if tool == "uvx" else pos[2]
        if not pkg or re.match(r"^(git\+|https?:|file:|\.|/)", pkg):
            return f"unknown:{pkg}" if pkg else None
        tmp, folder = python_project([pkg])
        return "pip:" + pkg, f"the Python package {pkg}", tmp, folder, "run"
    if tool == "uv":
        if cmd == "pip" and pos[1:2] == ["install"]:
            return plan("pip", args[args.index("pip") + 1:], here)
        if cmd == "add":
            specs = [a for a in pos[1:] if not re.match(r"^(git\+|https?:|file:|\.|/)", a)]
            if specs:
                tmp, folder = python_project(specs)
                return "pip:" + " ".join(sorted(specs)), "the Python package" + ("s " if len(specs) > 1 else " ") + ", ".join(specs), tmp, folder, "add"
            links = [a for a in pos[1:] if re.match(r"^git\+", a)]
            if links:
                return repo_plan(links[0], cmd="add") or f"unknown:{links[0]}"
            return f"unknown:{' '.join(pos[1:])}" if pos[1:] else None  # a file or a folder link: cannot be tested, ask
        if cmd in ("sync", "run", "build"):
            t = this_project(here, ("pyproject.toml", "uv.lock", "requirements.txt", "setup.py"))
            return t + (cmd,) if t else None
        return None
    marks, words = {"cargo": (("Cargo.toml",), CARGO), "go": (("go.mod",), GO), "forge": (("foundry.toml",), FORGE),
                    "make": (("Makefile", "makefile", "GNUmakefile"), None)}.get(tool, ((), set()))
    if tool == "cargo" and cmd == "install" and "--git" in args:
        url = args[args.index("--git") + 1] if args.index("--git") + 1 < len(args) else ""
        ref = next((args[i + 1] for i, a in enumerate(args[:-1]) if a in ("--branch", "--tag", "--rev")), None)
        return repo_plan(url, ref) or f"unknown:{url}"
    if tool == "cargo" and cmd == "install" and len(pos) > 1 and "--path" not in args:
        version = next((args[i + 1] for i, a in enumerate(args[:-1]) if a == "--version"), None)
        name, _, at = pos[1].partition("@")
        tmp, folder = crate_project(name, version or at or None)
        if folder is None:
            return f"unknown:the crate {pos[1]} (its versions could not be listed)"
        return f"crate:{name}@{version or at or 'latest'}", f"the crate {name}", tmp, folder, "install"
    if words is not None and cmd not in words:
        return None
    t = this_project(here, marks)
    return t + (cmd or tool,) if t else None


def main(tool, args):
    sys.stdout.reconfigure(line_buffering=True)
    force = "--hc-force" in args
    quick = "--hc-quick" in args
    args = [a for a in args if not a.startswith("--hc-")]
    p = plan(tool, args, os.getcwd())
    if p is None:
        return 0
    if isinstance(p, str):
        print(f"Honeyclone could not test {p.split(':', 1)[1]} (a link, a file or a source it does not read yet).")
        return 0 if force or g.ask(f"Run {tool} anyway?") else 1
    key, what, tmp, folder, cmd = p
    return g.judge(key, what, tmp, folder, tool, cmd, force, quick)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2:]))
