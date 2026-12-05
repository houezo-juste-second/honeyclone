"""Brings the Rust crates a project needs, from crates.io.

Cargo.lock lists every crate with its sha256. Each .crate file is checked
against it here and kept packed: only the machine opens it, then cargo
uses them as a local copy of crates.io, with no network.
"""
import json, re, tomllib
from concurrent.futures import ThreadPoolExecutor

CRATES = "https://static.crates.io/crates/"
INDEX = "registry+https://github.com/rust-lang/crates.io-index"


def cargo_dirs(names):
    """Folders with a Cargo.toml that also hold a Cargo.lock (a workspace or a
    program): that is where cargo is started."""
    import fetch
    locks = {n.rsplit("/", 1)[0] if "/" in n else "" for n in names if n.rsplit("/", 1)[-1] == "Cargo.lock" and n.count("/") <= 3}
    return sorted(d for d in locks if not re.search(fetch.SKIP_DIR, d))[:4]


def bring(read, names, out, most):
    """read(path) -> text or None. Writes out/c<n>.crate and out/crates.json:
    [[name, version, sha256], ...]. Returns (count, notes, missing, dirs)."""
    import fetch, hashlib
    dirs = cargo_dirs(names)
    want, missing = {}, set()
    for d in dirs:
        try:
            lock = tomllib.loads(read((d + "/" if d else "") + "Cargo.lock") or "")
        except tomllib.TOMLDecodeError:
            missing.add("Cargo.lock unreadable")
            continue
        for p in lock.get("package", []):
            if not isinstance(p, dict) or "source" not in p:
                continue  # a crate of the project itself
            n, v, src, sha = str(p.get("name")), str(p.get("version")), str(p["source"]), str(p.get("checksum", ""))
            if src != INDEX:
                missing.add(f"crate not from crates.io: {n}"[:80])
            elif re.fullmatch(r"[\w-]{1,64}", n) and re.fullmatch(r"[\w.+-]{1,64}", v) and re.fullmatch(r"[0-9a-f]{64}", sha):
                want[(n, v)] = sha
    json.dump(dirs, open(out + "/cargodirs.json", "w"))
    if not want:
        json.dump([], open(out + "/crates.json", "w"))
        return 0, [], sorted(missing)[:6], dirs
    if len(want) > 2000:
        raise fetch.Refused("too many Rust crates")
    count, total = fetch.Counter(len(want)), [0]
    items = sorted(want.items())

    def one(a):
        i, ((n, v), sha) = a
        b = fetch.cached("crates", sha, f"{CRATES}{n}/{n}-{v}.crate", 60 << 20, lambda b: hashlib.sha256(b).hexdigest() == sha)
        count.tick()
        if hashlib.sha256(b).hexdigest() != sha:
            raise fetch.Refused(f"a Rust crate does not match its fingerprint: {n}")
        total[0] += len(b)
        if total[0] > most:
            raise fetch.Refused("the Rust crates are too big")
        open(f"{out}/c{i}.crate", "wb").write(b)
        return [n, v, sha]

    with ThreadPoolExecutor(8) as ex:
        done = list(ex.map(one, enumerate(items)))
    json.dump(done, open(out + "/crates.json", "w"))
    return len(done), [f"{len(done)} Rust crates checked"], sorted(missing)[:6], dirs
