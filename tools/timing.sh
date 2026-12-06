rm -rf ~/brt && cp -r /mnt/c/Users/Juste13/honeyclone ~/brt && cd ~/brt && export PATH=/usr/sbin:/usr/bin:/sbin:/bin
python3 vm.py build
PYTHONPATH=. python3 -u tools/timing.py "${1:-https://github.com/houezo-juste-second/sesame}"
echo "#### done"
