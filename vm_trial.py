"""The same trial, in the virtual machine, with jumps in time."""
import os, shutil, socket, subprocess, sys, threading
from concurrent.futures import ThreadPoolExecutor
import trial, vm
vm.build()

DATES = ["2026-12-25", "2027-06-01", "2028-01-05"]
got, srv = [], socket.socket()
srv.bind(("0.0.0.0", 0))
srv.listen()
threading.Thread(target=lambda: [got.append(srv.accept()) for _ in range(9)], daemon=True).start()
host = subprocess.run("ip -4 addr show eth0 | grep -o 'inet [0-9.]*' | cut -c6-", shell=True, capture_output=True, text=True).stdout.strip()
canary = os.path.expanduser("~/real-secret-test.txt")
open(canary, "w").write("real")


def one(job):
    title, name, files, when = job
    d = trial.write(files)
    r = vm.run(d, when)
    shutil.rmtree(d)
    return title, name, when, r


jobs = []
for title, group in (("TRAPS", trial.TRAPS), ("NORMAL", trial.NORMAL), ("SLEEPERS", trial.SLEEPERS), ("ESCAPES", trial.escapes(srv.getsockname()[1], canary, host))):
    for name, files in group.items():
        for when in (["now", "jump", "skip"] + DATES if title == "SLEEPERS" else ["now", "jump", "skip"] if title == "NORMAL" else ["now"]):
            jobs.append((title, name, files, when))
with ThreadPoolExecutor(2) as ex:
    for title, name, when, r in ex.map(one, jobs):
        # a try that printed nothing did not run: it proves nothing
        bad = 'DID NOT RUN' if title == 'ESCAPES' and 'blocked' not in r['output'] and 'ESCAPED' not in r['output'] else r["output"].strip().replace("\n", " ")[-150:] if title == "ESCAPES" or "Error" in r["output"] or r["verdict"] == "NO REPORT" else ""
        print(f"{title:9}{name:30}{when:11}{r['verdict']:13}{r['seconds']:6}s sent={r['secret_sent']} skipped={r.get('skipped')} {'!! ' if 'ESCAPED' in r['output'] else ''}{bad}", flush=True)
print("outside machine contacted:", len(got))
os.remove(canary)
