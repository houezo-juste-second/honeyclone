"""AI coding agents, guarded: before an agent runs a shell command that would
run code from strangers (git clone, npm install, pip install, npx, cargo build,
make ...), Honeyclone tests it in the sealed machine.

    CAUGHT              -> the command is refused, with what the code did
    SUSPECT, NOT TESTED -> the agent must ask the person first
    NOTHING SEEN        -> no answer: the agent's own permission rules apply

It never gives a permission the agent did not have: it can only refuse or
make it ask.

Claude Code (PreToolUse hook on Bash), in ~/.claude/settings.json:
    {"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command",
      "command": "python3 /path/to/honeyclone/honeyclone.py agent claude", "timeout": 900}]}]}}
Cursor (beforeShellExecution hook), in ~/.cursor/hooks.json:
    {"version": 1, "hooks": {"beforeShellExecution": [{"command": "python3 /path/to/honeyclone/honeyclone.py agent cursor"}]}}

The hook reads the agent's JSON on stdin and answers on stdout.
"""
import json, os, re, shlex, shutil, sys, time

import npm_guard as g
import run_guard

TOOLS = {"npm", "npx", "yarn", "pnpm", "pip", "pip3", "uv", "uvx", "cargo", "go", "forge", "make"}


def pieces(command):
    """A shell line -> the simple commands in it, as lists of words
    (cd, &&, ;, || and | are followed; the folder each one runs in is kept)."""
    out, here = [], None
    for part in re.split(r"&&|\|\||;|\||\n", command):
        try:
            words = shlex.split(part)
        except ValueError:
            continue
        while words and re.match(r"^[A-Z_][A-Z0-9_]*=", words[0]):  # FOO=bar npm install
            words = words[1:]
        if not words:
            continue
        if words[0] == "cd" and len(words) > 1:
            here = words[1]
            continue
        if words[0] in ("sudo", "exec", "time", "nohup") and len(words) > 1:
            words = words[1:]
        if words[0] in ("python", "python3") and words[1:3] == ["-m", "pip"]:
            words = ["pip"] + words[3:]
        out.append((os.path.basename(words[0]), words[1:], here))
    return out


def npm_plan(args, here):
    """The npm commands that run code, as npm_guard.py chooses them."""
    cmd, specs, glob = g.split(args)
    if cmd not in g.INSTALL and cmd not in g.RUNS:
        return None
    if cmd in g.INSTALL and specs:
        tmp, folder = g.package_project(specs)
        if folder is None:
            return f"unknown:{specs[0]}"
        return "npm:" + " ".join(sorted(specs)), "the package" + ("s " if len(specs) > 1 else " ") + ", ".join(specs), tmp, folder, cmd
    if glob or not os.path.isfile(os.path.join(here, "package.json")):
        return None
    tmp, folder = g.copy_project(here)
    return g.project_key(here), "this project", tmp, folder, cmd


def clone_plan(args):
    """git clone <link>: the project behind the link, before it lands."""
    import clone_guard
    try:
        link, _, branch, _ = clone_guard.parse([a for a in args])
    except SystemExit:
        return None
    if not re.match(r"(https://|git@)", link):
        return None
    return "clone:" + link + ("#" + branch if branch else ""), f"the repository {link}", None, link + ("#" + branch if branch else ""), "clone"


def verdict(plan, here=None):
    """Test (or remember) one plan quietly: steps on stderr, the result back."""
    import vm, honeyclone
    key, what, tmp, folder, _ = plan
    old = g.remembered(key)
    if old:
        return {"verdict": old["verdict"], "what": what, "facts": old.get("facts", []), "signs": old.get("signs", []), "why": old.get("why", "")}
    import light
    if light.needed():  # no sealed machine here: known malware, circle alerts, the code read (nothing kept: it is no test)
        out = sys.stdout
        sys.stdout = sys.stderr
        try:
            code = light.run_plan(plan, here or os.getcwd())
        finally:
            sys.stdout = out
        v = {2: "CAUGHT", 1: "SUSPECT"}.get(code, "NOTHING FOUND")
        return {"verdict": v, "what": what, "facts": light.LAST["found"], "signs": light.LAST["signs"],
                "why": "light mode: the code was not run"}
    out = sys.stdout
    sys.stdout = sys.stderr  # the steps go to the agent's log, never into its answer
    try:
        r = (g.known_first(tmp) if tmp else None) or vm.scan(folder, on_pass=honeyclone.stepper(time.time()), mine=vm.my_system())
    finally:
        sys.stdout = out
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)
    said = {"facts": honeyclone.plain(r.get("facts")), "signs": honeyclone.signs(r.get("suspect") or []), "why": r.get("why") or ""}
    g.remember(key, r["verdict"], what, said)
    return {"verdict": r["verdict"], "what": what, **said}


def decide(command, cwd):
    """A shell line -> (None | "ask" | "deny", the reason in words)."""
    worst, reasons = None, []
    for tool, args, sub in pieces(command):
        here = os.path.abspath(os.path.join(cwd, sub)) if sub else cwd
        if tool == "git" and args[:1] == ["clone"]:
            p = clone_plan(args[1:])
        elif tool == "git" and args[:1] in (["pull"], ["merge"]):
            import light, pull_guard
            if light.needed():
                continue  # what arrives can only be tested in the sealed machine
            p = pull_guard.plan(args[0], args[1:], here)
        elif tool == "npm":
            p = npm_plan(args, here)
        elif tool in TOOLS:
            p = run_guard.plan(tool, args, here)
        else:
            continue
        if p is None:
            continue
        if isinstance(p, str):
            worst = worst or "ask"
            reasons.append(f"Honeyclone could not test {p.split(':', 1)[1]} before `{tool}` runs it: ask the person first.")
            continue
        r = verdict(p, here)
        v = r["verdict"]
        if v == "CAUGHT":
            worst = "deny"
            did = "; ".join(r["facts"][:4])
            where = "in light mode (no sealed machine here)" if r.get("why") == "light mode: the code was not run" else "in its sealed machine"
            reasons.append(f"Honeyclone CAUGHT {r['what']} {where}{' (' + did + ')' if did else ''}. Do not run `{tool}` on it, and do not open or install it on this computer. Tell the person.")
        elif v in ("SUSPECT", "NOT TESTED"):
            worst = worst if worst == "deny" else "ask"
            why = "; ".join(r["signs"][:3]) or r["why"] or "it could not run in the sealed machine"
            reasons.append(f"Honeyclone: {v} for {r['what']} ({why}). The person decides before `{tool}` runs it.")
    return worst, " ".join(reasons)


def main(kind):
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return 0  # not something we understand: say nothing, block nothing
    if kind == "claude":
        if data.get("tool_name") != "Bash":
            return 0
        command, cwd = (data.get("tool_input") or {}).get("command", ""), data.get("cwd") or os.getcwd()
    else:  # cursor
        command, cwd = data.get("command", ""), data.get("cwd") or (data.get("workspace_roots") or [os.getcwd()])[0]
    if os.name != "nt" and re.match(r"^[A-Za-z]:[\\/]", cwd or ""):  # an agent on Windows, Honeyclone in WSL: C:\\x -> /mnt/c/x
        import subprocess
        cwd = subprocess.run(["wslpath", "-a", cwd], capture_output=True, text=True).stdout.strip() or cwd
    decision, reason = decide(command, cwd)
    if kind == "claude":
        if decision:
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": decision,
                                                     "permissionDecisionReason": reason}}))
        return 0
    print(json.dumps({"permission": decision or "allow", **({"userMessage": reason, "agentMessage": reason} if decision else {})}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "claude"))
