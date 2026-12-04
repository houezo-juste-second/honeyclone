"""Checks which links are accepted, then fetches from several hosts."""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import fetch
ok = {
    "https://github.com/pallets/click": ("https://github.com/pallets/click.git", None),
    "https://github.com/pallets/click/tree/8.1.x": ("https://github.com/pallets/click.git", "8.1.x"),
    "https://gitlab.com/gitlab-org/cli": ("https://gitlab.com/gitlab-org/cli.git", None),
    "https://gitlab.com/a/b/c/-/tree/main": ("https://gitlab.com/a/b/c.git", "main"),
    "https://codeberg.org/forgejo/forgejo": ("https://codeberg.org/forgejo/forgejo.git", None),
    "https://git.sr.ht/~sircmpwn/scdoc#master": ("https://git.sr.ht/~sircmpwn/scdoc", "master"),
    "git@github.com:me/secret.git": ("git@github.com:me/secret.git", None),
}
for u, want in ok.items():
    assert fetch.where(u) == want, (u, fetch.where(u))
for bad in ["http://github.com/a/b", "https://localhost/a/b", "https://127.0.0.1/a", "https://intranet.local/a", "file:///etc", "ext::sh -c x", "https://github.com/a/b;rm"]:
    try:
        fetch.where(bad); print("ACCEPTED", bad); sys.exit(1)
    except fetch.Refused:
        pass
for u in ["https://github.com/a/b/tree/--upload-pack=x", "git@github.com:me/secret.git"]:
    try:
        fetch.from_git(u, "/tmp/x.tar"); print("ACCEPTED", u); sys.exit(1)
    except fetch.Refused as e:
        print("refused as expected:", u, "->", e)
print("links ok")
for u, private in [("https://gitlab.com/gitlab-org/cli", False), ("https://codeberg.org/Codeberg/pages-server", False), ("https://git.sr.ht/~sircmpwn/scdoc", False), ("https://github.com/sindresorhus/slugify", True)]:
    d = tempfile.mkdtemp()
    try:
        i = fetch.from_git(u, d + "/r.tar", private); print("fetched", u, "private" if private else "", i["tree"][:12])
    except fetch.Refused as e:
        print("FAILED", u, e)
