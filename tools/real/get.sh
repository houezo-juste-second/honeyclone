# Brings the chosen samples (still encrypted ZIPs) into ~/hc-samples/repo. Never into Windows.
cd ~/hc-samples/repo || exit 1
python3 -I /mnt/c/Users/Juste13/honeyclone/tools/real/pick.py
split -l 40 ../pick.txt ../part.
for f in ../part.*; do GIT_TERMINAL_PROMPT=0 timeout 600 git -c core.hooksPath=/dev/null checkout HEAD -- $(cat $f) || echo "part failed $f"; done
rm -f ../part.*
echo "have $(find samples -name '*.zip' | wc -l) zips, $(du -sh samples | cut -f1)"
echo "#### done"
