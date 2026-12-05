cd ~/br && export PATH=/usr/sbin:/usr/bin:/sbin:/bin
python3 vm.py build
python3 -u honeyclone.py https://github.com/houezo-juste-second/sesame | tail -4
python3 -c "
import json,re; r=json.load(open('last-scan.json')); o=re.sub(r'\x1b\[[0-9;]*m','',list(r['passes'].values())[0]['output'])
print('groupBy error:', 'groupBy' in o); print('\n'.join(l for l in o.splitlines() if re.search(r'Test Files|Tests |failed|passed', l))[-800:])"
echo "#### JS traps and normal projects on Node 22"
python3 -u full_trial.py traps 2>&1 | grep -E 'TRAP|SLEEP' | grep -v '^  .*(ssh|wallet|VS Code|base64|own enc|DNS|background|spaces|script calls|copies browser,)' 
python3 -u full_trial.py normal
echo "#### done"
