"""Which files of a change can run code on the computer of whoever installs,
builds, tests or opens the project. Used for pull requests (and later for
git pull and git merge): a change that touches none of them is much less
likely to hide an install-time attack, one that touches them is shown first.

    python3 changes.py BASE HEAD [repo]   # prints the files that can run code
"""
import fnmatch, os, subprocess, sys

# (pattern, why it matters). Patterns match the path from the repo root, or the
# file name alone when they hold no "/".
RUNS = [
    ("package.json", "npm scripts and dependencies (install, test, start)"),
    ("package-lock.json", "exact npm packages that will be installed"),
    ("npm-shrinkwrap.json", "exact npm packages that will be installed"),
    ("yarn.lock", "exact npm packages that will be installed"),
    ("pnpm-lock.yaml", "exact npm packages that will be installed"),
    ("bun.lockb", "exact npm packages that will be installed"),
    (".npmrc", "npm settings: registry, scripts"),
    (".yarnrc*", "yarn settings: registry, plugins"),
    ("setup.py", "runs when the Python package is installed"),
    ("setup.cfg", "Python package settings"),
    ("pyproject.toml", "Python build backend and dependencies"),
    ("requirements*.txt", "Python packages that will be installed"),
    ("Pipfile*", "Python packages that will be installed"),
    ("poetry.lock", "Python packages that will be installed"),
    ("conftest.py", "runs with every pytest"),
    ("sitecustomize.py", "runs with every Python start"),
    ("*.pth", "runs with every Python start"),
    ("Cargo.toml", "Rust dependencies"),
    ("build.rs", "runs when the Rust crate is built"),
    ("go.mod", "Go dependencies"),
    ("Makefile", "build commands"),
    ("*.mk", "build commands"),
    ("CMakeLists.txt", "build commands"),
    ("foundry.toml", "Foundry settings (ffi can run programs)"),
    ("hardhat.config.*", "runs with every Hardhat command"),
    ("*.config.js", "tool config: runs when the tool starts"),
    ("*.config.cjs", "tool config: runs when the tool starts"),
    ("*.config.mjs", "tool config: runs when the tool starts"),
    ("*.config.ts", "tool config: runs when the tool starts"),
    (".eslintrc*", "runs with the linter"),
    (".prettierrc*", "runs with the formatter"),
    (".babelrc*", "runs with the build"),
    (".husky/*", "git hooks: run at commit or push"),
    (".githooks/*", "git hooks: run at commit or push"),
    (".pre-commit-config.yaml", "git hooks: run at commit"),
    (".gitattributes", "git filters can run programs"),
    (".gitmodules", "brings other repositories"),
    (".vscode/*", "editor tasks and settings: can run when the folder opens"),
    (".devcontainer/*", "runs when the container is built"),
    (".idea/*", "editor run settings"),
    (".github/workflows/*", "runs on CI, with its secrets"),
    (".gitlab-ci.yml", "runs on CI, with its secrets"),
    ("Dockerfile*", "runs when the image is built"),
    ("docker-compose*.yml", "starts programs"),
    ("*.sh", "shell script"),
    ("*.ps1", "PowerShell script"),
    ("*.bat", "Windows script"),
    ("*.cmd", "Windows script"),
    (".mcp.json", "AI agent tools: run when the agent starts"),
    (".claude/*", "AI agent settings and hooks"),
    ("SKILL.md", "AI agent instructions it may follow"),
]
BINARY = (".exe", ".dll", ".so", ".dylib", ".node", ".wasm", ".jar", ".pyc", ".bin")


def why(path):
    """Why this file can run code, or "" if it is not one of those files."""
    name = path.rsplit("/", 1)[-1]
    for pattern, reason in RUNS:
        if fnmatch.fnmatch(path, pattern) if "/" in pattern else fnmatch.fnmatch(name, pattern):
            return reason
    if name.lower().endswith(BINARY):
        return "a compiled program"
    return ""


def changed(base, head="HEAD", repo="."):
    """Files that differ between two commits (added, changed, renamed)."""
    out = subprocess.run(["git", "-C", repo, "diff", "--name-only", "--diff-filter=ACMRT", base, head],
                         capture_output=True, text=True, timeout=60, check=True).stdout
    return [p for p in out.splitlines() if p]


def runs_code(paths):
    """[(path, reason)] for the files that can run code, in their order."""
    return [(p, why(p)) for p in paths if why(p)]


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    for p, reason in runs_code(changed(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else ".")):
        print(f"{p}\t{reason}")
