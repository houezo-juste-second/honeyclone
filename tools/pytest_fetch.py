import sys, os, tempfile, json; sys.path.insert(0, "/home/juste13/br")
import fetch, pyfetch
assert pyfetch.marker('python_version >= "3.8" and extra == "test"', {"test"})
assert not pyfetch.marker('python_version < "3.11"')
assert pyfetch.marker('sys_platform != "win32" and (os_name == "posix" or extra=="x")')
assert not pyfetch.marker('platform_system == "Windows"')
assert pyfetch.fits_spec("2.31.0", ">=2.0,<3,!=2.30.*") and not pyfetch.fits_spec("1.4.2", "~=1.5")
assert pyfetch.wheel_fits("numpy-2.1.0-cp312-cp312-manylinux_2_17_x86_64.manylinux2014_x86_64.whl") == 2 and not pyfetch.wheel_fits("x-1-cp312-cp312-win_amd64.whl")
print("unit ok")
for u in sys.argv[1:]:
    out = tempfile.mkdtemp()
    try:
        i = fetch.bring(u, out); print(u, {k: i[k] for k in ("tree", "packages", "wheels", "notes", "missing")}, json.load(open(out + "/wheels.json"))[:40])
    except Exception as e:
        print(u, "ERR", repr(e)[:300])
