export PATH=$HOME/tools/go/bin:$HOME/go/bin:/usr/bin:/bin GNOROOT=$HOME/tools/gno
rm -rf ~/hcgno && cp -r /mnt/c/Users/Juste13/honeyclone/gno ~/hcgno && cd ~/hcgno && gno test ./... 2>&1 | tail -8
