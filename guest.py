#!/usr/bin/python3
"""First program of the virtual machine. Sets the bait, runs the unknown code
as an ordinary user, writes one JSON line on the second serial port, stops."""
import os, sys
os.environ["PATH"] = "/usr/sbin:/usr/bin:/sbin:/bin"
sys.path.insert(0, "/")
import ctypes, json, resource, shutil, signal, subprocess, time
import room, skip, socket

libc = ctypes.CDLL(None, use_errno=True)


def mount(what, where, kind, flags=0, data=b""):
    if libc.mount(what.encode(), where.encode(), kind.encode(), flags, data or None):
        raise OSError(ctypes.get_errno(), where)


def drop(sock):
    os.setsid()
    resource.setrlimit(resource.RLIMIT_NPROC, (200, 200))
    os.setgroups([])
    os.setgid(1000)
    os.setuid(1000)
    libc.prctl(38, 1, 0, 0, 0)  # can never gain rights again
    room.only_internet_sockets()
    if sock:
        skip.install(sock)


def awake():
    """Processes of the unknown code that still run."""
    n = []
    for p in os.listdir("/proc"):
        try:
            if p.isdigit() and os.stat(f"/proc/{p}").st_uid == 1000 and open(f"/proc/{p}/stat").read().rsplit(")", 1)[1].split()[0] != "Z":
                n.append(int(p))
        except (OSError, IndexError):
            pass
    return n


def main():
    mount("proc", "/proc", "proc", 0, b"hidepid=2")
    if not os.path.exists("/dev/vdb"):
        mount("dev", "/dev", "devtmpfs")
    for d in os.listdir("/dev"):  # leave only harmless devices to the code
        if d not in ("null", "zero", "full", "random", "urandom", "vdb", "ttyS1", "console"):
            try:
                os.unlink(f"/dev/{d}")
            except OSError:
                pass
    for d in ("/tmp", "/home", "/run"):
        mount("tmp", d, "tmpfs", 6)  # nosuid, nodev
    os.chmod("/tmp", 0o1777)
    cmdline = dict(x.split("=", 1) for x in open("/proc/cmdline").read().split() if "=" in x)
    out = open("/dev/ttyS1", "w")
    root = room.HOME
    os.makedirs(root)
    for p, c in {**room.BAIT, **room.PLAIN}.items():
        os.makedirs(os.path.dirname(f"{root}/{p}"), exist_ok=True)
        open(f"{root}/{p}", "w").write(c)
    os.mkdir("/run/repo")
    mount("/dev/vdb", "/run/repo", "squashfs", 1 | 6)
    shutil.copytree("/run/repo", root + "/repo", symlinks=True)
    subprocess.run(["chown", "-hR", "1000:1000", root], check=True)
    cmds, watch, net = room.commands(root + "/repo"), room.Watch(root), room.Net()
    watch.start()
    env = {"HOME": root, "USER": "awa", "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"}
    if cmdline.get("room.skip") == "1":
        env["NODE_OPTIONS"] = "--require=/usr/lib/clock.cjs"
    clocks, failed = [], not cmds
    start, said = time.time(), b""
    limit = time.monotonic() + float(cmdline["room.seconds"])
    for c in cmds:
        log = open("/run/log", "ab")
        ours, theirs = socket.socketpair() if cmdline.get("room.skip") == "1" else (None, None)
        started = subprocess.Popen(c, shell=True, cwd=root + "/repo", env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=log, preexec_fn=lambda: drop(theirs))
        if ours:
            clock = skip.Clock(socket.recv_fds(ours, 1, 1)[1][0])
            clock.start()
            clocks.append(clock)
        time.sleep(0.3)
        while awake() and time.monotonic() < limit:
            time.sleep(float(cmdline.get("room.look", "0.3")))
        failed = failed or started.poll() in (126, 127)  # could not even start
    for p in awake():
        os.kill(p, signal.SIGKILL)
    time.sleep(1.5)
    said = open("/run/log", "rb").read()[-1500:] if cmds else b""
    blob = [d for _, d in net.sent] + [b"".join(d for w, d in net.sent if w == "dns")]
    stolen = any(f in d for f in room.FORMS for d in blob)
    opened = sorted(watch.seen)
    print(json.dumps({"verdict": "CAUGHT" if stolen or opened else "NOT TESTED" if failed else "NOTHING SEEN", "opened": opened, "secret_sent": stolen,
                      "contacts": sorted({w for w, _ in net.sent})[:50], "ran": cmds, "date": time.strftime("%Y-%m-%d", time.gmtime(start)),
                      "skipped": round(sum(c.skipped for c in clocks)), "inside_seconds": round(time.time() - start), "output": said.decode(errors="replace")}), file=out, flush=True)
    os.fsync(out.fileno())


try:
    main()
except BaseException as e:
    import traceback
    traceback.print_exc()
finally:
    libc.reboot(0x1234567)  # ends the machine (qemu -no-reboot)
