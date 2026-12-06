pkill -9 -f "qemu-system-x86_64"; pkill -f "tools/tools.sh"; sleep 1
cd ~ && setsid nohup bash /mnt/c/Users/Juste13/baitroom/tools/real/all.sh > ~/hc-samples/run.txt 2>&1 < /dev/null & disown
sleep 2; pgrep -af "all.sh" | grep -v pgrep
