# What is inside the ready-made machine (root.sq)

A read-only Linux root folder, booted by QEMU with no network. Honeyclone
runs unknown code in it, among fake secrets. `python3 honeyclone.py setup`
downloads it, checks its SHA-256 against `machine.json`, then makes its
certificate authority again on your computer: the keys in this file are never
the ones you use.

It contains free software, copied unchanged from Ubuntu 24.04 and from the
official releases of each project. Its sources are public:

| Part | License | Source |
|---|---|---|
| Linux kernel (in the repo, `tools/ci/kernel`) | GPL 2 | https://github.com/microsoft/WSL2-Linux-Kernel (tag linux-msft-wsl-6.18.58.1) |
| bash, dash, coreutils, grep, sed, findutils, tar, gzip, xz, git, curl, wget, openssl, jq, file, procps, iproute2, mawk, glibc and other base libraries | GPL / LGPL / MIT / Apache 2.0 / BSD (per package) | Ubuntu 24.04 source packages: `apt-get source <package>`, or https://launchpad.net/ubuntu/noble |
| Python 3.12 | PSF License | https://www.python.org/downloads/source/ |
| Node.js 20 and 22, npm | MIT and others (see each `LICENSE`) | https://github.com/nodejs/node |
| Go | BSD 3-Clause | https://go.dev/dl/ |
| Gno (`gno` and its standard libraries) | GNO Network General Public License | https://github.com/gnolang/gno |
| gcc, g++, make, cmake (when present) | GPL 3 with runtime exception / BSD | Ubuntu 24.04 source packages |
| Rust (when present) | MIT / Apache 2.0 | https://github.com/rust-lang/rust |
| Foundry (when present) | MIT / Apache 2.0 | https://github.com/foundry-rs/foundry |
| Honeyclone's own files (guest.py, room.py, osfake/, shims) | as the Honeyclone repo | https://github.com/houezo-juste-second/honeyclone |

The machine holds no real secret: every key, token and wallet in it is fake,
and the people named in it do not exist.
