rm -rf ~/br && cp -r /mnt/c/Users/Juste13/honeyclone ~/br && cd ~/br && export PATH=/usr/sbin:/usr/bin:/sbin:/bin
python3 vm.py build
echo "#### traps"
python3 -u full_trial.py traps 2>&1 | grep -E '^(  |!!)'
echo "#### normal"
python3 -u full_trial.py normal 2>&1 | grep -E '^(  |!!)'
echo "#### real"
PYTHONPATH=. python3 -u tools/real.py https://github.com/houezo-juste-second/sesame https://github.com/antfu/ni https://github.com/arcanis/clipanion https://github.com/OpenZeppelin/ethernaut https://github.com/pallets/click
echo "#### done"
