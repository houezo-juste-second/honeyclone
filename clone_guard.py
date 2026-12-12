"""git clone, tested first. Once the guard is on (honeyclone setup --git-guard),
typing  git clone <link>  in any folder runs this:

  1. the project is tested in the sealed machines (nothing lands in your folder yet);
  2. CAUGHT       -> the clone is refused. --force clones anyway, after a loud warning;
     SUSPECT      -> the signs are shown and you are asked; --force skips the question;
     NOT TESTED   -> the reasons are shown and you are asked; --force skips the question;
     NOTHING SEEN -> the clone goes ahead;
  3. git clones the very version that was tested: if the project changed in
     between, the new folder is removed and you are told.

    honeyclone clone <git clone arguments> [--force]
    command git clone ...      (bash, zsh)  or  git.exe clone ...  (PowerShell): skips the guard

Exit code: 0 cloned, 1 refused or failed, 2 refused because CAUGHT.
"""
import os, re, shutil, subprocess, sys, time

# git clone options followed by a value in the next argument
WITH_VALUE = {"-b", "--branch", "-o", "--origin", "-u", "--upload-pack", "--reference", "--reference-if-able",
              "--separate-git-dir", "--depth", "--shallow-since", "--shallow-exclude", "-c", "--config",
              "--template", "--filter", "-j", "--jobs", "--server-option", "--bundle-uri", "--ref-format", "--revision"}
NO_WORK_TREE = {"--bare", "--mirror", "-n", "--no-checkout"}


def parse(args):
    """git clone arguments -> (link, folder or None, branch or None, the arguments for git)."""
    pos, branch, out, i = [], None, [], 0
    while i < len(args):
        a = args[i]
        out.append(a)
        if a == "--":
            pos += args[i + 1:]
            out += args[i + 1:]
            break
        if a in WITH_VALUE and i + 1 < len(args):
            if a in ("-b", "--branch"):
                branch = args[i + 1]
            out.append(args[i + 1])
            i += 2
            continue
        if a.startswith("--branch="):
            branch = a.split("=", 1)[1]
        elif not a.startswith("-"):
            pos.append(a)
        i += 1
    if not pos:
        raise SystemExit("usage: git clone <link> [folder]")
    return pos[0], (pos[1] if len(pos) > 1 else None), branch, out


def folder_name(link):
    """The folder git makes when none is given: the last part, without .git."""
    name = re.split(r"[/:\\]", link.rstrip("/\\"))[-1]
    return re.sub(r"\.git$", "", name) or "repo"


def ask(question):
    """Yes only when a person types it. No terminal (a script, a pipe): no."""
    if not sys.stdin.isatty():
        print("No terminal to ask in: not cloned. Add --force to clone anyway.")
        return False
    try:
        return input(question + " [y/N] ").strip().lower() in ("y", "yes", "o", "oui")
    except EOFError:
        return False


def main(args, git="git"):
    import vm, honeyclone
    sys.stdout.reconfigure(line_buffering=True)  # our lines and git's, in the order they happen
    force = "--force" in args
    quick = "--quick" in args  # only on request: stop after two clean passes when nothing hints at more
    args = [a for a in args if a not in ("--force", "--quick", "--full")]
    git = next((a.split("=", 1)[1] for a in args if a.startswith("--git=")), os.environ.get("HC_GIT", git))
    args = [a for a in args if not a.startswith("--git=")]
    link, folder, branch, git_args = parse(args)
    local = not re.match(r"(https://|git@|ssh://|git://)", link)
    if re.match(r"(ssh|git)://", link):
        print("Honeyclone tests https:// and git@ links only: cloning was stopped. Use an https:// link, or add --force.")
        if not force:
            return 1
        return subprocess.run([git, "clone", *git_args]).returncode
    if local and re.match(r"[A-Za-z]:[\\/]", link):  # a Windows folder, given from PowerShell
        link_here = subprocess.run(["wslpath", "-a", link], capture_output=True, text=True).stdout.strip() or link
    else:
        link_here = link
    source = link_here if local or not branch else f"{link}#{branch}"
    print(honeyclone.paint("1", "Honeyclone") + f" tests {link}{' (' + branch + ')' if branch else ''} before cloning it. Nothing is written in this folder yet.", flush=True)
    start = time.time()
    if local and not os.path.isdir(link_here):
        print(f"No folder {link} here: nothing tested, nothing cloned.")
        return 1
    r = vm.scan(source, on_pass=honeyclone.stepper(start), private=True, quick=quick, mine=vm.my_system())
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

    if v == "CAUGHT":
        if not force:
            print("\n" + honeyclone.paint("1;91", "Not cloned.") + " If you are sure (for example, to study it in a safe place): git clone --force ...")
            return 2
        print("\n" + honeyclone.paint("1;91", "--force: cloning code that was CAUGHT. Do not install, build or open it on this computer."))
    elif v in ("SUSPECT", "NOT TESTED") and not force:
        if not ask("\nClone it anyway?"):
            print("Not cloned.")
            return 1

    # Clone the very version that was tested: files land only once it is checked
    dest = folder or folder_name(link)
    bare = any(a in NO_WORK_TREE for a in git_args)
    extra = [] if bare else ["--no-checkout"]
    if subprocess.run([git, "clone", *extra, *git_args]).returncode:
        return 1
    commit = r.get("commit")
    if commit and not local:
        got = subprocess.run([git, "-C", dest, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        if got != commit:
            shutil.rmtree(dest, ignore_errors=True)
            print(f"\nThe project changed between the test and the download (tested {commit[:12]}, got {got[:12] or 'nothing'}). "
                  "The new folder was removed: run git clone again to test the new version.")
            return 1
    if not bare:
        if subprocess.run([git, "-C", dest, "checkout", "-q", "HEAD", "--", "."]).returncode:
            return 1
        if "--recurse-submodules" in git_args or any(a.startswith("--recurse-submodules=") for a in git_args):
            subprocess.run([git, "-C", dest, "submodule", "update", "--init", "--recursive"])
    print(honeyclone.paint("32", f"Cloned into {dest}") + (f", version {commit[:12]} (the one tested)." if commit and not local else "."))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
