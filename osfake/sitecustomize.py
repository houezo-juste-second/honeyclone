"""Loaded by every Python program in the "Windows" and "Mac" passes: the
system answers Windows or macOS, so a virus that keeps its attack for those
systems shows it here. The tools Python itself needs are loaded first, while
it still knows it runs on Linux; only the project's own code sees the change.
The answer comes from a file the machine wrote at start (/run/id/os)."""
try:
    want = open("/run/id/os").read().strip()
except OSError:
    want = ""
if want in ("win32", "darwin"):
    try:
        import os, sys, platform
        for _m in ("subprocess", "shutil", "tempfile", "socket", "ssl", "ctypes", "pathlib", "glob", "json", "getpass", "zipfile",
                   "urllib.request", "http.client", "asyncio", "sqlite3", "base64", "hashlib", "uuid", "locale", "signal", "threading"):
            try:
                __import__(_m)
            except Exception:
                pass
        import pathlib
        sys.platform = want
        if want == "win32":
            platform.system = lambda: "Windows"
            platform.release = lambda: "10"
            platform.version = lambda: "10.0.22631"
            platform.win32_ver = lambda *a, **k: ("10", "10.0.22631", "SP0", "Multiprocessor Free")
            os.name = "nt"
            # paths still work as on the disk underneath
            pathlib.Path.__new__ = lambda cls, *a, **k: object.__new__(pathlib.PosixPath if cls in (pathlib.Path, pathlib.WindowsPath) else cls)
        else:
            platform.system = lambda: "Darwin"
            platform.release = lambda: "23.4.0"
            platform.mac_ver = lambda *a, **k: ("14.4.1", ("", "", ""), "x86_64")
        _u = platform.uname()
        platform.uname = lambda: _u._replace(system=platform.system(), release=platform.release())
    except Exception:
        pass
