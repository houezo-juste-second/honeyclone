# Restart only the sample run (run.py skips samples already done) with the
# current host-side code. Stop the old run first with tools/stop_real.sh.
cp /mnt/c/Users/Juste13/honeyclone/fetch.py ~/brr/fetch.py
cd ~/brr && export PATH=/usr/sbin:/usr/bin:/sbin:/bin
echo "#### resumed $(date +%H:%M) with lasting npm cache" >> ~/hc-samples/run.txt
setsid nohup python3 -u tools/real/run.py >> ~/hc-samples/run.txt 2>&1 < /dev/null & disown
sleep 5; ps -eo pid,args | grep "real/run.py" | grep -v grep
