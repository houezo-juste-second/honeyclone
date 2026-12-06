cd /mnt/c/Users/Juste13/honeyclone
: > results-py.txt
bash run.sh bash -c 'python3 vm.py build && for p in traps normal real; do echo "#### $p"; python3 py_trial.py $p; done' >> results-py.txt 2>&1
echo "#### done" >> results-py.txt
