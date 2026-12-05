"""Brings the Solidity compilers a Foundry project needs.

forge downloads its compiler (solc) on first use; the machine has no network,
so the right versions are brought here: the one written in foundry.toml, or
else the newest release that fits the pragma lines of the .sol files. Each
binary is checked against the sha256 that soliditylang.org publishes.
"""
import json, re, tarfile, time, tomllib

LIST = "https://binaries.soliditylang.org/linux-amd64/"


def ver(s):
    return tuple(int(x) for x in s.split("."))


def fits(v, pragma):
    """v: (0, 8, 24). pragma: '^0.8.13', '>=0.6.2 <0.9.0', '0.8.20'..."""
    for alt in pragma.split("||"):
        ok = True
        for op, w in re.findall(r"(\^|~|>=|<=|>|<|=)?\s*(\d+\.\d+\.\d+)", alt):
            w = ver(w)
            if op == "^":
                top = (w[0], w[1] + 1, 0) if w[0] == 0 else (w[0] + 1, 0, 0)
                ok &= w <= v < top
            elif op == "~":
                ok &= w <= v < (w[0], w[1] + 1, 0)
            elif op == ">=":
                ok &= v >= w
            elif op == "<=":
                ok &= v <= w
            elif op == ">":
                ok &= v > w
            elif op == "<":
                ok &= v < w
            else:
                ok &= v == w
        if ok and re.search(r"\d+\.\d+\.\d+", alt):
            return True
    return False


def foundry_dirs(names):
    import fetch
    return sorted({n.rsplit("/", 1)[0] if "/" in n else "" for n in names
                   if n.rsplit("/", 1)[-1] == "foundry.toml" and n.count("/") <= 3 and not re.search(fetch.SKIP_DIR, n.rsplit("/", 1)[0] if "/" in n else "")})[:3]


def wanted(tar_path, dirs):
    """Versions asked by foundry.toml, else the pragma lines of the code."""
    fixed, pragmas = set(), set()
    with tarfile.open(tar_path) as t:
        for i in t:
            n = i.name.removeprefix("./")
            if not i.isfile():
                continue
            for d in dirs:
                pre = d + "/" if d else ""
                if n == pre + "foundry.toml" and i.size < 1 << 20:
                    try:
                        conf = tomllib.loads(t.extractfile(i).read().decode("utf-8", "replace"))
                    except tomllib.TOMLDecodeError:
                        continue
                    for prof in (conf.get("profile") or {}).values():
                        if isinstance(prof, dict):
                            for k in ("solc", "solc_version"):
                                v = prof.get(k)
                                if isinstance(v, str) and re.fullmatch(r"\d+\.\d+\.\d+", v):
                                    fixed.add(v)
                elif n.startswith(pre) and n.endswith(".sol") and len(pragmas) < 50:
                    head = t.extractfile(i).read(4096).decode("utf-8", "replace")
                    m = re.search(r"pragma\s+solidity\s+([^;]{1,60});", head)
                    if m:
                        pragmas.add(m[1].strip())
    return fixed, pragmas


def bring(tar_path, names, out):
    """Writes out/s<n>.solc and out/solcs.json: [version, ...]."""
    import fetch, hashlib
    dirs = foundry_dirs(names)
    json.dump(dirs, open(out + "/foundrydirs.json", "w"))
    if not dirs:
        json.dump([], open(out + "/solcs.json", "w"))
        return 0, [], []
    fixed, pragmas = wanted(tar_path, dirs)
    day = time.strftime("%Y-%m-%d")
    try:
        lst = json.loads(fetch.cached("solc", "list-" + day, LIST + "list.json", 20 << 20, lambda b: b.startswith(b"{")))
    except Exception:
        return 0, [], ["the list of Solidity compilers could not be read"]
    builds = {b.get("path"): b for b in lst.get("builds", []) if isinstance(b, dict)}
    releases = sorted((ver(v) for v in (lst.get("releases") or {}) if re.fullmatch(r"\d+\.\d+\.\d+", v)), reverse=True)
    pick = set(fixed)
    if not fixed:
        for p in sorted(pragmas):
            best = next((v for v in releases if fits(v, p)), None)
            if best:
                pick.add(".".join(map(str, best)))
    pick = sorted(pick)[:4]
    done, missing = [], []
    for n, v in enumerate(pick):
        path = (lst.get("releases") or {}).get(v)
        b = builds.get(path) or {}
        sha = str(b.get("sha256", "")).removeprefix("0x")
        if not path or not re.fullmatch(r"[0-9a-f]{64}", sha) or not re.fullmatch(r"solc-linux-amd64-v[\w.+-]+", path):
            missing.append(f"Solidity compiler {v} not found")
            continue
        data = fetch.cached("solc", sha, LIST + path, 100 << 20, lambda x: hashlib.sha256(x).hexdigest() == sha)
        if hashlib.sha256(data).hexdigest() != sha:
            raise fetch.Refused(f"the Solidity compiler {v} does not match its fingerprint")
        open(f"{out}/s{len(done)}.solc", "wb").write(data)
        done.append(v)
    json.dump(done, open(out + "/solcs.json", "w"))
    return len(done), ([f"Solidity compiler {', '.join(done)} checked"] if done else []), missing
