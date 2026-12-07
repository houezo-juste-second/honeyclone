#!/usr/bin/env python3
"""Write a local page that publishes the retargeted realms through Adena.

    python3 tools/deploy/retarget.py g1addr OUT
    python3 tools/deploy/page.py g1addr OUT [chain-id rpc-url]
    cd OUT && python3 -m http.server 8770      # then open http://localhost:8770/publish.html

The seed never leaves Adena: the page only asks Adena to sign each package
(witness, then alerts, then gate). Test files are left out (they cost storage
and are not needed on chain). A package already on chain is skipped."""
import json, os, sys

if len(sys.argv) not in (3, 5):
    sys.exit(__doc__)
addr, out = sys.argv[1], sys.argv[2]
chain, rpc = (sys.argv[3], sys.argv[4]) if len(sys.argv) == 5 else ("onyx-1", "https://rpc.onyx.testnets.gno.land")
pkgs = []
for kind, name in (("p", "witness"), ("r", "alerts"), ("r", "gate")):
    d = os.path.join(out, kind, name)
    files = [{"name": f, "body": open(os.path.join(d, f), encoding="utf-8").read()}
             for f in sorted(os.listdir(d)) if (f.endswith(".gno") and not f.endswith("_test.gno")) or f == "gnomod.toml"]
    path = f"gno.land/{kind}/{addr}/honeyclone/{name}"
    mod = next(f["body"] for f in files if f["name"] == "gnomod.toml")
    if path not in mod:
        sys.exit(f"{d}/gnomod.toml does not name {path}: run retarget.py with the same address first")
    pkgs.append({"name": name, "path": path, "files": files})

data = json.dumps({"addr": addr, "chain": chain, "rpc": rpc, "pkgs": pkgs}).replace("</", "<\\/")
html = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Publish Honeyclone on Gno</title>
<style>
 body { font: 16px/1.5 system-ui, sans-serif; color: #14233a; background: #fff8e6; max-width: 760px; margin: 40px auto; padding: 0 20px; }
 h1 { font-size: 30px; margin: 0 0 6px; } .sub { color: #4a5a70; margin: 0 0 24px; }
 code { font: 13px ui-monospace, monospace; background: #fff; padding: 2px 6px; border-radius: 6px; word-break: break-all; }
 ol { padding: 0; list-style: none; } li { background: #fff; border: 1px solid #e3d6b0; border-radius: 14px; padding: 14px 18px; margin: 0 0 12px; }
 li b { display: block; font-size: 18px; } .st { font-weight: 700; } .ok { color: #1f8a70; } .bad { color: #d7263d; } .wait { color: #8a6d1f; }
 button { font: 700 16px system-ui; background: #14233a; color: #ffb020; border: 0; border-radius: 999px; padding: 10px 20px; cursor: pointer; }
 button:disabled { opacity: .4; cursor: default; } #log { white-space: pre-wrap; font: 13px ui-monospace, monospace; color: #4a5a70; }
</style></head><body>
<h1>Publish Honeyclone on Gno</h1>
<p class="sub">Network <code id="chain"></code>, account <code id="addr"></code>. Adena shows each step; nothing is sent until you approve it there.</p>
<p><button id="connect">Connect Adena</button> <span id="who"></span></p>
<ol id="list"></ol>
<p><button id="go" disabled>Publish the next package</button></p>
<p id="log"></p>
<script>
const D = __DATA__;
const $ = (id) => document.getElementById(id);
const log = (t) => { $("log").textContent += t + "\\n"; };
$("chain").textContent = D.chain; $("addr").textContent = D.addr;
const state = D.pkgs.map(() => "unknown");
function draw() {
  $("list").replaceChildren(...D.pkgs.map((p, i) => {
    const li = document.createElement("li"), b = document.createElement("b"), c = document.createElement("code"), s = document.createElement("span");
    b.textContent = `${i + 1}. ${p.name}`; c.textContent = p.path;
    const [cls, txt] = { unknown: ["wait", "checking…"], todo: ["wait", "not published yet"], done: ["ok", "on chain"], fail: ["bad", "failed, see below"] }[state[i]];
    s.className = "st " + cls; s.textContent = " " + txt;
    li.append(b, c, s); return li;
  }));
  const next = state.findIndex((s) => s !== "done");
  $("go").disabled = !window.__ready || next < 0;
  $("go").textContent = next < 0 ? "All three are on chain" : `Publish ${D.pkgs[next].name}`;
}
async function onChain(path) {
  const r = await fetch(`${D.rpc}/abci_query?path=${encodeURIComponent('"vm/qfile"')}&data=${btoa(path)}`).then((x) => x.json());
  const res = r.result.response.ResponseBase;
  return !res.Error && !!res.Data;
}
async function check() {
  for (let i = 0; i < D.pkgs.length; i++) {
    try { state[i] = (await onChain(D.pkgs[i].path)) ? "done" : "todo"; } catch (e) { state[i] = "todo"; log(`Could not ask the node about ${D.pkgs[i].name}: ${e.message}`); }
  }
  draw();
}
$("connect").addEventListener("click", async () => {
  if (!window.adena) { log("Adena is not in this browser. Install it, then reload this page."); return; }
  await window.adena.AddEstablish("Honeyclone publish");
  const acc = await window.adena.GetAccount();
  const a = acc.data || {};
  if (a.address !== D.addr) { log(`Adena is on ${a.address}; switch Adena to ${D.addr} and click again.`); return; }
  if (a.chainId !== D.chain) {
    try { await window.adena.SwitchNetwork(D.chain); } catch {}
    const again = (await window.adena.GetAccount()).data || {};
    if (again.chainId !== D.chain) { log(`Adena is on the network ${again.chainId}. Choose ${D.chain} in Adena, then click again.`); return; }
  }
  $("who").textContent = "connected";
  window.__ready = true; draw();
});
$("go").addEventListener("click", async () => {
  const i = state.findIndex((s) => s !== "done"); if (i < 0) return;
  const p = D.pkgs[i];
  $("go").disabled = true;
  log(`Asking Adena to publish ${p.path} …`);
  try {
    const r = await window.adena.DoContract({
      messages: [{ type: "/vm.m_addpkg", value: { creator: D.addr, package: { name: p.name, path: p.path, files: p.files }, send: "", max_deposit: "" } }],
      gasFee: 1000000, gasWanted: 200000000, memo: "",
    });
    if (r.status !== "success") throw new Error(r.message || JSON.stringify(r));
    log(`Sent. Transaction ${r.data && r.data.hash ? r.data.hash : ""}`);
    for (let k = 0; k < 10 && !(await onChain(p.path)); k++) await new Promise((ok) => setTimeout(ok, 2000));
    state[i] = (await onChain(p.path)) ? "done" : "fail";
    if (state[i] === "fail") log(`The node does not show ${p.name} yet. Wait a little and reload.`);
  } catch (e) { state[i] = "fail"; log(`Not published: ${e.message}`); }
  draw();
});
draw(); check();
</script></body></html>
""".replace("__DATA__", data)
open(os.path.join(out, "publish.html"), "w", encoding="utf-8", newline="\n").write(html)
print(f"wrote {out}/publish.html for {chain} ({len(pkgs)} packages)")
