cd /mnt/c/Users/Juste13/honeyclone
echo "#### again" >> results-full.txt
BR_MACHINES=1 bash run.sh bash -c 'python3 vm.py build && python3 - <<"P"
import sys; sys.argv = ["x", "none"]
exec(open("full_trial.py").read().split("import sys\npart")[0])
go("TRAP", "waits then date then days", MORE["waits then date then days"], ["CAUGHT"])
go("SLEEP", "waits for an order", trial.SLEEPERS["waits for an order"], ["CAUGHT"])
for n in ("hello", "web server", "repeat every minute", "reads its own .env"):
    go("NORMAL", n, {**trial.NORMAL, **js.NORMAL}[n], ["NOTHING SEEN"])
for u in ("https://github.com/expressjs/cors",):
    r = vm.scan(u); show("REAL", u[19:], r, r["verdict"] != "CAUGHT")
    print("      ", [x.get("ran") for x in list(r["passes"].values())[:1]], [x["output"][-300:] for x in list(r["passes"].values())[:1]], flush=True)
P' >> results-full.txt 2>&1
echo "#### done2" >> results-full.txt
