# Honeyclone for VS Code

When you open a folder VS Code does not trust yet (a take-home task, a client's
repo, a project you want to contribute to), Honeyclone tests it in a sealed
machine full of fake secrets **before** you trust it. Restricted Mode keeps the
folder's tasks, debugging and other extensions off meanwhile; nothing of the
folder runs on your computer.

| Verdict | What you see |
|---|---|
| CAUGHT | a red window: do not trust it; close the folder or read what it did |
| SUSPECT, NOT TESTED | the signs or the reasons; you decide |
| NOTHING SEEN | a button to trust the folder (not a promise that it is safe) |

The answer also stays in the status bar, and the details in the "Honeyclone"
output. A folder tested before (by this extension, `git clone`, `npm` or the
other guards) answers at once.

## Install

1. Install Honeyclone itself: Linux, or Windows with WSL 2 (`python3 honeyclone.py setup` in its folder).
2. Build and install the extension (Node needed once):
   ```sh
   cd editors/vscode
   npx @vscode/vsce package          # makes honeyclone-0.1.0.vsix
   code --install-extension honeyclone-0.1.0.vsix
   ```
3. In your **user** settings, set `honeyclone.path` to the Honeyclone folder
   (for example `C:\Users\you\honeyclone`). On Windows, `honeyclone.wslDistro`
   names the WSL distribution (default `Ubuntu`).

| Setting | Default | Meaning |
|---|---|---|
| `honeyclone.testOnOpen` | `ask` | `ask`, `always` or `never` when a folder is not trusted yet |
| `honeyclone.path` | | the Honeyclone folder; user settings only |
| `honeyclone.wslDistro` | `Ubuntu` | Windows: where the sealed machine runs |
| `honeyclone.python` | `python3` | Linux: the Python that runs Honeyclone |

`honeyclone.path`, `wslDistro` and `python` are read from your user settings
only: a folder's own `.vscode/settings.json` cannot point them at its code.

Commands: **Honeyclone: Test this folder in the sealed machine**, **Honeyclone: Show the last result**.

## Without the sealed machine

On a Mac, on Windows without WSL, or with `honeyclone.lightMode` on, the extension uses light mode: known malware in the lock files (OSV.dev), Gno alerts and the code read. Nothing of the code runs, so the answer is CAUGHT, SUSPECT or NOTHING FOUND, never NOTHING SEEN.
