#!/usr/bin/env python3
"""Copy gno/ to OUT with every honeyclone path moved under another namespace.

On public Gno networks a name like gno.land/r/honeyclone must be registered
first. Any account may always deploy under its own address, so the usual call is
    python3 tools/deploy/retarget.py g1yourAddress... /tmp/hc-deploy
which gives gno.land/p/<addr>/honeyclone/witness, gno.land/r/<addr>/honeyclone/alerts
and gno.land/r/<addr>/honeyclone/gate. A registered name works the same way.
Then run `gno test ./...` in OUT and deploy with the commands it prints."""
import os, re, shutil, sys

if len(sys.argv) != 3:
    sys.exit(__doc__)
ns, out = sys.argv[1], sys.argv[2]
if not re.fullmatch(r"g1[0-9a-z]{38}|[a-z][a-z0-9_]{2,40}", ns):
    sys.exit("namespace: a g1 address (40 characters) or a registered name")
src = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "gno")
if os.path.exists(out):
    sys.exit(f"{out} exists; give a new folder")
shutil.copytree(src, out)
n = 0
for root, _, files in os.walk(out):
    for f in files:
        if not f.endswith((".gno", ".toml")):
            continue
        p = os.path.join(root, f)
        s = open(p, encoding="utf-8").read()
        t = re.sub(r"gno\.land/([pr])/honeyclone/", rf"gno.land/\1/{ns}/honeyclone/", s)
        if t != s:
            open(p, "w", encoding="utf-8", newline="\n").write(t); n += 1
print(f"{n} files moved to gno.land/{{p,r}}/{ns}/honeyclone/ in {out}")
print("\nDeploy in this order (the key is yours; add -chainid and -remote of the network):")
for kind, name in (("p", "witness"), ("r", "alerts"), ("r", "gate")):
    print(f"  gnokey maketx addpkg -pkgdir {out}/{kind}/{name} -pkgpath gno.land/{kind}/{ns}/honeyclone/{name} "
          f"-gas-fee 10000000ugnot -gas-wanted 200000000 -broadcast -chainid CHAIN -remote RPC KEYNAME")
print(f"\nThen in site/config.js: alerts: \"gno.land/r/{ns}/honeyclone/alerts\", plus rpc and chainId.")
