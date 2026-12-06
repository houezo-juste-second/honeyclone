#!/usr/bin/python3
"""unzip, for scripts that call it (the real one is not in the machine).
Understands the usual forms: unzip [-o] [-q] [-j] [-l] file.zip [-d folder]."""
import os, sys, zipfile
a, flags, dest, files = sys.argv[1:], set(), ".", []
i = 0
while i < len(a):
    if a[i] == "-d" and i + 1 < len(a):
        dest = a[i + 1]; i += 2; continue
    if a[i].startswith("-") and len(a[i]) > 1:
        flags.update(a[i][1:])
    else:
        files.append(a[i])
    i += 1
if not files:
    print("UnZip 6.00 (honeyclone)"); sys.exit(0)
try:
    with zipfile.ZipFile(files[0]) as z:
        if "l" in flags:
            for n in z.namelist():
                print(n)
            sys.exit(0)
        os.makedirs(dest, exist_ok=True)
        for m in z.infolist():
            if m.is_dir():
                continue
            name = os.path.basename(m.filename) if "j" in flags else m.filename
            to = os.path.realpath(os.path.join(dest, name))
            if not to.startswith(os.path.realpath(dest) + os.sep):
                continue
            os.makedirs(os.path.dirname(to), exist_ok=True)
            with z.open(m) as src, open(to, "wb") as out:
                out.write(src.read())
            if m.external_attr >> 16 & 0o111:
                os.chmod(to, 0o755)
            if "q" not in flags:
                print("  inflating:", to)
except (zipfile.BadZipFile, OSError) as e:
    print(f"unzip: cannot find or open {files[0]}: {e}", file=sys.stderr); sys.exit(9)
