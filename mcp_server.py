"""An MCP server for AI agents (Claude Desktop, Claude Code, Cursor, Windsurf...):
one tool, honeyclone_test, that tests a repository, a folder or a package in
the sealed machine and answers in plain words. An agent calls it before it
clones, installs or runs code it got from someone else.

    {"mcpServers": {"honeyclone": {"command": "python3", "args": ["/path/to/honeyclone/honeyclone.py", "mcp"]}}}

Standard input and output carry JSON-RPC, one message per line (MCP stdio).
Nothing else is printed on standard output: the test's steps go to stderr.
"""
import json, os, re, sys

TOOL = {
    "name": "honeyclone_test",
    "description": ("Test code from someone else in Honeyclone's sealed machine (no network card, fake secrets) BEFORE you clone, "
                    "install, build or run it. target: a git link (https://github.com/name/project), a folder path, "
                    "npm:<package> or pypi:<package>. Answers CAUGHT (do not use it, tell the person), SUSPECT or NOT TESTED "
                    "(ask the person), or NOTHING SEEN (not a promise of safety). Takes about a minute."),
    "inputSchema": {"type": "object", "properties": {"target": {"type": "string", "description": "git link, folder path, npm:<package> or pypi:<package>"}},
                    "required": ["target"]},
}
ADVICE = {"CAUGHT": "Do not clone, install, build or open it on this computer. Tell the person what it did.",
          "SUSPECT": "No theft was seen, but it does things installed code has no reason to do. Ask the person before you go on.",
          "NOT TESTED": "It could not run in the sealed machine, so nothing is said about it. Ask the person before you go on.",
          "NOTHING SEEN": "Nothing bad was seen in any pass. This is not a promise that it is safe.",
          "NOTHING FOUND": "Light mode (no sealed machine here): no known malware, no circle alert, no sign when reading. The code was NOT run, so this is no test of what it does."}


def plan(target):
    import npm_guard as g, run_guard, agent_guard
    t = target.strip()
    if t.startswith("npm:"):
        tmp, folder = g.package_project([t[4:]])
        return None if folder is None else ("npm:" + t[4:], f"the npm package {t[4:]}", tmp, folder, "install")
    if t.startswith("pypi:"):
        tmp, folder = run_guard.python_project([t[5:]])
        return "pip:" + t[5:], f"the Python package {t[5:]}", tmp, folder, "install"
    if re.match(r"(https://|git@)", t):
        return agent_guard.clone_plan([t])
    if os.path.isdir(t):
        tmp, folder = g.copy_project(t)
        return g.project_key(t), f"the folder {t}", tmp, folder, "check"
    return None


def call(target):
    import agent_guard
    p = plan(target)
    if p is None:
        return f"Honeyclone cannot test {target!r}: give a git link (https://...), a folder that exists, npm:<package> or pypi:<package>.", True
    r = agent_guard.verdict(p, os.path.abspath(target.strip()) if os.path.isdir(target.strip()) else None)
    lines = [f"{r['verdict']}: {r['what']}.", ADVICE.get(r["verdict"], "")]
    if r["facts"]:
        lines += ["What it did:"] + [f"- {f}" for f in r["facts"]]
    if r["signs"]:
        lines += ["Signs (not proof):"] + [f"- {s}" for s in r["signs"]]
    if r["why"]:
        lines.append("Notes: " + r["why"])
    return "\n".join(lines), False


def answer(msg):
    method, mid = msg.get("method"), msg.get("id")
    if mid is None:
        return None  # a notification: nothing to answer
    if method == "initialize":
        version = (msg.get("params") or {}).get("protocolVersion") or "2024-11-05"
        result = {"protocolVersion": version, "capabilities": {"tools": {}}, "serverInfo": {"name": "honeyclone", "version": "0.1.0"}}
    elif method == "tools/list":
        result = {"tools": [TOOL]}
    elif method == "tools/call":
        params = msg.get("params") or {}
        if params.get("name") != TOOL["name"]:
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32602, "message": "unknown tool"}}
        text, bad = call(str((params.get("arguments") or {}).get("target", "")))
        result = {"content": [{"type": "text", "text": text}], "isError": bad}
    elif method == "ping":
        result = {}
    else:
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"no method {method}"}}
    return {"jsonrpc": "2.0", "id": mid, "result": result}


def main():
    out = sys.stdout
    sys.stdout = sys.stderr  # anything printed by the test goes to stderr; replies use `out`
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            out.write(json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}) + "\n")
            out.flush()
            continue
        try:
            reply = answer(msg)
        except Exception as e:  # a test that breaks must not stop the server
            reply = {"jsonrpc": "2.0", "id": msg.get("id"), "error": {"code": -32603, "message": f"{type(e).__name__}: {e}"}}
        if reply is not None:
            out.write(json.dumps(reply) + "\n")
            out.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
