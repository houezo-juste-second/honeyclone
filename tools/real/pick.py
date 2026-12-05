"""Chooses varied samples from the Datadog list: one per family of names,
newest first. Writes ~/hc-samples/pick.txt (paths in the dataset repo)."""
import os, re, sys
from collections import defaultdict

H = os.path.expanduser("~/hc-samples")
want = {"npm/compromised_lib": 80, "npm/malicious_intent": 220, "pypi/compromised_lib": 29, "pypi/malicious_intent": 120}
groups = defaultdict(dict)
for line in open(f"{H}/list.txt"):
    p = line.strip()
    parts = p.split("/")
    if len(parts) < 6 or not p.endswith(".zip"):
        continue
    kind = "/".join(parts[1:3])
    if kind not in want:
        continue
    name, date = parts[3], parts[-1][:10]
    # a family: the name without scope, digits and separators, first 7 letters
    fam = re.sub(r"[^a-z]", "", name.split("@")[-1].lower())[:7] if kind.endswith("intent") else name
    old = groups[kind].get(fam)
    if old is None or date > old[0]:
        groups[kind][fam] = (date, p)
out = []
for kind, n in want.items():
    out += [p for _, p in sorted(groups[kind].values(), reverse=True)[:n]]
open(f"{H}/pick.txt", "w").write("\n".join(out) + "\n")
print(len(out), {k: min(n, len(groups[k])) for k, n in want.items()})
