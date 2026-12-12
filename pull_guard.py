"""git pull and git merge, tested first. A collaborator whose computer was
attacked can push a commit that carries the attack; it lands in your folder
with git pull, and runs at the next npm install, build or folder opening.

  1. git fetch brings the commits, nothing changes in your folder yet;
  2. if they change no file that can run code (changes.py: manifests, lock
     files, build scripts, hooks, editor and CI settings), git goes on at once:
     ordinary code from someone else is tested anyway by the next npm test,
     cargo build or make (the guards see the new commits);
  3. otherwise the version that arrives is tested in the sealed machine:
     CAUGHT -> nothing is merged (--hc-force merges anyway, after a warning);
     SUSPECT, NOT TESTED -> you are asked; NOTHING SEEN -> git goes on.

    honeyclone pull [git pull arguments]     honeyclone merge <branch or commit> [git merge arguments]
    exit 0: git may go on (the shell function runs it); 1: no; 2: CAUGHT.
"""
import os, shutil, subprocess, sys, tempfile, time

import changes
import npm_guard as g


def run(git, *args, cwd="."):
    return subprocess.run([git, *args], cwd=cwd, capture_output=True, text=True, timeout=600)


def incoming(git, kind, args, cwd="."):
    """The commit that would be merged: after git fetch for a pull, the branch or
    commit named for a merge. None when there is nothing to merge."""
    if kind == "pull":
        pos = [a for a in args if not a.startswith("-")]
        f = run(git, "fetch", "--quiet", *pos[:2], cwd=cwd) if pos else run(git, "fetch", "--quiet", cwd=cwd)
        if f.returncode:
            return None, f"git fetch failed: {f.stderr.strip()[:200]}"
        ref = "FETCH_HEAD" if pos else "@{upstream}"
    else:
        pos = [a for a in args if not a.startswith("-")]
        if not pos:
            return None, ""
        ref = pos[0]
    sha = run(git, "rev-parse", "--verify", "--quiet", ref + "^{commit}", cwd=cwd).stdout.strip()
    if not sha:
        return None, ""
    if run(git, "merge-base", "--is-ancestor", sha, "HEAD", cwd=cwd).returncode == 0:
        return None, ""  # already in this branch: nothing new
    return sha, ""


def main(kind, args, git="git"):
    import vm, honeyclone
    sys.stdout.reconfigure(line_buffering=True)
    force = "--hc-force" in args
    args = [a for a in args if not a.startswith("--hc-")]
    git = next((a.split("=", 1)[1] for a in args if a.startswith("--git=")), git)
    args = [a for a in args if not a.startswith("--git=")]
    if run(git, "rev-parse", "--is-inside-work-tree").returncode:
        return 0  # not a repository: git will say so itself
    sha, problem = incoming(git, kind, args)
    if problem:
        print("Honeyclone: " + problem)
        return 0  # git pull will show the same problem itself
    if not sha:
        return 0
    base = run(git, "merge-base", "HEAD", sha).stdout.strip() or "HEAD"
    files = changes.runs_code(changes.changed(base, sha))
    if not files:
        print(honeyclone.paint("32", "Honeyclone:") + f" the {kind} brings no change to a file that runs code; git goes on.")
        return 0
    print(honeyclone.paint("1", "Honeyclone") + f" tests the version that git {kind} would bring ({sha[:12]}): it changes "
          + ", ".join(p for p, _ in files[:6]) + ("…" if len(files) > 6 else "") + ". Nothing changes in your folder yet.")
    tmp = tempfile.mkdtemp(prefix="hc-pull-")
    dest = os.path.join(tmp, os.path.basename(os.getcwd()) or "project")
    os.makedirs(dest)
    arch = subprocess.run([git, "archive", "--format=tar", sha], capture_output=True, timeout=300)
    if arch.returncode:
        shutil.rmtree(tmp, ignore_errors=True)
        print("Honeyclone could not read that version: nothing tested.")
        return 0 if force or g.ask(f"Run git {kind} anyway?") else 1
    subprocess.run(["tar", "-x", "-C", dest], input=arch.stdout, check=True, timeout=300)
    return g.judge("commit:" + sha, f"the commit {sha[:12]}", tmp, dest, "git", kind, force)


def plan(kind, args, here, git="git"):
    """For the AI agents' hook: None (nothing to test), or the version to test."""
    if run(git, "rev-parse", "--is-inside-work-tree", cwd=here).returncode:
        return None
    sha, problem = incoming(git, kind, [a for a in args if not a.startswith("--hc-")], here)
    if not sha:
        return None
    base = run(git, "merge-base", "HEAD", sha, cwd=here).stdout.strip() or "HEAD"
    if not changes.runs_code(changes.changed(base, sha, here)):
        return None
    tmp = tempfile.mkdtemp(prefix="hc-pull-")
    dest = os.path.join(tmp, os.path.basename(here) or "project")
    os.makedirs(dest)
    arch = subprocess.run([git, "archive", "--format=tar", sha], cwd=here, capture_output=True, timeout=300)
    if arch.returncode:
        shutil.rmtree(tmp, ignore_errors=True)
        return f"unknown:the commit {sha[:12]}"
    subprocess.run(["tar", "-x", "-C", dest], input=arch.stdout, check=True, timeout=300)
    return "commit:" + sha, f"the commit {sha[:12]} that git {kind} would bring", tmp, dest, kind


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2:]))
