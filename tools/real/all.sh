# Normal projects first (no false alert?), then every real sample. Log: ~/hc-samples/run.txt
rm -rf ~/brr && cp -r /mnt/c/Users/Juste13/baitroom ~/brr && cd ~/brr && export PATH=/usr/sbin:/usr/bin:/sbin:/bin
python3 vm.py build
echo "#### normal"
python3 -u full_trial.py normal 2>&1 | grep -E "^(  |!!)"
echo "#### samples"
rm -f ~/hc-samples/results.jsonl
python3 -u tools/real/run.py
