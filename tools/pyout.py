import shutil, sys, tempfile, re
import fetch, vm
out = tempfile.mkdtemp(); info = fetch.bring(sys.argv[1], out); disk = vm.pack(out)
r = vm.boot_disk(disk, "now", 600)
o = r.get("output", "")
i = o.find("ERROR")
print(info["wheels"], "wheels", info["notes"], info["missing"]); print(o[:300]); print("...."); print(o[-1500:])
