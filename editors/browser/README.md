# Honeyclone for Chrome and Edge

Before you install or clone, where you find the code:

| Page | What you see |
|---|---|
| a package on npmjs.com or pypi.org | red: the version that would be installed is known malware (OSV.dev); orange: the registry took it down; otherwise a small note "not known as malware" (that is not a test of what it does) |
| a repository on github.com | red: a circle you trust has an alert on Base about this exact version; and a button **Test it before cloning** that opens Honeyclone's page on your computer with the link filled in |

The button only fills the link: the test starts when you click "Test it" on your own computer's page, never from a web page. Everything from the network is shown as plain text.

## Install (unpacked)

1. Open `chrome://extensions` (or `edge://extensions`) and turn on **Developer mode**.
2. **Load unpacked** and choose this folder (`editors/browser`).
3. Optional, in the extension's options: the circles you trust, the Base node, the alerts contract, the address of Honeyclone's page (default `http://127.0.0.1:8411/`).

It asks OSV.dev, the npm and PyPI registries, GitHub's API and the Base node, and nothing else.
