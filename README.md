# Honeyclone

[![Traps](https://github.com/houezo-juste-second/honeyclone/actions/workflows/ci.yml/badge.svg)](https://github.com/houezo-juste-second/honeyclone/actions/workflows/ci.yml)

**Test an unknown repo in a throwaway machine full of fake secrets. If it reaches for them, three witnesses agree and the alert lives on Base, where nobody can erase it.**

Fake job interviews, "fix this bug for a bounty" repos and hackathon starter kits now carry code that steals SSH keys and wallet seeds the moment you run `npm install`. Antivirus tools do not see it: the code is plain JavaScript, Python or a build script. Honeyclone answers one question before you open a repo on a computer that matters: *what does this exact version do when an ordinary developer installs, starts and tests it?*

> **Beta.** Honeyclone works and is tested (407 real malware samples, 55 traps in CI), but few people have installed it yet. Please [open an issue](https://github.com/houezo-juste-second/honeyclone/issues) when something fails or feels slow: that is the most useful help right now. A NOTHING SEEN answer is never a promise that code is safe.

## How it works

A funnel: each step answers as soon as it can, and the fast steps never let code skip the machine (the repos of the fake job interviews had **no** antivirus detection at all).

0. **Already known?** (1 second) The git tree fingerprint is looked up in the alerts of the circles you trust on Base (`HC_CIRCLES`). An alert there is `CAUGHT` at once.
1. **Read, without running** (seconds). `lookout.py` reads the code and its install hooks in memory: a script downloaded and piped to a shell, code decoded then run, `_0x` scrambling, a VS Code task that starts when the folder opens, the places where browsers and wallets keep secrets, an address written in the code, a tunnel or paste site, a chat-bot address, a start-up entry. If [GuardDog](https://github.com/DataDog/guarddog) (free, by Datadog) is installed, its threat rules run too. These are **signs**, shown at once.
2. **A sealed machine** (minutes). The app downloads the repo (and its packages, checked against their lock files), then boots a small QEMU machine with **no network card**. Inside lives a made-up person, **drawn again for every test** (a name, a laptop name, invented SSH keys, wallet seeds, cloud and package tokens, browser logins), so malware cannot learn "the Honeyclone machine" and stay quiet there. A fake internet answers every address, each with its own IP, and keeps everything. Inside, Honeyclone does what a person would: install scripts, loading the package, `npm test`, `npm run dev`, VS Code "run on folder open" tasks, an AI agent following a skill's steps in the person's project, `pytest`, `go test`, `make`, `cargo test`, `forge test`, git commits... in **six passes**: today; long sleeps cut short; **as if on Windows**; **as if on a Mac**; and two dates ahead drawn at random (weeks, then months to three years), because some traps wait and some only attack one system. Two machines run at a time; the passes the code seems to wait for go first (a Windows or Mac word, a long wait or a date found by reading it), so a catch comes sooner. Only the order changes: every pass runs while nothing is caught.
3. **A verdict.**

   | Verdict | When |
   |---|---|
   | `CAUGHT` | Proof: a fake secret was reached for or sent out, the code stayed behind or spread (facts like `sent-data-to:webhook.site`, `read:.ssh/id_ed25519`), or the code is already alerted by a circle you trust. |
   | `SUSPECT` | No proof of theft, but signs code you install has no reason to show: from reading (step 1), or seen in the machine: an address written in the code (`raw-ip:`), a tunnel or paste site (`shady-host:`), "where is this computer" pages (`ip-lookup:`), a program downloaded (`got-program:`), the questions a thief asks Windows or a Mac first (`recon:tasklist`). This is where a thief whose server is dead, or a spy that waits for orders, shows up. |
   | `NOTHING SEEN` | No step saw anything. Never "safe": code can wait for a better moment. |
   | `NOT TESTED` | The project, or the part that matters, could not run here; the reason is given. |

   Anything that could not run is listed, so a quiet result is never silent about its gaps.
4. **Witnesses on Base, and back to step 0.** One test is not proof. Witnesses of a *circle* test the same version (the git tree fingerprint) on their own computers and lock a **sealed** answer (sha256 of the answer plus a secret salt) with a bond. After the opening phase, if three answers match, the contract writes a public alert (also an [EAS](https://attest.org) attestation, readable by any app), which step 0 then finds for everyone in a second. A wrong alert can be challenged before the circle's three arbiters. `SUSPECT` is not published: signs are not proof.

## What the machine catches

| Fact | What happened |
|---|---|
| `sent-data-to:` | Installing or loading the package sent data out to a host that is not a package registry. Judged on the **action**, not on a list: encrypted data, a brand-new collection service, data hidden in a DNS name or raw bytes on any port are all caught. During tests and builds an upload is only told (`tests-sent-to:`), since an SDK's tests may call their own API. |
| `read:` | A fake secret was opened (Linux, Windows and Mac locations). |
| `leaked:machine-name:` | The computer's name left, in any common encoding. Most real npm malware first steals who and where it runs. |
| `changed:` | It stays behind: git hooks or templates for every repo, shell start files, a swapped npm, autostart, SSH keys. |
| `spread:other-repos` | A later commit in another project carried an extra file (the worm pattern). |
| `registry:` | The project points npm or yarn to an unknown package registry. |
| `ran:` | In the Windows and Mac passes: hidden PowerShell that fetches code, start-up entries, a fake Mac password window, keychain reads, lifting a download's quarantine. |
| `sabotage:` | Thousands of processes or a full disk, to make the test fail. A fact, not a way out. |
| `sent-to:` | A known collection service was called (a label only; `sent-data-to:` does not need it). |

## What is in this repo

| Part | Files |
|---|---|
| Install, and `git clone` and `npm` tested first | `clone_guard.py` (`honeyclone.py clone`), `pull_guard.py` (`honeyclone.py pull`, `merge`), `npm_guard.py` (`honeyclone.py npm`), `run_guard.py` (`honeyclone.py guard <tool>`), `editors/vscode/` (VS Code extension, `honeyclone.py check`), `agent_guard.py` and `mcp_server.py` (AI agents), `tools/guard/git-guard.ps1` (PowerShell), `machine_setup.py` (`honeyclone.py setup`), `machine.json` (the published machine and its SHA-256), `tools/release/` (prepares a release, publishes nothing) |
| Local app (web UI on `127.0.0.1:8411`) | `app.py`, `app/` |
| Fetching code and packages, all checked by hash | `fetch.py` (git, npm), `lockfiles.py` (npm, yarn 1, yarn berry, pnpm 5-9), `pyfetch.py` (PyPI), `gofetch.py` (Go modules, h1 dirhash), `rustfetch.py` (crates.io, sha256), `solfetch.py` (Solidity compilers) |
| Reading first, and known code | `lookout.py`: signs found by reading (in memory, nothing unpacked or run), GuardDog when installed, the circles' alerts on Base (or Gno) |
| The sealed machine | `vm.py` (builds a squashfs root, boots QEMU+KVM), `guest.py` (runs inside), `room.py` (bait, identity, fake internet, the rules), `clock.cjs` (dates), `osfake/` (the Windows and Mac passes) |
| Tools a project needs | `toolbox.py`: Go, Bun and Deno from their official sources only, checked against the published fingerprint |
| Base | `evm/src/HoneycloneAlerts.sol` (circles, sealed rounds, alerts, bonds, challenges, EAS attestations; no owner, no admin), tests in `evm/test` (Foundry) |
| Gno (kept as an option) | `gno/p/witness` (sealed rounds), `gno/r/alerts` (circles, alerts, bonds, challenges; no owner, no admin), `gno/r/gate` (example: a hackathon desk that refuses blocked code) |
| Public site | `site/` (static: look up a GitHub link or fingerprint across circles you trust; witness desk with MetaMask or any Ethereum wallet) |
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
| Git, editor and agent traps (hooks, fsmonitor, sshCommand, MCP, Claude Code hooks, ESLint config), worms, rogue registry, npm takeover | all caught |
| Uploads (encrypted, DNS, raw port, gist, Telegram), sabotage (process flood, full disk) | all caught |
| Ordinary projects (17, all six passes, Windows and Mac included) | no false alert |
| Real projects | `antirez/kilo`, `sharkdp/hexyl` (67 crates), `foundry-rs/forge-template`, `spf13/cobra`, `pallets/click`, `antfu/ni`, `arcanis/clipanion`, OpenZeppelin `ethernaut`: all run, nothing seen |

## Real malware (407 samples, run only in the sealed machine)

The samples come from Datadog's public [malicious software packages dataset](https://github.com/DataDog/malicious-software-packages-dataset): real npm and PyPI packages, VS Code extensions and AI agent skills caught in the wild, one per family of names. They ran on one computer, inside the sealed machine, never on GitHub's runners, and none of them is in this repository. Each sample counts once, with its latest verdict.

| Family | Tested | Caught | Suspect | Nothing seen | Not tested |
|---|---|---|---|---|---|
| npm, made to harm | 173 | **43** | 32 | 57 | 41 |
| PyPI, made to harm | 127 | **53** | 35 | 35 | 4 |
| Real libraries that were hijacked (npm and PyPI) | 87 | **1** | 9 | 74 | 3 |
| VS Code extensions | 10 | **1** | 2 | 7 | 0 |
| AI agent skills | 10 | **1** | 0 | 9 | 0 |
| **All** | **407** | **99** | **78** | **182** | **48** |

**Of the 275 harmful packages that could be judged (hijacked libraries apart), 98 were caught (36%) and 69 more were flagged as suspect.** `SUSPECT` is never published: it shows signs, not proof. No false alert on the ordinary projects, no escape in 74 escape trials.

What the caught ones did: sent data out while installing or loading, sent the computer's name, called a service made to collect what scripts send, downloaded code and ran it, ran a hidden PowerShell or Windows command, opened fake secrets such as cloud keys, wallets and browser logins.

Why some are `NOT TESTED` (said in each report): a phishing web page hosted on npm, where nothing runs on install; a payload npm has since taken down, leaving an empty shell; other reasons such as an empty file or a program built for another system.

Why some are `NOTHING SEEN`, as far as we could read them without running them:

- **The attacker's server must answer first.** Many wait for orders, often signed, from a server that is dead now or that a sealed machine cannot reach.
- **They wait for real data.** Some act only when a function is called with a real wallet key, or when a real browser profile is there.
- **Harmless demos.** Some "malicious" packages only write a flag file or print a message.
- **Hijacked libraries.** npm and PyPI took the bad versions down; what can be downloaded today is the clean one, so these cannot be replayed.

Every one of these still counts against us in the 36%.

## In your own GitHub workflow

```yaml
- uses: actions/checkout@v4
- uses: houezo-juste-second/honeyclone@main
```

The step tests your repo in the sealed machine on your own runner and fails when the verdict is `CAUGHT`.

### On every pull request

An attacker does not need to be a stranger: a collaborator whose computer was attacked can push a commit that carries the attack, and everyone who pulls it and runs `npm install` is hit next. Copy [`docs/pull-request-check.yml`](docs/pull-request-check.yml) to `.github/workflows/honeyclone.yml`: every pull request is tested in the sealed machine before anyone installs it.

- The check turns red on `CAUGHT`. With `fail-on: suspect` it also blocks `SUSPECT` and `NOT TESTED`; by default those show as a warning.
- The run page lists **the files of the change that can run code** (npm scripts and lock files, `setup.py`, git hooks, `.vscode`, CI, build files, binaries), so a reviewer reads those first.
- It uses `pull_request`, never `pull_request_target`: a pull request from a fork runs with no secret and a read-only token, and its code only runs inside the sealed machine.

This repo's own workflow (`.github/workflows/ci.yml`) builds the machine on a GitHub runner and checks every trap at each change.

This repository holds no real malware: the traps are harmless and only "send" to reserved test addresses. See `SECURITY.md`.

## Running it

On Linux, or Windows with WSL 2 (tested on Windows 11, Ubuntu 24.04). Mac is not supported yet; Windows without WSL gets light mode (below).

In one command, every guard on:

```sh
curl -fsSL https://raw.githubusercontent.com/houezo-juste-second/honeyclone/main/install.sh | sh     # Linux, WSL
```
```powershell
irm https://raw.githubusercontent.com/houezo-juste-second/honeyclone/main/install.ps1 | iex           # Windows PowerShell
```

The Windows one sets up the sealed machine in WSL when it is there, light mode when it is not, and asks before it adds one line to your PowerShell profile. Nothing runs as administrator. Or step by step:

```sh
git clone https://github.com/houezo-juste-second/honeyclone && cd honeyclone
python3 honeyclone.py setup            # checks the computer, downloads the machine, gives it its own keys
python3 honeyclone.py setup --scanner  # the same, plus GuardDog for the reading step
python3 honeyclone.py setup --guards   # every guard at once: git clone, pull, merge, npm and the other tools
python3 honeyclone.py status           # what is on and ready on this computer
honeyclone https://github.com/<name>/<project>
```

### `git clone`, tested first

```sh
python3 honeyclone.py setup --git-guard   # bash and zsh (Linux, WSL)
# Windows PowerShell: add to your profile (notepad $PROFILE)
. "C:/path/to/honeyclone/tools/guard/git-guard.ps1"
```

Then, in any folder, `git clone <link>` tests the project before anything lands there:

| Verdict | What happens |
|---|---|
| CAUGHT | not cloned; `git clone --force <link>` clones anyway, after a warning |
| SUSPECT | the signs are shown, you are asked; `--force` skips the question |
| NOT TESTED | the reasons are shown, you are asked; `--force` skips the question |
| NOTHING SEEN | cloned |

Git then clones the very commit that was tested: if the project changed in between, the new folder is removed and you are told. Only `git clone` typed in a terminal is caught: other git commands and scripts are not touched. Skip the guard once with `command git clone` (bash, zsh) or `git.exe clone` (PowerShell). Remove it: `python3 honeyclone.py setup --git-guard-off`.

### `git pull` and `git merge`, tested first

An attacker does not need to be a stranger: a collaborator whose computer was attacked pushes a commit that carries the attack, and it lands in your folder with `git pull`. With the git guard on, `git pull` and `git merge` first fetch the commits (nothing changes in your folder), then:

- they change no file that can run code (manifests, lock files, build scripts, git hooks, editor and CI settings): git goes on at once. Ordinary code from someone else is tested anyway by the next `npm test`, `cargo build` or `make`, because the guards see the new commits;
- otherwise the version that arrives is tested in the sealed machine first: CAUGHT merges nothing (`--hc-force` merges anyway), SUSPECT and NOT TESTED ask.

The AI agents' hook does the same for an agent's `git pull` and `git merge`.

Every test runs all its passes by default. `--quick` stops after two clean passes when the reading found no sign and nothing hints at Windows, a Mac or a date: faster, less sure, and the answer says so.

### `npm install`, tested first

The moment code runs is `npm install`, `npm test` or `npm start`, not the clone. With the npm guard on, those commands run only once Honeyclone tested what they would run:

```sh
python3 honeyclone.py setup --npm-guard   # bash and zsh (Linux, WSL)
# Windows PowerShell: the same git-guard.ps1 line guards npm too
```

| Command | What is tested |
|---|---|
| `npm install`, `ci`, `update`, `rebuild`, `test`, `start`, `run ...` | this project, as a fresh clone would hold it (no `node_modules`) |
| `npm install <package>` (also `add`, `-g`) | the new packages, in a small project of their own |
| anything else (`view`, `ls`, `config`, `login` ...) | nothing: straight to npm |

CAUGHT stops npm (`--hc-force` runs it anyway; npm's own `--force` means something else). SUSPECT and NOT TESTED ask first. A version already tested is not tested again: `~/.honeyclone/verdicts.json` keeps NOTHING SEEN for 30 days and CAUGHT for good, so the second `npm install` of the same project starts at once. Skip the guard once with `command npm` (bash, zsh) or `npm.cmd` (PowerShell); remove it with `python3 honeyclone.py setup --npm-guard-off`.

### In VS Code

`editors/vscode/` is an extension: when you open a folder VS Code does not trust yet, it offers to test it in the sealed machine before you trust it (Restricted Mode keeps the folder's code off meanwhile). CAUGHT shows a red window and a button to close the folder; NOTHING SEEN a button to trust it. Install and settings: [`editors/vscode/README.md`](editors/vscode/README.md).

### Known malware, at once (OSV.dev)

Before the machine starts, every npm and Python package a project brings is checked against [OSV.dev](https://osv.dev), OpenSSF's public list of malicious packages (`MAL-...` entries). One already known answers CAUGHT in about a second, even when npm or PyPI has taken it down and it no longer downloads. `npm install <pkg>`, `pip install <pkg>` and `npx <pkg>` check it before anything is downloaded; with no version given, the version that would be installed is checked, so a library hijacked once is not blamed for its clean versions.

On our 300 npm and PyPI samples, the machine alone caught 96; with OSV, 270. Those samples were all published malware, which is why OSV knows them: OSV knows nothing of a new one, and the sealed machine stays the defence for those. A shared cache of NOTHING SEEN is not offered: anyone able to write "nothing seen" could vouch for their own malware.

### In the browser

`editors/browser/` is a Chrome and Edge extension. On an npm or PyPI package page it says when that version is known malware (OSV.dev) or was taken down; on a GitHub repository it shows an alert from the circles you trust, and a button that opens Honeyclone's page on your computer with the link filled in (the test starts only when you click). Install: [`editors/browser/README.md`](editors/browser/README.md).

### Without the sealed machine: light mode

On Windows without WSL (or a Mac, for now), `honeyclone light <folder | git link | npm:<pkg> | pypi:<pkg>>` runs with Python for Windows and runs nothing of the code: it checks the dependencies of the lock files (npm, yarn, pnpm, pip, uv, poetry) and named packages against known malware (OSV.dev), the exact version against the alerts of your circles, and reads the code for signs. The PowerShell guards switch to it by themselves when WSL is missing (or with `$env:HONEYCLONE_LIGHT = "1"`). The VS Code extension, the AI-agent hook and the MCP server use it too when there is no sealed machine. It catches known malware in seconds; a new one is at best SUSPECT from reading, because nothing is run: the answer says so.

### AI coding agents

Agents clone and install on their own. Two ways to put Honeyclone in their path (`python3 honeyclone.py setup --agent-guard` prints the exact settings to paste, and changes nothing itself):

| | What it does | For |
|---|---|---|
| A hook (`honeyclone.py agent claude` or `cursor`) | before each shell command of the agent, the code it would run (`git clone`, `npm install`, `pip install`, `npx`, `cargo build`, `make` ...) is tested: CAUGHT refuses the command and tells the agent why, SUSPECT and NOT TESTED make it ask the person | Claude Code (`PreToolUse` on Bash), Cursor (`beforeShellExecution`) |
| An MCP server (`honeyclone.py mcp`) | one tool, `honeyclone_test`, on a git link, a folder, `npm:<package>` or `pypi:<package>` | any MCP client: Claude Desktop, Claude Code, Cursor, Windsurf |

The hook never gives a permission the agent did not have: when nothing is seen it says nothing, and the agent's own rules apply.

### The other tools: npx, yarn, pnpm, pip, uv, cargo, go, forge, make

```sh
python3 honeyclone.py setup --tools-guard   # bash and zsh; PowerShell: the same git-guard.ps1 line
```

| Command | What is tested |
|---|---|
| `npx <pkg>`, `yarn dlx`, `pnpm dlx` | the package, installed AND its program run (`--help`), in the machine |
| `yarn`, `pnpm` (install, add, test, start, run ...) | as with npm |
| `pip install <pkg>`, `-r file`, `-e .`, `.` (also `python -m pip`) | the packages, or the project (its `setup.py` runs at install) |
| `uv pip install`, `uv add`, `uvx <pkg>`, `uv tool run` | the Python packages; `uv sync`, `run`, `build`: the project |
| `cargo build`, `check`, `test`, `run`, `bench` | the project: `build.rs` and macros run at build |
| `cargo install <crate>` | the crate, built in the machine (its `Cargo.lock` is made here first: that only lists versions) |
| `go test`, `run`, `generate` | the project (`go build` alone runs nothing) |
| `forge build`, `test`, `script`, `coverage` | the project (`ffi` can run programs) |
| `make` | the project: a Makefile runs any command |

A project is tested again only when something from someone else arrives: a file that can run code changed (manifests, lock files, build scripts, hooks, editor and CI settings), or commits written by another person came in with a pull or a merge. Your own edits and commits do not start a new test, so `npm test`, `cargo build` or `make` on your own work start at once. A git link given to pip, uv or cargo (`pip install git+https://...@v1.2`, `uv add git+...`, `cargo install --git URL --tag ...`) tests the repository at that version, as `git clone` does. A link to an archive or a local file is not tested: Honeyclone says so and asks.

`setup` names what is missing (KVM, QEMU, squashfs-tools, Node) with the command that installs it, and installs nothing as root. The machine is checked against the SHA-256 in `machine.json` before use, then its fake internet gets a certificate authority made on your computer, so no two copies share keys. What it contains and the licenses: `tools/release/NOTICE-MACHINE.md`.

To build the machine yourself instead: you need KVM (`/dev/kvm`), `qemu-system-x86_64`, `squashfs-tools`, `jq`, Python 3.12, Node 20 and/or 22, Go and Gno in `~/tools`.

```sh
# optional native toolchains (no root needed): C/C++ from the Ubuntu archive, Rust and Foundry from their official releases
bash tools/setup/ccdl.sh
bash tools/setup/rustdl.sh
python3 vm.py build        # builds ~/baitroom-vm/root.sq
python3 app.py             # then open http://127.0.0.1:8411
# optional, free: Datadog's GuardDog for the reading step (found in PATH, in ~/gd/bin, or HC_GUARDDOG)
python3 -m venv ~/gd && ~/gd/bin/pip install guarddog
# optional: circles you trust, so code they already alerted is answered in a second
export HC_EVM_ALERTS=<contract address>   # on Base Sepolia by default (HC_EVM_RPC to change the node)
export HC_CIRCLES=0x<owner>:<name>,0x<owner>:<name>
```

The contract, on a local chain (Foundry):

```sh
cd evm && forge test        # the same stories as the Gno tests, plus EAS
```

To put the contract on Base Sepolia with your own wallet (it signs; the page never sees a key):

```sh
cd evm && forge build && cd ..
python3 tools/deploy/base.py OUT      # writes OUT/deploy-base.html
cd OUT && python3 -m http.server 8771 # open http://localhost:8771/deploy-base.html
```

The page registers the alert format in EAS if nobody has yet, creates the contract, and prints the address for `site/config.js` and `HC_EVM_ALERTS`.

Gno, still supported (circles `g1<owner>:<name>`), on a local node:

```sh
bash tools/node.sh          # gnodev with throwaway keys
node tools/live.mjs         # the whole story with real transactions: circle, five witnesses, alert, challenge
cd gno && gno test ./...
```

The site is plain files: set the Base node, chain id and contract address in `site/config.js`, then serve `site/` from any static host.

## Limits, said plainly

- A sealed machine with no network cannot see code that only acts after a server answers. On real malware this is the main reason for a miss (see above): 40% of the harmful packages that could be judged were caught.
- A project that needs a tool the machine does not have is reported as partly tested, with the tool named.
- The machine is Linux on x86-64. The Windows and Mac passes fool scripts (JavaScript, Python), not compiled programs: a Windows or Mac program, or one built for ARM, is reported as `NOT TESTED`, with that reason.
- Two machines run at a time; a big project can take several minutes.
- Private repos stay on your computer: witnesses can only confirm what they can access.

## Principles

No admin key, no owner, no list of people for the whole world: readers choose the circles they believe. An alert names a version of code, never a person.

## License

Apache License 2.0 (see [LICENSE](LICENSE)): free to use, change and share, for any purpose, commercial included, with the copyright and license kept.
