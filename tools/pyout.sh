rm -rf ~/br && cp -r /mnt/c/Users/Juste13/honeyclone ~/br && cd ~/br && export PATH=/usr/sbin:/usr/bin:/sbin:/bin
PYTHONPATH=. python3 -u tools/pyout.py https://github.com/pallets/click
echo "#### done"
