cd /mnt/c/Users/Juste13/honeyclone
: > results-regress.txt
bash run.sh bash -c 'python3 vm.py build && for p in traps sleep normal badnpm escape; do echo "#### $p"; python3 full_trial.py $p; done' >> results-regress.txt 2>&1
echo "#### done" >> results-regress.txt
