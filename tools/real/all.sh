# Worm cases, normal projects (no false alert?), then every real sample. Log: ~/hc-samples/run.txt
rm -rf ~/brr && cp -r /mnt/c/Users/Juste13/baitroom ~/brr && cd ~/brr && export PATH=/usr/sbin:/usr/bin:/sbin:/bin
python3 vm.py build
echo "#### worm"
for c in worm "every shell" "husky lint"; do PYTHONPATH=. python3 -u hooks_trial.py "$c" | grep -E "^(  |!!)"; done
echo "#### normal"
python3 -u full_trial.py normal 2>&1 | grep -E "^(  |!!)"
echo "#### samples"
rm -f ~/hc-samples/results.jsonl
python3 -u tools/real/run.py
