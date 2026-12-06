# Git, editor and AI agent traps. Arg: part of a case name.
rm -rf ~/brh && cp -r /mnt/c/Users/Juste13/honeyclone ~/brh && cd ~/brh && export PATH=/usr/sbin:/usr/bin:/sbin:/bin
python3 vm.py build
PYTHONPATH=. python3 -u hooks_trial.py "$@"
