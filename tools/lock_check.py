"""Reads the lock file of real projects and brings their packages, with no machine."""
import collections, sys, tempfile, time
import fetch

for url in sys.argv[1:]:
    t, out = time.time(), tempfile.mkdtemp()
    try:
        info = fetch.from_git(url, out + "/repo.tar")
        places, notes, missing = fetch.packages(out + "/repo.tar", out)
        top = collections.Counter(p.count("node_modules") for p in places)
        links = open(out + "/links.json").read()
        print(f"{url[19:]:35} {len(places):5} packages, depth {dict(top)}, {round(time.time()-t)}s | notes {notes} | missing {missing[:4]} | links {links[:150]}", flush=True)
    except Exception as e:
        print(f"{url[19:]:35} ERROR {type(e).__name__}: {str(e)[:200]}", flush=True)
