cd ~/hc-samples/repo || exit 1
: > ../probe.txt
for p in npm/compromised_lib pypi/malicious_intent npm/malicious_intent; do grep "^samples/$p/" ../list.txt | grep "/2026-" | head -1 >> ../probe.txt; done
cat ../probe.txt
GIT_TERMINAL_PROMPT=0 timeout 200 git -c core.hooksPath=/dev/null checkout HEAD -- $(cat ../probe.txt)
echo checkout $?
python3 -I - <<"P"
import zipfile
for p in open("../probe.txt").read().split():
    z = zipfile.ZipFile(p)
    print(p.split("/")[-1], "encrypted" if z.infolist()[0].flag_bits & 1 else "plain", [(i.filename, i.file_size) for i in z.infolist()][:8])
P
