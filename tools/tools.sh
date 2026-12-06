# Trial of the toolbox on a second image, so the long sample run is not disturbed.
rm -rf ~/brt2 && cp -r /mnt/c/Users/Juste13/honeyclone ~/brt2 && cd ~/brt2 && export PATH=/usr/sbin:/usr/bin:/sbin:/bin HC_IMAGE=$HOME/baitroom-vm/root2.sq
python3 vm.py build && PYTHONPATH=. python3 -u tools/tools_trial.py "$@"
