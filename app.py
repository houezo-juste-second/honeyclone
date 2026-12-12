"""Honeyclone app: a page on this computer to test a project and watch it live.

    python3 app.py            then open http://127.0.0.1:8411

Only this computer can reach it. A secret number in the page stops other web
sites from starting tests through your browser. One test runs at a time,
because each machine may use 1.5 GB of memory.
"""
import json, os, re, secrets, sys, threading, time, traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import fetch, vm

PORT = int(os.environ.get("BR_PORT", "8411"))
HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app")
TOKEN = secrets.token_hex(16)
HOSTS = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}
TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css", ".js": "text/javascript", ".svg": "image/svg+xml"}
scans, lock = {}, threading.Lock()
HISTORY = os.path.expanduser("~/.baitroom-history.json")


def history(every=False):
    """Kept on this computer: the last 500 tests. The page shows the last 12."""
    try:
        h = json.load(open(HISTORY))
        return h if every else h[-12:]
    except (OSError, ValueError):
        return []


def short(r):
    """What the page needs. The printed output stays short: it is shown as
    plain text, never as HTML, because the tested code wrote it."""
    keep = {k: r.get(k) for k in ("verdict", "facts", "answer", "suspect", "known", "why", "tree", "commit", "packages", "wheels", "files", "missing", "notes", "partial", "seconds")}
    keep["passes"] = {w: {"verdict": p.get("verdict"), "opened": p.get("opened", []), "sent": p.get("secret_sent", False), "seconds": p.get("seconds"),
                          "ran": (p.get("ran") or [])[:8], "node": p.get("node"), "output": (p.get("output") or "")[-1500:]} for w, p in (r.get("passes") or {}).items()}
    return keep


def work(sid, source, private):
    s = scans[sid]
    start = time.time()

    def step(name, r):
        e = {"t": round(time.time() - start, 1), "step": name}
        if name == "progress":
            s["progress"] = r
            return
        if name == "fetched":
            e |= {k: r.get(k) for k in ("tree", "packages", "wheels", "files", "missing", "notes")}
        elif name in ("read", "known", "scanner"):
            e |= r
        else:
            e |= {"verdict": r.get("verdict"), "opened": r.get("opened", []), "sent": r.get("secret_sent", False)}
        s["events"].append(e)

    try:
        s["result"] = short(vm.scan(source, on_pass=step, private=private))
    except (TimeoutError, OSError) as e:
        traceback.print_exc()
        s["result"] = {"verdict": "NOT TESTED", "why": "the download was too slow or was cut. Try again: packages already downloaded are kept, so it will go faster."}
    except Exception as e:
        traceback.print_exc()
        s["result"] = {"verdict": "NOT TESTED", "why": "the room failed: " + type(e).__name__}
    tree = s["result"].get("tree")
    before = [x for x in history(True) if tree and x.get("tree") == tree]
    if before:  # the very same files were tested already
        s["result"]["before"] = {"verdict": before[-1]["verdict"], "at": before[-1]["at"], "times": len(before)}
    if not private:  # a private project leaves no trace in the history
        h = history(True) + [{"source": source, "verdict": s["result"]["verdict"], "tree": tree, "at": int(time.time())}]
        json.dump(h[-500:], open(HISTORY, "w"))
    s["done"] = True


class Page(BaseHTTPRequestHandler):
    def send(self, code, body, kind="application/json"):
        b = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; img-src 'self' data:")
        self.end_headers()
        self.wfile.write(b)

    def allowed(self, api):
        if self.headers.get("Host") not in HOSTS:  # stops DNS tricks from other sites
            self.send(403, {"error": "wrong address"})
            return False
        if api and not secrets.compare_digest(self.headers.get("X-Token", ""), TOKEN):
            self.send(403, {"error": "reload the page"})
            return False
        return True

    def do_GET(self):
        api = self.path.startswith("/api/")
        if not self.allowed(api):
            return
        if self.path.split("?", 1)[0] in ("/", "/index.html"):  # ?source=<link> only fills the field (app.js); a person still clicks
            page = open(os.path.join(HERE, "index.html"), encoding="utf-8").read().replace("{{TOKEN}}", TOKEN)
            return self.send(200, page.encode(), TYPES[".html"])
        m = re.fullmatch(r"/(app\.css|app\.js)", self.path)
        if m:
            return self.send(200, open(os.path.join(HERE, m[1]), "rb").read(), TYPES[os.path.splitext(m[1])[1]])
        if self.path == "/api/history":
            return self.send(200, history())
        m = re.fullmatch(r"/api/scan/([0-9a-f]{16})", self.path)
        if m and m[1] in scans:
            s = scans[m[1]]
            return self.send(200, {"source": s["source"], "private": s["private"], "events": s["events"], "progress": s.get("progress"), "done": s["done"], "result": s.get("result")})
        self.send(404, {"error": "not found"})

    def do_POST(self):
        if not self.allowed(True):
            return
        if self.path != "/api/scan":
            return self.send(404, {"error": "not found"})
        try:
            n = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(min(n, 4000)))
            source, private = str(body.get("source", "")).strip(), bool(body.get("private"))
        except (ValueError, AttributeError):
            return self.send(400, {"error": "wrong request"})
        if re.match(r"(https://|git@)", source):
            try:
                fetch.where(source)
            except fetch.Refused as e:
                return self.send(400, {"error": str(e)})
        elif not os.path.isdir(os.path.expanduser(source)):
            return self.send(400, {"error": "give a git link, or a folder on this computer"})
        else:
            source = os.path.abspath(os.path.expanduser(source))
        with lock:
            if any(not s["done"] for s in scans.values()):
                return self.send(409, {"error": "a test is already running: one at a time, to save memory"})
            sid = secrets.token_hex(8)
            scans[sid] = {"source": source, "private": private, "events": [], "done": False}
        threading.Thread(target=work, args=(sid, source, private), daemon=True).start()
        self.send(200, {"id": sid})

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    print(f"Honeyclone is open at http://127.0.0.1:{PORT}  (Ctrl+C to stop)", flush=True)
    ThreadingHTTPServer(("127.0.0.1", PORT), Page).serve_forever()
