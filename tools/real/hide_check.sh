unshare -Urnm sh -c '
for d in /mnt /run/WSL "$HOME/.config" "$HOME/bgkeys" "$HOME/hc-samples"; do
  if [ -d "$d" ]; then mount -t tmpfs -o size=1m,mode=000 none "$d" && echo "hidden $d" || echo "FAILED $d"; fi
done
ls /mnt 2>&1; ls "$HOME/.config" 2>&1 | head -2; ls "$HOME/baitroom-vm" | head -2; echo net: $(ip -o link | wc -l)'
