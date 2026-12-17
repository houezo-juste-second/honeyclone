# Prepares a release of the ready-made machine. Publishes NOTHING: it prints
# the command to run once the owner says so. Run from the Honeyclone folder, in WSL.
#   bash tools/release/image.sh machine-2026-12-10
set -e
TAG=${1:?give a tag, like machine-2026-12-10}
OUT=$PWD/dist/$TAG
mkdir -p "$OUT"
HC_VM_DIR="$OUT" HC_KERNEL="$PWD/tools/ci/kernel" python3 vm.py build
rm -f "$OUT/kernel"   # the kernel ships in the repo (tools/ci/kernel)
# Smaller to download: packed again with xz. setup unpacks it and packs it with
# its own keys, so the strong compression never slows the tests.
mkdir -p "$OUT/xz" && unsquashfs -q -n -d "$OUT/xz/root" "$OUT/root.sq" >/dev/null
mksquashfs "$OUT/xz/root" "$OUT/xz/root.sq" -noappend -all-root -quiet -comp xz -b 1M -Xbcj x86 >/dev/null
mv "$OUT/xz/root.sq" "$OUT/root.sq" && rm -rf "$OUT/xz"
cp tools/release/NOTICE-MACHINE.md "$OUT/"
python3 - "$OUT/root.sq" "$TAG" <<'PY'
import hashlib, json, os, sys
path, tag = sys.argv[1:]
h = hashlib.sha256(open(path, "rb").read()).hexdigest()
spec = json.load(open("machine.json"))
spec["root.sq"] = {"url": f"https://github.com/houezo-juste-second/honeyclone/releases/download/{tag}/root.sq",
                   "sha256": h, "size": os.path.getsize(path), "tag": tag}
json.dump(spec, open("machine.json", "w"), indent=2)
print("machine.json updated:", h, os.path.getsize(path) >> 20, "MB")
PY
echo
echo "Ready in $OUT. Nothing is published. When the owner says so:"
echo "  gh release create $TAG $OUT/root.sq $OUT/NOTICE-MACHINE.md --title \"Sealed machine $TAG\" --notes-file tools/release/NOTICE-MACHINE.md"
