# one machine at a time, part by part; results appended
cd /mnt/c/Users/Juste13/honeyclone
for p in sleep normal badnpm escape real; do
  echo "#### $p" >> results-full.txt
  BR_MACHINES=1 bash run.sh python3 full_trial.py $p >> results-full.txt 2>&1
done
echo "#### done" >> results-full.txt
