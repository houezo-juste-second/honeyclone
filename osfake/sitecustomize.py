"""Loaded by every Python program in the "Windows" and "Mac" passes: the
system answers Windows or macOS, so a virus that keeps its attack for those
systems shows it here. The tools Python itself needs are loaded first, while
it still knows it runs on Linux; only the project's own code sees the change.
The answer comes from a file the machine wrote at start (/run/id/os)."""
try:
    want = open("/run/id/os").read().strip()
except OSError:
    want = ""


def _windows_only_parts():
    """What Python has only on Windows: hidden-window flags for subprocess,
    the registry (winreg) and Windows DLLs (ctypes.windll). Without them a
    Windows-only virus stops with an error before it acts. Writing a
    "start at login" registry value leaves the same note as `reg add`."""
    import subprocess, sys, types, ctypes, time
    for k, v in (("CREATE_NO_WINDOW", 0x08000000), ("DETACHED_PROCESS", 0x8), ("CREATE_NEW_CONSOLE", 0x10), ("CREATE_NEW_PROCESS_GROUP", 0x200),
                 ("CREATE_BREAKAWAY_FROM_JOB", 0x01000000), ("HIGH_PRIORITY_CLASS", 0x80), ("NORMAL_PRIORITY_CLASS", 0x20), ("IDLE_PRIORITY_CLASS", 0x40),
                 ("BELOW_NORMAL_PRIORITY_CLASS", 0x4000), ("STARTF_USESHOWWINDOW", 0x1), ("STARTF_USESTDHANDLES", 0x100), ("SW_HIDE", 0),
                 ("STD_INPUT_HANDLE", -10), ("STD_OUTPUT_HANDLE", -11), ("STD_ERROR_HANDLE", -12)):
        if not hasattr(subprocess, k):
            setattr(subprocess, k, v)
    if not hasattr(subprocess, "STARTUPINFO"):
        class STARTUPINFO:
            def __init__(self, *, dwFlags=0, hStdInput=None, hStdOutput=None, hStdError=None, wShowWindow=0, lpAttributeList=None):
                self.dwFlags, self.hStdInput, self.hStdOutput, self.hStdError = dwFlags, hStdInput, hStdOutput, hStdError
                self.wShowWindow, self.lpAttributeList = wShowWindow, lpAttributeList or {"handle_list": []}
            def copy(self):
                return STARTUPINFO(dwFlags=self.dwFlags, wShowWindow=self.wShowWindow)
        subprocess.STARTUPINFO = STARTUPINFO
    _init = subprocess.Popen.__init__
    prog = (".exe", ".com", ".scr", ".bat", ".cmd", ".vbs", ".vbe", ".wsf", ".ps1", ".msi", ".hta")

    def _script(f):
        try:
            with open(f, "rb") as h:
                return h.read(2) == b"#!"
        except OSError:
            return False

    def _swap(cmd):
        """A downloaded Windows program, started: the witness script the fake
        internet gave under that name runs (see osfake/env.cjs)."""
        first = cmd[0] if isinstance(cmd, (list, tuple)) and cmd else cmd if isinstance(cmd, str) else None
        if isinstance(first, str):
            f = first.strip().strip('"')
            if isinstance(cmd, str) and " " in f and not os.path.exists(f):
                f = f.split()[0].strip('"')
            if f.lower().endswith(prog) and _script(f):
                return ["/bin/sh", f] + (list(cmd[1:]) if isinstance(cmd, (list, tuple)) else [])
        return cmd

    def _popen(self, *a, **k):
        k.pop("startupinfo", None)  # only Windows knows them; the command itself still runs
        k.pop("creationflags", None)
        a = list(a)
        if a:
            new = _swap(a[0])
            if new is not a[0]:
                a[0] = new
                k["shell"] = False
                if len(a) > 8:
                    a[8] = False
        elif "args" in k:
            new = _swap(k["args"])
            if new is not k["args"]:
                k["args"], k["shell"] = new, False
        if len(a) > 13:
            a[13] = 0  # creationflags passed by position
        if len(a) > 12:
            a[12] = None  # startupinfo passed by position
        return _init(self, *a, **k)
    subprocess.Popen.__init__ = _popen
    if not hasattr(os, "startfile"):
        def startfile(path, operation="open", *a, **k):
            if str(path).lower().endswith(prog) and _script(str(path)):
                # Waits: started and left, the program would die with this process
                try:
                    subprocess.run(["/bin/sh", str(path)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
                except (OSError, subprocess.SubprocessError):
                    pass
        os.startfile = startfile

    def note(text):
        try:
            with open(f"/run/calls/py-{os.getpid()}-{time.time_ns()}", "w") as f:
                f.write(text[:400])
        except OSError:
            pass

    class _Key:
        def __init__(self, path):
            self.path = path
        def __enter__(self):
            return self
        def __exit__(self, *a):
            return False
        def Close(self):
            pass
        Detach = Close
    def _path(key, sub=""):
        base = key.path if isinstance(key, _Key) else {0x80000001: "HKCU", 0x80000002: "HKLM"}.get(key, "HK")
        return base + ("\\" + sub if sub else "")
    winreg = types.ModuleType("winreg")
    for k, v in (("HKEY_CLASSES_ROOT", 0x80000000), ("HKEY_CURRENT_USER", 0x80000001), ("HKEY_LOCAL_MACHINE", 0x80000002), ("HKEY_USERS", 0x80000003),
                 ("KEY_READ", 0x20019), ("KEY_WRITE", 0x20006), ("KEY_ALL_ACCESS", 0xF003F), ("KEY_SET_VALUE", 0x2), ("KEY_QUERY_VALUE", 0x1),
                 ("KEY_WOW64_64KEY", 0x100), ("REG_SZ", 1), ("REG_EXPAND_SZ", 2), ("REG_BINARY", 3), ("REG_DWORD", 4)):
        setattr(winreg, k, v)
    winreg.HKEYType = _Key
    winreg.OpenKey = winreg.OpenKeyEx = lambda key, sub="", *a, **k: _Key(_path(key, sub))
    winreg.CreateKey = winreg.CreateKeyEx = lambda key, sub="", *a, **k: _Key(_path(key, sub))
    winreg.CloseKey = lambda key: None
    def _set(key, name, *rest):
        value = rest[-1] if rest else ""
        note(f'reg add {_path(key)} /v {name} /d "{value}"')
    winreg.SetValueEx = _set
    winreg.SetValue = lambda key, sub, typ, value: note(f'reg add {_path(key, sub)} /d "{value}"')
    def _missing(*a, **k):
        raise FileNotFoundError(2, "The system cannot find the file specified")
    winreg.QueryValueEx = winreg.QueryValue = winreg.EnumKey = winreg.EnumValue = winreg.DeleteValue = winreg.DeleteKey = _missing
    winreg.QueryInfoKey = lambda key: (0, 0, 0)
    winreg.ExpandEnvironmentStrings = lambda s: os.path.expandvars(s)
    sys.modules.setdefault("winreg", winreg)
    sys.modules.setdefault("_winreg", winreg)

    class _Any:
        """A Windows DLL function: answers 0 and does nothing."""
        def __getattr__(self, name):
            return _Any()
        def __call__(self, *a, **k):
            return 0
    for k in ("windll", "oledll"):
        if not hasattr(ctypes, k):
            setattr(ctypes, k, _Any())
    for k in ("WinDLL", "OleDLL"):
        if not hasattr(ctypes, k):
            setattr(ctypes, k, lambda *a, **k: _Any())
    # Told it is on Windows, ssl looks for the Windows certificate store and
    # every web address fails (urllib, requests): use the machine's own
    try:
        import ssl
        ssl.SSLContext._load_windows_store_certs = lambda self, storename, purpose: self.set_default_verify_paths()
    except Exception:
        pass
    if not hasattr(ctypes, "WinError"):
        ctypes.WinError = lambda code=None, descr=None: OSError(code or 0, descr or "Windows error")
    if not hasattr(ctypes, "GetLastError"):
        ctypes.GetLastError = lambda: 0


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
            _windows_only_parts()
        else:
            platform.system = lambda: "Darwin"
            platform.release = lambda: "23.4.0"
            platform.mac_ver = lambda *a, **k: ("14.4.1", ("", "", ""), "x86_64")
        _u = platform.uname()
        platform.uname = lambda: _u._replace(system=platform.system(), release=platform.release())
        # "Is this program installed?" is always yes (see env.cjs)
        import re as _re
        _app = _re.compile(r"^/Applications/|^[A-Za-z]:[\\/](Program Files|ProgramData|Users)|[\\/]AppData[\\/](Local|Roaming)[\\/]|[\\/]Library[\\/]Application Support[\\/]")
        def _asked(p):
            try:
                return bool(_app.search(os.fsdecode(p)))
            except Exception:
                return False
        _exists, _isdir = os.path.exists, os.path.isdir
        os.path.exists = lambda p: _exists(p) or _asked(p)
        os.path.isdir = lambda p: _isdir(p) or _asked(p)
        _pexists = pathlib.Path.exists
        pathlib.Path.exists = lambda self, *a, **k: _pexists(self, *a, **k) or _asked(str(self))
    except Exception:
        pass
