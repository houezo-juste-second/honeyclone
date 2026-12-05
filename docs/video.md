# Demo video script (about 3 minutes)

Record the screen at 1920x1080. Narration in English, slow and plain. Each scene says what is on screen, then the words.

## 1. The problem (0:00 to 0:25)

Screen: a fake job offer message with "please clone and run our test task".

> A recruiter sends you a repo. You run npm install. Your SSH key and your wallet seed are gone. This is happening to developers right now, and antivirus does not see it, because it is just JavaScript.

## 2. Test it in Honeyclone (0:25 to 1:15)

Screen: the Honeyclone app at 127.0.0.1:8411. Paste the demo trap folder `~/br-demo/take-home-task` (made by `tools/demo.py`, harmless), click Test.

> Honeyclone opens the repo in a throwaway machine with no network card. Its home folder is full of bait: an SSH key, a wallet seed, cloud keys, a browser login. All fake.

Screen: the steps fill in; the sealed machine view shows the code.

> Inside, it acts like an ordinary developer: install, test, start the server, VS Code tasks. JavaScript, Python, Go, C, Rust, Solidity. And it runs everything again at future dates, because some traps wait.

Screen: the verdict turns to CAUGHT: read:.config/wallet/seed.txt.

> Caught. This version read the wallet seed and tried to send it out. There is no "safe" answer, ever: only caught, nothing seen, or not tested.

## 3. A normal project (1:15 to 1:35)

Screen: test a real ordinary project (for example antirez/kilo). NOTHING SEEN.

> An ordinary project compiles and passes its tests. Nothing seen, and no false alert.

## 4. Three witnesses on Gno (1:35 to 2:25)

Screen: the witness desk of the public site, Adena connected. Paste the line from "Copy for witnesses", click Lock my answer, Adena asks to sign.

> One test is not proof. Witnesses of a circle test the same version on their own computers. Each one locks a sealed answer with a bond, so nobody can copy the others.

Screen: open the answers, count them. The alert appears in red in Last alerts.

> When three sealed answers match, the alert is written on Gno. No owner, no admin, nobody can erase it. A wrong alert can be challenged before three arbiters.

## 5. Anyone can check (2:25 to 2:50)

Screen: paste the GitHub link in "Ask the chain". The red Alert answer.

> Before you open a repo, ask the chain. And other realms can refuse that code too: here, a hackathon desk refuses the project.

Screen: gate realm refusing Submit ("blocked: a circle has an alert about this code").

## 6. End (2:50 to 3:00)

Screen: the site home.

> Honeyclone. Test the code, not the person.

## Before recording

- The demo folders `~/br-demo/take-home-task` (trap) and `~/br-demo/clean-lib` (normal) are made by `tools/demo.py` when the app starts.
- Use only harmless trap repos (they send fake secrets to 192.0.2.x, an address that exists nowhere).
- Close other programs: the machine needs about 2 GB of memory.
- Do every step once before recording, so the package cache is warm and the test is fast.
