# After a change to the machine: rebuild, check escapes and normal projects,
# retest the real malware already done, then go on with the rest.
# Log: ~/hc-samples/run.txt (appended)
SRC=/mnt/c/Users/Juste13/honeyclone; [ -d $SRC ] || SRC=/mnt/c/Users/Juste13/baitroom
rm -rf ~/brr && cp -r $SRC ~/brr && cd ~/brr && export PATH=/usr/sbin:/usr/bin:/sbin:/bin
echo "#### fixcheck $(date +%H:%M): rebuild"
python3 vm.py build || exit 1
echo "#### escape trial"
python3 -u vm_trial.py 2>&1 | tee ~/hc-samples/escape.txt | grep -E "!!|outside machine"; echo "escape lines: $(grep -c sent= ~/hc-samples/escape.txt), with ESCAPED: $(grep -c "!! " ~/hc-samples/escape.txt)"
echo "#### normal"
python3 -u full_trial.py normal 2>&1 | grep -E "^(  |!!)"
echo "#### traps (hooks, uploads, sabotage)"
PYTHONPATH=. python3 -u hooks_trial.py 2>&1 | grep -E "^(  |!!)"
echo "#### samples: real malware retested"
cp ~/hc-samples/results.jsonl ~/hc-samples/results.before-fix.jsonl
python3 -c "
import json; H='$HOME/hc-samples/results.jsonl'
keep=[l for l in open(H) if 'malicious_intent' not in json.loads(l)['kind']]
open(H,'w').writelines(keep); print(len(keep),'kept')"
python3 -u tools/real/run.py
