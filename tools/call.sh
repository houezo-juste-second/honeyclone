# call.sh key realm coins Func args...
export PATH=$HOME/go/bin:/usr/bin:/bin
k=$1 r=$2 c=$3 f=$4; shift 4; a=(); for x in "$@"; do a+=(-args "$x"); done
[ "$c" != 0 ] && a+=(-send "${c}ugnot")
printf 'x\n' | gnokey maketx call -home $HOME/bgkeys -insecure-password-stdin -pkgpath gno.land/r/honeyclone/$r -func "$f" "${a[@]}" -gas-fee 1000000ugnot -gas-wanted 60000000 -max-deposit 50000000ugnot -broadcast -chainid dev -remote 127.0.0.1:26657 $k 2>&1
