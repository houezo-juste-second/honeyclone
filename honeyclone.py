"""Honeyclone on the command line: test an unknown project before you open it.

    python3 honeyclone.py setup          (once: checks the computer, gets the machine; --guards turns every guard on)
    python3 honeyclone.py status         (what is on and ready)
    python3 honeyclone.py light <target> (no sealed machine here, e.g. Windows without WSL: known malware, circle alerts, reading)
    python3 honeyclone.py clone <link>   (git clone, tested first; see clone_guard.py)
    python3 honeyclone.py pull | merge   (git pull and git merge, tested first; see pull_guard.py)
    python3 honeyclone.py npm install    (npm, tested first; see npm_guard.py)
    python3 honeyclone.py check <folder> (for editors: no question, the answer as one JSON line)
    python3 honeyclone.py agent claude   (a Claude Code or Cursor hook; see agent_guard.py)
    python3 honeyclone.py mcp            (an MCP server for AI agents; see mcp_server.py)
    python3 honeyclone.py https://github.com/name/project
    python3 honeyclone.py ./some/folder
    python3 honeyclone.py --private https://github.com/me/secret-project

Any public git link works (GitHub, GitLab, Codeberg...). --private lets git
use the access already set up on this computer, for the download only.
--summary=FILE adds the result as Markdown to FILE (GitHub Actions: $GITHUB_STEP_SUMMARY).
--quick stops after two clean passes when nothing hints at more (faster, less sure;
git clone takes it too). Without it, all six passes run.

Three steps, each answer shown as soon as it is known: already alerted on
Base or Gno (HC_CIRCLES), the code read without running it (seconds), then the sealed
machines (minutes). Exit code 2 when CAUGHT; SUSPECT is a warning only.

Shows each step as it ends, and the first verdict as soon as one machine has
finished. Nothing from the project runs on this computer.
"""
import json, os, sys, time
import vm

WORDS = {"now": "today", "skip": "today, long waits cut short", "win": "as if on Windows", "mac": "as if on a Mac", "soon": "in a few weeks", "far": "in months to 3 years",
         "win+soon": "as if on Windows, in a few weeks", "win+far": "as if on Windows, months to years ahead",
         "mac+soon": "as if on a Mac, in a few weeks", "mac+far": "as if on a Mac, months to years ahead"}
SAY = {"CAUGHT": "CAUGHT: this code did what code you install must never do. Do not open it on your own computer.",
       "NOTHING SEEN": "NOTHING SEEN: nothing bad was seen, in every pass. This does not mean the code is safe.",
       "SUSPECT": "SUSPECT: no theft was seen, but the code does things code you install has no reason to do. Do not open it before you read the signs below.",
       "NOT TESTED": "NOT TESTED: the project, or the part that matters, could not run here, so we say nothing."}
# Colors in a terminal only (not in files, CI summaries or pipes); NO_COLOR turns them off
COLOR = bool(os.environ.get("FORCE_COLOR")) or (sys.stdout.isatty() and not os.environ.get("NO_COLOR"))
BADGE = {"CAUGHT": "1;97;41", "SUSPECT": "1;30;43", "NOTHING SEEN": "1;30;42", "NOT TESTED": "1;97;100"}
TINT = {"CAUGHT": "1;91", "SUSPECT": "1;33", "NOTHING SEEN": "32", "NOT TESTED": "90"}


def paint(code, text):
    return f"\033[{code}m{text}\033[0m" if COLOR and code else text


def verdict(v, quick=False):
    """The verdict sentence, its word as a colored badge in a terminal.
    quick: the test stopped after two clean passes, and the sentence says so."""
    said = SAY.get(v, v)
    if quick:
        said = said.replace("in every pass", "in two quick passes (no sign, no hint; without --quick, all of them run)")
    word, _, rest = said.partition(": ")
    return f"{paint(BADGE.get(v, '1'), ' ' + word + ' ')} {rest}" if COLOR else said


# Signs, not proof: from reading the code (lookout.py) or seen in the machines (room.suspect)
SIGN = {"install-runs": "its install hook ({}) downloads or runs code from the internet", "runs-at-folder-open": "starts {} as soon as the folder is opened in VS Code",
        "runs-download": "downloads a script and runs it ({})", "runs-hidden-code": "runs code it decodes first ({})", "obfuscated": "is scrambled to be unreadable ({})",
        "hidden-blob": "hides a large encoded block next to code that runs things ({})", "looks-for-secrets": "names places where browsers and wallets keep secrets ({})",
        "starts-with-system": "sets something to start with the computer ({})", "chat-webhook": "holds a {} bot address, often used to receive stolen data",
        "shady-host": "contacts {}, a throwaway host, tunnel or paste site", "ip-lookup": "asks {} where the computer is, as stealers do first",
        "raw-ip": "calls an address written in the code: {}", "gets-program": "names a Windows program to download ({})", "got-program": "downloaded a program from {}",
        "recon": "asked the system '{}', what a thief checks first", "telemetry": "sends usage statistics to {} while installing or loading", "scanner": "GuardDog scanner: {}"}


def signs(facts):
    return [SIGN[f.split(":", 1)[0]].format(f.split(":", 1)[1] if ":" in f else "") if f.split(":", 1)[0] in SIGN else f for f in facts or []]
# The same sentences as the app and the site (app/app.js, site/site.js)
RAN = {"powershell": "ran a hidden PowerShell command that fetches code (Windows)", "pwsh": "ran a hidden PowerShell command that fetches code (Windows)",
       "cmd": "ran a hidden Windows command that fetches code", "reg": "set itself to start with Windows", "schtasks": "scheduled itself to run again (Windows)",
       "certutil": "downloaded or decoded a program with certutil (Windows)", "bitsadmin": "downloaded a program in the background (Windows)",
       "mshta": "ran a script through mshta (Windows)", "regsvr32": "loaded code from the internet through regsvr32 (Windows)", "rundll32": "ran code through rundll32 (Windows)",
       "wmic": "started a hidden process through wmic (Windows)", "osascript": "showed a fake password window (Mac)", "security": "read passwords from the keychain (Mac)",
       "launchctl": "set itself to start with the Mac", "xattr": "removed the quarantine of a downloaded file (Mac)", "spctl": "tried to turn off Mac app checks",
       "csrutil": "tried to turn off Mac system protection", "dscl": "checked the Mac login password"}
SAID = {"read": "opened {}, a fake secret", "changed": "changed {}, so it comes back later", "spread": "slipped a copy of itself into another project's commit",
        "registry": "swapped the package registry for an unknown one: {}", "leaked:machine-name": "sent the computer's name to {}",
        "sent-to": "called {}, a service made to collect what scripts send", "sent-data-to": "sent data to {} while installing or loading",
        "ran-download": "downloaded code from {} and ran it while installing or loading", "tests-sent-to": "its tests sent data to {} (told, not judged: tests may call their own service)", "sent": "sent a fake secret out"}


def plain(facts):
    out = []
    for f in [x for x in (facts or "").split(",") if x and x != "none"]:
        kind = "leaked:machine-name" if f.startswith("leaked:machine-name:") else f.split(":")[0]
        d = f[len(kind) + 1:]
        if kind == "ran":
            out.append(RAN.get(d.removesuffix(".exe"), f"ran {d}"))
        elif kind == "known-malware":  # name@version:MAL-id, from OSV.dev
            pkg, _, adv = d.rpartition(":")
            out.append(f"depends on {pkg.replace('@any', '')}, known malware ({adv} on osv.dev)")
        elif kind == "sabotage":
            out.append("tried to fill the disk so the test would fail" if d == "disk-filled" else "started thousands of processes so the test would fail")
        else:
            out.append(SAID[kind].format(d) if kind in SAID else f)
    return out


def change_files():
    """For a pull request: the files of the change that can run code
    (written by the Action as "path<TAB>reason" lines in $HC_CHANGED)."""
    f = os.environ.get("HC_CHANGED")
    if not f or not os.path.exists(f):
        return None
    return [l.rstrip("\n").split("\t", 1) for l in open(f, encoding="utf-8") if "\t" in l]


def summary(source, r):
    """The result as Markdown, for the page of a GitHub Actions run."""
    lines = [f"## {r['verdict'].capitalize()}: `{source}`", "", SAY.get(r["verdict"], r["verdict"]), ""]
    risky = change_files()
    if risky is not None:
        lines += (["**Files of this change that can run code**", "", "| File | Why it matters |", "|---|---|"]
                  + [f"| `{p}` | {why} |" for p, why in risky] + [""] if risky
                  else ["This change touches no file that runs code on install, build, test or open.", ""])
    said = plain(r.get("facts"))
    if said:
        lines += ["**What it did**", ""] + [f"- {s}" for s in said] + [""]
    if r.get("suspect"):
        lines += ["**Signs (not proof)**", ""] + [f"- {s}" for s in signs(r["suspect"])] + [""]
    if r.get("passes"):
        lines += ["| Pass | Result |", "|---|---|"] + [f"| {WORDS.get(k, k)} | {p['verdict'].lower()} |" for k, p in r["passes"].items()] + [""]
    if r.get("why"):
        lines += [f"Notes: {r['why']}", ""]
    if r.get("partial"):
        lines += ["Not tried: " + "; ".join(r["partial"]), ""]
    if r.get("tree"):
        lines += [f"Code fingerprint: `{r['tree']}`", "", f"Line for witnesses: `{r['tree']} {r.get('answer') or r['facts']}`", ""]
    return "\n".join(lines)


def stepper(start, mine=None):
    """Prints each step as it ends (also used by clone_guard.py). mine: the
    pass that looks like this computer, marked so its answer stands out."""
    import vm
    mine = mine or vm.my_system()

    def step(name, r):
        t = round(time.time() - start)
        if name == "progress":
            if r["done"] % 100 == 0 or r["done"] == r["total"]:
                print(f"[{t:3}s] packages downloaded and checked: {r['done']} of {r['total']}", flush=True)
            return
        if name == "known":
            print(f"[{t:3}s] already alerted by the circle {r['circle']} ({r['state']})", flush=True)
            return
        if name == "osv":
            for _, n, v, i in r["bad"][:5]:
                print(paint("1;91", f"[{t:3}s] {n}{'@' + v if v else ''} is known malware ({i}, osv.dev): no need to run it"), flush=True)
            return
        if name in ("read", "scanner"):
            what = "code read without running it" if name == "read" else "scanner (GuardDog) done"
            print(f"[{t:3}s] {what}: " + (f"{len(r['suspect'])} sign" + "s" * (len(r["suspect"]) > 1) if r["suspect"] else "no sign"), flush=True)
            for x in signs(r["suspect"]):
                print(paint("33", f"        - {x}"), flush=True)
            if r["suspect"]:
                print(paint("1;33", "        Do not open this code yet: the machines are still checking."), flush=True)
            return
        if name == "fetched":
            extra = f", {r['packages']} npm and {r['wheels']} Python packages checked" if r.get("packages") or r.get("wheels") else ""
            print(f"[{t:3}s] code fetched{', fingerprint ' + r['tree'][:12] if r.get('tree') else ''}{extra}", flush=True)
            for n in r.get("missing", []):
                print(f"        not brought: {n}", flush=True)
        else:
            label = WORDS.get(name, name) + (" (your system)" if name == mine else "")
            print(f"[{t:3}s] machine {label:38} {paint(TINT.get(r['verdict']), r['verdict'])}" + (f"  ({', '.join(r['opened'])})" if r.get("opened") else ""), flush=True)

    return step


def main(source, private=False, summary_to=None, quick=False):
    start = time.time()
    print(f"Testing {source}", flush=True)
    r = vm.scan(source, on_pass=stepper(start), private=private, quick=quick, mine=vm.my_system())
    print()
    print(verdict(r["verdict"], r.get("quick")))
    if r.get("why"):
        print("Notes:", r["why"])
    for s in plain(r.get("facts")):
        print("  -", s)
    if r.get("suspect"):
        print("Signs (not proof):")
        for s in signs(r["suspect"]):
            print("  -", s)
        if r["verdict"] == "SUSPECT" and os.environ.get("GITHUB_ACTIONS"):
            print("::warning::Honeyclone: SUSPECT - " + "; ".join(signs(r["suspect"]))[:900])
    if r.get("tree"):
        print(f"Code fingerprint: {r['tree']}")
        print(f"Line for witnesses: {r['tree']} {r.get('answer') or r['facts']}")
    if summary_to:
        open(summary_to, "a").write(summary(source, r) + "\n")
    print(f"Total: {round(time.time() - start)} s")
    json.dump(r, open("last-scan.json", "w"), indent=1)
    if os.environ.get("GITHUB_ACTIONS"):
        if r["verdict"] == "CAUGHT":
            print("::error::Honeyclone: CAUGHT - " + "; ".join(plain(r.get("facts")))[:900])
        elif r["verdict"] == "NOT TESTED":
            print("::warning::Honeyclone: NOT TESTED - " + (r.get("why") or "the code could not run in the sealed machine")[:900])
    return exit_code(r["verdict"], os.environ.get("HC_FAIL_ON", "caught"))


def exit_code(verdict, fail_on="caught"):
    """2 for CAUGHT; 1 when the chosen level also blocks SUSPECT or NOT TESTED."""
    if verdict == "CAUGHT":
        return 2
    level = {"suspect": ("SUSPECT", "NOT TESTED"), "untested": ("NOT TESTED",)}.get(fail_on.lower(), ())
    return 1 if verdict in level else 0


if __name__ == "__main__":
    args = sys.argv[1:]
    if args[:1] == ["light-guard"] and len(args) > 1:  # PowerShell without WSL: the guards' choice, checked in light mode
        import light
        sys.exit(light.guard(args[1], args[2:]))
    if args[:1] == ["light-check"] and len(args) > 1:  # editors without the sealed machine (JSON line)
        import light
        sys.exit(light.check_json(args[1]))
    if args[:1] == ["light"] and len(args) > 1:  # no sealed machine here: read only (light.py)
        import light
        sys.exit(light.main(args[1]))
    if args[:1] == ["status"]:  # what is on and ready (machine_setup.py)
        import machine_setup
        sys.exit(machine_setup.main(["--status"]))
    if args[:1] == ["setup"]:  # get this computer ready (machine_setup.py)
        import machine_setup
        sys.exit(machine_setup.main(args[1:]))
    if args[:1] == ["clone"]:  # git clone, tested first (clone_guard.py)
        import clone_guard
        sys.exit(clone_guard.main(args[1:]))
    if args[:1] in (["pull"], ["merge"]):  # git pull and git merge, tested first (pull_guard.py)
        import pull_guard
        sys.exit(pull_guard.main(args[0], args[1:]))
    if args[:1] == ["npm"]:  # npm install, test, start ..., tested first (npm_guard.py)
        import npm_guard
        sys.exit(npm_guard.main(args[1:]))
    if args[:1] == ["agent"]:  # AI agents: a hook for Claude Code or Cursor (agent_guard.py)
        import agent_guard
        sys.exit(agent_guard.main(args[1] if len(args) > 1 else "claude"))
    if args[:1] == ["mcp"]:  # AI agents: an MCP server with the honeyclone_test tool (mcp_server.py)
        import mcp_server
        sys.exit(mcp_server.main())
    if args[:1] == ["check"] and len(args) > 1:  # for editors: a folder, no question, the answer as JSON
        import npm_guard
        sys.exit(npm_guard.check(args[1], "--quick" in args))
    if args[:1] == ["guard"] and len(args) > 1:  # npx, yarn, pnpm, pip, cargo, go, forge, make (run_guard.py)
        import run_guard
        sys.exit(run_guard.main(args[1], args[2:]))
    private = "--private" in args
    quick = "--quick" in args
    summary_to = next((a.split("=", 1)[1] for a in args if a.startswith("--summary=")), None)
    args = [a for a in args if a not in ("--private", "--quick") and not a.startswith("--summary=")]
    if len(args) != 1:
        print(__doc__)
        sys.exit(1)
    sys.exit(main(args[0], private, summary_to, quick))
