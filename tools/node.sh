# Local Gno node with throwaway keys. Log: ~/bgnode.log
export PATH=$HOME/tools/go/bin:$HOME/go/bin:/usr/bin:/bin GNOROOT=$HOME/tools/gno
pkill gnodev; rm -rf ~/bg && cp -r /mnt/c/Users/Juste13/honeyclone/gno ~/bg && cd ~/bg
K=$HOME/bgkeys; mkdir -p $K; acc=()
for k in boss w0 w1 w2 w3 w4 a0 a1 a2 dev; do
  gnokey list -home $K | grep -q " $k " || printf 'x\nx\n' | gnokey add $k -home $K -insecure-password-stdin -quiet > /dev/null 2>&1
  acc+=(-add-account "$(gnokey list -home $K | grep " $k " | grep -o 'g1[a-z0-9]\{38\}')=100000000000ugnot")
done
gnokey list -home $K > ~/bgkeys.txt
exec gnodev local -home $K -no-web -no-watch "${acc[@]}" > ~/bgnode.log 2>&1
