# One after the other, so machines never fight for the 4 processors:
# build, toolbox trial (Bun, Deno), worm cases, then every real sample.
# Log: ~/hc-samples/run.txt
rm -rf ~/brr && cp -r /mnt/c/Users/Juste13/honeyclone ~/brr && cd ~/brr && export PATH=/usr/sbin:/usr/bin:/sbin:/bin
python3 vm.py build || exit 1
echo "#### tools"
PYTHONPATH=. python3 -u tools/tools_trial.py
echo "#### worm"
for c in worm "every shell" registry shim; do PYTHONPATH=. python3 -u hooks_trial.py "$c" | grep -E "^(  |!!)"; done
echo "#### normal"
python3 -u full_trial.py normal 2>&1 | grep -E "^(  |!!)"
echo "#### samples"
rm -f ~/hc-samples/results.jsonl
python3 -u tools/real/run.py
