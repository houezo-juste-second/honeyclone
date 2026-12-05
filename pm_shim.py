#!/usr/bin/python3
"""yarn and pnpm inside the machine. The packages are already in place and
there is no network, so: "install" does nothing, and running a script goes
through npm, the same way for every version of yarn (1 to 4) and pnpm.
    yarn | yarn install | pnpm i            -> nothing to do
    yarn build | yarn run build | pnpm build -> npm run build
    yarn --cwd client build | pnpm -C client build
    yarn workspace web build | pnpm --filter web build | pnpm -r build
    yarn some-tool args | pnpm exec x | yarn dlx x -> the tool from node_modules/.bin
"""
import glob, json, os, sys

tool = os.path.basename(sys.argv[0])
args = sys.argv[1:]
cwd, filters, recursive = os.getcwd(), [], False
SILENT = {"-s", "--silent", "--frozen-lockfile", "--immutable", "--prefer-offline", "--offline", "--no-lockfile", "--pure-lockfile", "--ignore-engines",
          "--non-interactive", "--loglevel", "--if-present", "--stream", "--parallel", "--color", "--no-color", "-w", "--workspace-root", "--verbose"}


def load(path):
    try:
        x = json.load(open(path))
        return x if isinstance(x, dict) else {}
    except (OSError, ValueError):
        return {}


def top(d):
    """The project's top folder: the highest one with a package.json."""
    best = d
    while d != "/" and not d.endswith("/home"):
        if os.path.exists(d + "/package.json"):
            best = d
        d = os.path.dirname(d)
    return best


def workspaces():
    root = top(cwd)
    pats = load(root + "/package.json").get("workspaces") or []
    if isinstance(pats, dict):
        pats = pats.get("packages") or []
    try:
        for line in open(root + "/pnpm-workspace.yaml"):
            line = line.strip()
            if line.startswith("- "):
                pats.append(line[2:].strip("'\" "))
    except OSError:
        pass
    found = []
    for p in pats:
        if isinstance(p, str) and not p.startswith("!"):
            found += [d for d in glob.glob(os.path.join(root, p)) if os.path.exists(d + "/package.json")]
    return sorted(set(found))


def match(folder, name):
    n = load(folder + "/package.json").get("name", "")
    return name in (n, os.path.basename(folder)) or (name.endswith("*") and n.startswith(name[:-1]))


i = 0
rest = []
while i < len(args):
    a = args[i]
    if a in ("--cwd", "-C", "--dir", "--prefix") and i + 1 < len(args):
        cwd = os.path.join(cwd, args[i + 1]); i += 2; continue
    if a.startswith(("--cwd=", "--dir=", "--prefix=")):
        cwd = os.path.join(cwd, a.split("=", 1)[1]); i += 1; continue
    if a in ("--filter", "-F") and i + 1 < len(args):
        filters.append(args[i + 1]); i += 2; continue
    if a.startswith("--filter="):
        filters.append(a.split("=", 1)[1]); i += 1; continue
    if a in ("-r", "--recursive"):
        recursive = True; i += 1; continue
    if a in SILENT and not rest:
        i += 2 if a == "--loglevel" else 1; continue
    rest = args[i:]
    break

if rest[:1] == ["workspace"] and len(rest) >= 3:
    filters, rest = [rest[1]], rest[2:]
elif rest[:2] == ["workspaces", "foreach"] or rest[:2] == ["workspaces", "run"]:
    recursive, rest = True, [x for x in rest[2:] if not x.startswith("-")]
    rest = rest if rest[:1] == ["run"] else ["run"] + rest

cmd = rest[0] if rest else "install"
if cmd in ("install", "i", "add", "ci", "rebuild", "link", "unlink", "remove", "up", "upgrade", "import", "fetch", "prune", "dedupe", "set", "config", "cache", "plugin", "setup", "--version", "-v", "version", "help"):
    if cmd in ("--version", "-v"):
        print("1.22.22" if tool == "yarn" else "9.15.0")
    sys.exit(0)  # the packages are already in place
if cmd == "run":
    rest = rest[1:]
elif cmd in ("exec", "dlx", "x", "node"):
    rest = rest[1:] if cmd != "node" else rest

folders = [cwd]
if filters:
    folders = [w for w in workspaces() if any(match(w, f) for f in filters)]
elif recursive:
    folders = workspaces()
if not rest:
    sys.exit(0)
code = 0
for folder in folders:
    scripts = load(folder + "/package.json").get("scripts") or {}
    if cmd not in ("exec", "dlx", "x", "node") and rest[0] in scripts:
        argv = ["npm", "run", rest[0]] + (["--"] + rest[1:] if rest[1:] else [])
    elif recursive or filters:
        continue  # pnpm -r skips folders without that script
    else:
        argv = rest  # a tool: found in node_modules/.bin through PATH
    env = dict(os.environ)
    bins = []
    d = folder
    while d != "/":
        bins.append(d + "/node_modules/.bin")
        d = os.path.dirname(d)
    env["PATH"] = ":".join(bins) + ":" + env.get("PATH", "")
    pid = os.fork()
    if pid == 0:
        os.chdir(folder)
        try:
            os.execvpe(argv[0], argv, env)
        except OSError:
            sys.stderr.write(f"{tool}: {argv[0]}: not found\n")
            os._exit(127)
    code = os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]) or code
sys.exit(code)
