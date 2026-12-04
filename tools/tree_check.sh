cd ~/br && python3 -c "
import fetch, tempfile, subprocess, os
d = tempfile.mkdtemp(); subprocess.run(['git','clone','-q','--depth','1','https://github.com/jonschlinkert/is-odd', d+'/c'], check=True)
a = fetch.from_folder(d+'/c', d+'/a.tar')['tree']; b = fetch.from_git('https://github.com/jonschlinkert/is-odd', d+'/b.tar')['tree']
print('folder', a, 'github', b, 'SAME' if a == b else 'DIFFERENT')"
