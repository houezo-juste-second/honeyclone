# Demo video: script and shot list (2:45; the hackathon limit wins if shorter)

One idea, said three times: **git clone, tested first.** The viewer should
remember a terminal refusing to clone a repo that tried to steal, and a chain
that keeps the proof.

- Screen 1920x1080, 30 or 60 fps. Narration in English, slow, plain.
- Two sources only: the **title cards** (`docs/video/cards.html`, full screen,
  arrow key for each step) and **Windows Terminal** (PowerShell), plus the
  public site for the Gno scene.
- Waits are sped up in editing, with a small `×8` label on screen: never hide
  that a test takes time, never fake a result.

## Scenes

| # | Time | Screen | Narration |
|---|---|---|---|
| 1 | 0:00-0:10 | **Card 1**: the recruiter's message, then "That repo is the attack." | *"Thanks for applying. Please clone our take-home task and run npm install." This message is how developers lose their keys and their wallets.* |
| 2 | 0:10-0:40 | **Terminal.** Type `git clone C:\Users\Juste13\hc-demo\take-home-task`. Signs appear in yellow at 3 s and 8 s (keep real speed), machine runs (×8), red **CAUGHT** badge, 4 fake secrets listed, red **Not cloned.** | *I type git clone, like every day. Before anything lands on my disk, Honeyclone reads the code: two warning signs. Then it runs the project in a sealed machine full of fake secrets. Caught: it read the SSH key, the wallet seed, the cloud keys, and tried to send them out. And git refused to clone it.* |
| 3 | 0:40-0:52 | **Card 2**: "Installing code runs it." | *Installing code runs it. Antivirus often sees plain JavaScript and stays quiet. So we don't guess from the code: we watch what it does.* |
| 4 | 0:52-1:15 | **Card 3**, steps 0, 1, 2 one by one, then the three outcomes. | *Three layers. Has a circle of witnesses already caught this exact code on Gno? Then it's refused in one second. Next, we read it without running it: signs, never proof. Then the sealed machine: no network card, six passes, as if on Windows, as if on a Mac, and at dates in the future, because some traps wait.* |
| 5 | 1:15-1:27 | **Card 4**: the honeycomb lights up. | *Inside lives a made-up developer, drawn again for every test, so malware can't learn what Honeyclone looks like. Every secret is fake. Touch one and send it out: caught.* |
| 6 | 1:27-1:45 | **Terminal.** `git clone C:\Users\Juste13\hc-demo\pretty-logger`: yellow **SUSPECT**, the two signs, the question "Clone it anyway? [y/N]", answer `n`. Then cut to `git clone C:\Users\Juste13\hc-demo\invoice-utils` already finished: green **NOTHING SEEN**, "Cloned into invoice-utils". | *When nothing is stolen but the code still does strange things, you see why, and you decide. An ordinary library? Nothing seen, and git clones the exact commit that was tested. If the repo changes in between, the clone is dropped.* |
| 7 | 1:45-2:00 | **Card 5**: the numbers count up. | *We ran real malicious packages from npm, PyPI and VS Code extensions, only inside the sealed machine. Most misses wait for orders from a server that is already dead, and we count every miss against us.* |
| 8 | 2:00-2:30 | **Card 6**, then **the public site**: the alert in red in "Last alerts", then paste the repo link in "Ask the chain" -> red answer. | *One test is not proof. Witnesses test the same commit on their own computers and lock sealed answers with a bond. When three match, the alert is written on Gno: no owner, no admin, and it can be challenged. Before you clone, anyone can ask the chain.* |
| 9 | 2:30-2:45 | **Card 7**: logo, "Test the code, not the person." | *Honeyclone. Free, on Linux and Windows. git clone, tested first.* |

## Before recording

1. **Let the long test series finish first**, and close other programs: two machines need about 3 GB of memory.
2. Update the numbers of card 5 (`RESULTS` at the bottom of `cards.html`) from the last full run.
3. The demo repos, harmless (their "theft" goes to `*.example`, a name that exists nowhere):
   `python tools/video_demo.py C:\Users\Juste13\hc-demo`
   **Never run npm install in take-home-task.**
4. A clean terminal:
   - Windows Terminal, PowerShell, font size 22, dark theme, window maximized.
   - `. "C:/Users/Juste13/honeyclone/tools/guard/git-guard.ps1"` then `cd $env:TEMP; mkdir demo-video; cd demo-video; cls`
   - Optional short prompt: `function prompt { "PS> " }`
5. Rehearse each clone once, so packages are cached and timings are steady; delete the cloned folders after.
6. For scene 8, the demo circle on Onyx needs its witnesses and an alert. If it is not ready, record scene 8 on a local node (`bash tools/node.sh`, then `node tools/live.mjs`) and say "on a local Gno node" on screen.

## Recording and editing (free tools)

- **Record**: OBS Studio (free). Scene 1: display capture. Output 1920x1080, MP4, 30 fps.
  Or Windows' own Snipping Tool video mode for single takes.
- **Voice**: record it separately with a headset microphone, in a quiet room, sentence by sentence; redo any sentence you stumble on. Speak slower than feels natural.
- **Edit**: Clipchamp (built into Windows 11, free) or DaVinci Resolve (free).
  - Speed up only the machine waits, with a `×8` label.
  - Auto-captions on (Clipchamp: "Captions"), checked by hand.
  - Very quiet background music from a royalty-free library, or none.
  - Zoom in (120 to 150%) on the terminal at the verdict lines of scenes 2 and 6.
- **Check before sending**: watch it once with sound off (do the captions tell the story?), once on a phone (is the terminal text readable?).
