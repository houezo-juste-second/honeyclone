cd ~/brt2 && export PATH=/usr/sbin:/usr/bin:/sbin:/bin HC_IMAGE=$HOME/baitroom-vm/root2.sq
python3 - <<'P'
import subprocess, vm, os
real = subprocess.run
def run(a, **k):
    if a and a[0] == "go":
        print("cwd", k.get("cwd"), os.path.isdir(k.get("cwd") or "."), "proc cwd ok?", os.path.exists("/proc/self/cwd"), flush=True)
        print(os.listdir(k["cwd"])[:5], flush=True)
    return real(a, **k)
subprocess.run = run
try: vm.build()
except Exception as e: print("ERR", e)
P
