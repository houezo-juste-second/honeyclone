pkill -f "tools/real/all.sh"; pkill -f "tools/real/run.py"; sleep 1; pkill -f "^qemu-system"; sleep 1
pgrep -af "run.py|qemu-system" | grep -v pgrep
for t in unzip zip xz bzip2 gzip jq file ps tr cut sort awk mv ln touch du df wc xargs basename dirname readlink stat sha256sum mktemp kill pkill nohup perl; do printf "%s=%s " $t "$(command -v $t || echo NO)"; done; echo
