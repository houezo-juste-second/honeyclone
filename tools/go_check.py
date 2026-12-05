"""Brings the Go modules of real projects, with no machine."""
import sys, tempfile, time, os
import fetch

for url in sys.argv[1:]:
    t, out = time.time(), tempfile.mkdtemp()
    try:
        info = fetch.bring(url, out)
        n = sum(len(f) for _, _, f in os.walk(out + "/gomod"))
        print(f"{url[19:]:30} gomods={info.get('gomods')} files={n} notes={info['notes']} missing={info['missing']} {round(time.time()-t)}s", flush=True)
    except Exception as e:
        print(url, "ERROR", repr(e)[:300], flush=True)
