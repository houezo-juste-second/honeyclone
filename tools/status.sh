uptime
ss -tnp 2>/dev/null | grep -i python | head
ls -la /proc/$(pgrep -f tools/real/run.py | head -1)/fd 2>/dev/null | grep -v 'pipe\|null\|pts' | tail -5
