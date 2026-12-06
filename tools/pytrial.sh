cd ~/br && export PATH=/usr/sbin:/usr/bin:/sbin:/bin
cp /mnt/c/Users/Juste13/honeyclone/guest.py ~/br/ && python3 vm.py build
python3 -u py_trial.py traps
python3 -u py_trial.py normal
echo "#### done"
