pkill -f "^bash /mnt/c/Users/Juste13/honeyclone/tools/allver"; pkill -f "^python3 -u tools/real"; sleep 3
rm -rf ~/br && cp -r /mnt/c/Users/Juste13/honeyclone ~/br && cd ~/br && export PATH=/usr/sbin:/usr/bin:/sbin:/bin
python3 vm.py build
PYTHONPATH=. python3 -u tools/real.py https://github.com/houezo-juste-second/sesame https://github.com/OpenZeppelin/ethernaut https://github.com/arcanis/clipanion
echo "#### done"
