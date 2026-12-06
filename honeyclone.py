"""Honeyclone on the command line: test an unknown project before you open it.

    python3 honeyclone.py https://github.com/name/project
    python3 honeyclone.py ./some/folder
    python3 honeyclone.py --private https://github.com/me/secret-project

Any public git link works (GitHub, GitLab, Codeberg...). --private lets git
use the access already set up on this computer, for the download only.
--summary=FILE adds the result as Markdown to FILE (GitHub Actions: $GITHUB_STEP_SUMMARY).

Shows each step as it ends, and the first verdict as soon as one machine has
finished. Nothing from the project runs on this computer.
"""
import json, sys, time
import vm

WORDS = {"now": "today", "skip": "today, long waits cut short", "win": "as if on Windows", "mac": "as if on a Mac", "soon": "in a few weeks", "far": "in months to 3 years"}
SAY = {"CAUGHT": "CAUGHT: this code did what code you install must never do. Do not open it on your own computer.",
       "NOTHING SEEN": "NOTHING SEEN: nothing bad was seen, in six passes. This does not mean the code is safe.",
       "NOT TESTED": "NOT TESTED: the project, or the part that matters, could not run here, so we say nothing."}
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
        elif kind == "sabotage":
            out.append("tried to fill the disk so the test would fail" if d == "disk-filled" else "started thousands of processes so the test would fail")
        else:
            out.append(SAID[kind].format(d) if kind in SAID else f)
    return out


def summary(source, r):
    """The result as Markdown, for the page of a GitHub Actions run."""
    lines = [f"## {r['verdict'].capitalize()}: `{source}`", "", SAY.get(r["verdict"], r["verdict"]), ""]
    said = plain(r.get("facts"))
    if said:
        lines += ["**What it did**", ""] + [f"- {s}" for s in said] + [""]
    if r.get("passes"):
        lines += ["| Pass | Result |", "|---|---|"] + [f"| {WORDS.get(k, k)} | {p['verdict'].lower()} |" for k, p in r["passes"].items()] + [""]
    if r.get("why"):
        lines += [f"Notes: {r['why']}", ""]
    if r.get("partial"):
        lines += ["Not tried: " + "; ".join(r["partial"]), ""]
    if r.get("tree"):
        lines += [f"Code fingerprint: `{r['tree']}`", "", f"Line for witnesses: `{r['tree']} {r['facts']}`", ""]
    return "\n".join(lines)


def main(source, private=False, summary_to=None):
    start = time.time()
    print(f"Testing {source}", flush=True)

    def step(name, r):
        t = round(time.time() - start)
        if name == "progress":
            if r["done"] % 100 == 0 or r["done"] == r["total"]:
                print(f"[{t:3}s] packages downloaded and checked: {r['done']} of {r['total']}", flush=True)
            return
        if name == "fetched":
            extra = f", {r['packages']} npm and {r['wheels']} Python packages checked" if r.get("packages") or r.get("wheels") else ""
            print(f"[{t:3}s] code fetched{', fingerprint ' + r['tree'][:12] if r.get('tree') else ''}{extra}", flush=True)
            for n in r.get("missing", []):
                print(f"        not brought: {n}", flush=True)
        else:
            print(f"[{t:3}s] machine {WORDS.get(name, name):30} {r['verdict']}" + (f"  ({', '.join(r['opened'])})" if r.get("opened") else ""), flush=True)

    r = vm.scan(source, on_pass=step, private=private)
    print()
    print(SAY.get(r["verdict"], r["verdict"]))
    if r.get("why"):
        print("Notes:", r["why"])
    for s in plain(r.get("facts")):
        print("  -", s)
    if r.get("tree"):
        print(f"Code fingerprint: {r['tree']}")
        print(f"Facts for witnesses: {r['facts']}")
    if summary_to:
        open(summary_to, "a").write(summary(source, r) + "\n")
    print(f"Total: {round(time.time() - start)} s")
    json.dump(r, open("last-scan.json", "w"), indent=1)
    return 2 if r["verdict"] == "CAUGHT" else 0


if __name__ == "__main__":
    args = sys.argv[1:]
    private = "--private" in args
    summary_to = next((a.split("=", 1)[1] for a in args if a.startswith("--summary=")), None)
    args = [a for a in args if a != "--private" and not a.startswith("--summary=")]
    if len(args) != 1:
        print(__doc__)
        sys.exit(1)
    sys.exit(main(args[0], private, summary_to))
