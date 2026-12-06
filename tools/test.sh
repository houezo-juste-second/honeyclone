export PATH=$HOME/tools/go/bin:$HOME/go/bin:/usr/bin:/bin GNOROOT=$HOME/tools/gno
rm -rf ~/bg && cp -r /mnt/c/Users/Juste13/honeyclone/gno ~/bg && cd ~/bg
for d in p/witness r/alerts r/gate; do
  echo "== $d"; gno lint ./$d 2>&1 | head -12
  timeout 250 gno test -v ./$d 2>&1 | grep -E '^---|^ok|^FAIL|^got|panic:|\.gno:|expected|\?' | cut -c1-240 | head -30
done
