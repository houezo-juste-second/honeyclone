# Native languages trial (C, C++, Rust, Foundry). Arg: all, fake, real, or part of a case name.
rm -rf ~/brn && cp -r /mnt/c/Users/Juste13/honeyclone ~/brn && cd ~/brn && export PATH=/usr/sbin:/usr/bin:/sbin:/bin
python3 vm.py build
PYTHONPATH=. python3 -u native_trial.py "${1:-all}"
echo "#### done"
