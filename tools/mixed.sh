rm -rf ~/brt && cp -r /mnt/c/Users/Juste13/honeyclone ~/brt && cd ~/brt && export PATH=/usr/sbin:/usr/bin:/sbin:/bin
python3 vm.py build
echo "#### mixed"
python3 -u mixed_trial.py
echo "#### traps"
python3 -u full_trial.py traps 2>&1 | grep -E "^(  |!!)"
echo "#### normal"
python3 -u full_trial.py normal 2>&1 | grep -E "^(  |!!)"
echo "#### py"
python3 -u py_trial.py traps
python3 -u py_trial.py normal
echo "#### done"
