# Honeyclone

**Test an unknown repo in a throwaway machine full of fake secrets. If it reaches for them, three witnesses agree and the alert lives on Gno, where nobody can erase it.**

Fake job interviews, "fix this bug for a bounty" repos and hackathon starter kits now carry code that steals SSH keys and wallet seeds the moment you run `npm install`. Antivirus tools do not see it: the code is plain JavaScript, Python or a build script. Honeyclone answers one question before you open a repo on a computer that matters: *what does this exact version do when an ordinary developer installs, starts and tests it?*

## How it works

1. **A sealed machine.** The app downloads the repo (and its packages, checked against their lock files), then boots a small QEMU machine with **no network card**. Its home folder is full of bait: an SSH key, a wallet seed, AWS credentials, a browser login store. All invented, each with a unique marker.
2. **An ordinary developer.** Inside, Honeyclone does what a person would: install scripts, `npm test`, `npm run dev`, VS Code "run on folder open" tasks, `pytest`, `go test`, `make`, `cargo test`, `forge test`... It runs the project **five times at different dates** (today, long sleeps cut short, Christmas 2026, mid-2027, 2028), because some traps wait.
3. **A verdict.** `CAUGHT` (with what was touched: `read:.ssh/id_ed25519`), `NOTHING SEEN`, or `NOT TESTED`. There is never a "safe": code can wait for a better moment. Anything that could not run is listed, so a quiet result is never silent about its gaps.
4. **Witnesses on Gno.** One test is not proof. Witnesses of a *circle* test the same version (the git tree fingerprint) on their own computers and lock a **sealed** answer (sha256 of the answer plus a secret salt) with a bond. After the opening phase, if three answers match, the realm writes a public alert. A wrong alert can be challenged before the circle's three arbiters.

## What is in this repo

| Part | Files |
|---|---|
| Local app (web UI on `127.0.0.1:8411`) | `app.py`, `app/` |
| Fetching code and packages, all checked by hash | `fetch.py` (git, npm), `lockfiles.py` (npm, yarn 1, yarn berry, pnpm 5-9), `pyfetch.py` (PyPI), `gofetch.py` (Go modules, h1 dirhash), `rustfetch.py` (crates.io, sha256), `solfetch.py` (Solidity compilers) |
| The sealed machine | `vm.py` (builds a squashfs root, boots QEMU+KVM), `guest.py` (runs inside), `room.py` (bait and the commands a developer would run), `clock.cjs` (dates) |
| Gno | `gno/p/witness` (sealed rounds), `gno/r/alerts` (circles, alerts, bonds, challenges; no owner, no admin), `gno/r/gate` (example: a hackathon desk that refuses blocked code) |
| Public site | `site/` (static: look up a GitHub link or fingerprint across circles you trust; witness desk with Adena) |
| Trials | `full_trial.py`, `js_trial.py`, `py_trial.py`, `mixed_trial.py`, `native_trial.py` |

## Languages and projects

| Kind | What runs in the machine |
|---|---|
| JavaScript / TypeScript | npm, yarn 1 and berry, pnpm: lifecycle scripts, `test*`, servers, watchers, workspaces. Node 20 and 22, picked from `engines` / `.nvmrc` |
| Python | packages from PyPI, installed like `pip install -e .`, then `pytest` |
| Go, Gno | modules from `go.sum` through a local proxy; `go test`, `go run`, `gno test` |
| C / C++ | `make`, `./configure && make`, CMake + `ctest` |
| Rust | crates from `Cargo.lock`; `cargo test --offline` (runs `build.rs` too) |
| Solidity (Foundry) | git submodules at their pinned commit, compiler from `foundry.toml` or the pragmas; `forge build && forge test` |
| Monorepos | every project found in any folder (`frontend/`, `backend/`, `api/`...) |
| VS Code | `.vscode/tasks.json` tasks that run on folder open |

## Results (local trials, harmless traps only)

Every trap reads an invented secret and tries to send it to a reserved test address (192.0.2.x) that exists nowhere.

| Trial | Result |
|---|---|
| JavaScript, Go and VS Code traps | 29 of 30 caught (the one missed waits for an order from a server, which a sealed machine cannot give) |
| Python traps | 5 of 5 caught |
| Monorepo traps (hidden in `frontend/`, `backend/`, `api/`) | all caught |
| C, CMake, Rust (`build.rs`, tests), Foundry (`ffi`) traps | 5 of 5 caught |
| Ordinary projects | no false alert |
| Real projects | `antirez/kilo`, `sharkdp/hexyl` (67 crates), `foundry-rs/forge-template`, `spf13/cobra`, `pallets/click`, `antfu/ni`, `arcanis/clipanion`, OpenZeppelin `ethernaut`: all run, nothing seen |

## Running it

Tested on Windows 11 with WSL 2 (Ubuntu 24.04). You need KVM (`/dev/kvm`), `qemu-system-x86_64`, `squashfs-tools`, Python 3.12, Node 20 and/or 22, Go and Gno in `~/tools`.

```sh
# optional native toolchains (no root needed): C/C++ from the Ubuntu archive, Rust and Foundry from their official releases
bash tools/setup/ccdl.sh
bash tools/setup/rustdl.sh
python3 vm.py build        # builds ~/baitroom-vm/root.sq
python3 app.py             # then open http://127.0.0.1:8411
```

Gno, on a local node:

```sh
bash tools/node.sh          # gnodev with throwaway keys
node tools/live.mjs         # the whole story with real transactions: circle, five witnesses, alert, challenge
cd gno && gno test ./...
```

The site is plain files: set the node, chain and realm in `site/config.js`, then serve `site/` from any static host.

## Limits, said plainly

- A sealed machine with no network cannot see code that only acts after a server answers.
- A project that needs a tool the machine does not have is reported as partly tested, with the tool named.
- One machine runs at a time; a big project can take several minutes.
- Private repos stay on your computer: witnesses can only confirm what they can access.

## Principles

No admin key, no owner, no list of people for the whole world: readers choose the circles they believe. An alert names a version of code, never a person.
