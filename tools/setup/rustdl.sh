set -e
mkdir -p ~/tools/rustdl && cd ~/tools/rustdl
V=1.100.1; T=x86_64-unknown-linux-gnu
for p in rustc cargo rust-std; do
  f=$p-$V-$T.tar.xz
  curl -sSfO https://static.rust-lang.org/dist/$f
  curl -sSfO https://static.rust-lang.org/dist/$f.sha256
  sha256sum -c $f.sha256
done
rm -rf ~/tools/rust && mkdir -p ~/tools/rust
for p in rustc cargo rust-std; do
  rm -rf x && mkdir x && tar -xJf $p-$V-$T.tar.xz -C x
  bash x/$p-$V-$T/install.sh --prefix=$HOME/tools/rust --disable-ldconfig > /dev/null
done
rm -rf x
~/tools/rust/bin/rustc --version; ~/tools/rust/bin/cargo --version; du -sh ~/tools/rust
echo "#### rust done"
mkdir -p ~/tools/foundrydl && cd ~/tools/foundrydl
curl -sSfLO https://github.com/foundry-rs/foundry/releases/download/stable/foundry_stable_linux_amd64.tar.gz
curl -sSfL https://api.github.com/repos/foundry-rs/foundry/releases/tags/stable -o rel.json
python3 - <<'P'
import json, hashlib
r = json.load(open("rel.json"))
a = [x for x in r["assets"] if x["name"] == "foundry_stable_linux_amd64.tar.gz"][0]
got = "sha256:" + hashlib.sha256(open("foundry_stable_linux_amd64.tar.gz", "rb").read()).hexdigest()
print("github digest", a.get("digest"), "| ours", got, "| match", a.get("digest") == got)
P
rm -rf ~/tools/foundry && mkdir -p ~/tools/foundry && tar -xzf foundry_stable_linux_amd64.tar.gz -C ~/tools/foundry
ls ~/tools/foundry; ~/tools/foundry/forge --version | head -1
echo "#### done"
