#!/usr/bin/env python3
"""Write a local page that puts the alerts contract on Base Sepolia through
the person's wallet (MetaMask or any EIP-1193 wallet).

    cd evm && forge build && cd ..
    python3 tools/deploy/base.py OUT          # needs Foundry's cast (PATH, ~/hc-tools/bin or HC_CAST)
    cd OUT && python3 -m http.server 8771     # then open http://localhost:8771/deploy-base.html

The keys never leave the wallet: the page only asks it to sign two
transactions. 1) register the alert format in EAS (skipped when it already
exists), 2) create the contract. Then it prints the lines to paste into
site/config.js and the shell. Base Sepolia is a test network: its ETH is free
and worth nothing. Base itself (chain 8453) needs --mainnet and real ETH."""
import json, os, shutil, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EAS = "0x4200000000000000000000000000000000000021"  # predeploy on Base and Base Sepolia
REGISTRY = "0x4200000000000000000000000000000000000020"
SCHEMA = "bytes32 tree,address circleOwner,string circleName,string facts"
NETS = {"sepolia": (84532, "Base Sepolia", "https://sepolia.base.org", "https://sepolia.basescan.org"),
        "mainnet": (8453, "Base", "https://mainnet.base.org", "https://basescan.org")}

args = [a for a in sys.argv[1:] if not a.startswith("--")]
if len(args) != 1:
    sys.exit(__doc__)
out = args[0]
chain, network, rpc, explorer = NETS["mainnet" if "--mainnet" in sys.argv else "sepolia"]

art = os.path.join(ROOT, "evm", "out", "HoneycloneAlerts.sol", "HoneycloneAlerts.json")
if not os.path.exists(art):
    sys.exit("No build: run `forge build` in evm/ first.")
code = json.load(open(art))["bytecode"]["object"]
cast = os.environ.get("HC_CAST") or shutil.which("cast") or os.path.expanduser("~/hc-tools/bin/cast")
run = lambda *a: subprocess.run([cast, *a], capture_output=True, text=True, check=True).stdout.strip()
# EAS names a schema keccak256(abi.encodePacked(schema, resolver, revocable))
sid = run("keccak", run("concat-hex", run("from-utf8", SCHEMA), "0x" + "00" * 20, "0x01"))
sel = {s: run("sig", s) for s in ("register(string,address,bool)", "getSchema(bytes32)", "eas()", "schema()")}

data = json.dumps({"chain": chain, "network": network, "rpc": rpc, "explorer": explorer, "eas": EAS, "registry": REGISTRY,
                   "schema": SCHEMA, "sid": sid, "code": code, "sel": sel}).replace("</", "<\\/")
html = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Put Honeyclone on __NET__</title>
<style>
 body { font: 16px/1.5 system-ui, sans-serif; color: #14233a; background: #fff8e6; max-width: 760px; margin: 40px auto; padding: 0 20px; }
 h1 { font-size: 30px; margin: 0 0 6px; } .sub { color: #4a5a70; margin: 0 0 24px; }
 code, pre { font: 13px ui-monospace, monospace; background: #fff; padding: 2px 6px; border-radius: 6px; word-break: break-all; }
 pre { padding: 12px; white-space: pre-wrap; }
 ol { padding: 0; list-style: none; } li { background: #fff; border: 1px solid #e3d6b0; border-radius: 14px; padding: 14px 18px; margin: 0 0 12px; }
 li b { display: block; font-size: 18px; } .st { font-weight: 700; } .ok { color: #1f8a70; } .bad { color: #d7263d; } .wait { color: #8a6d1f; }
 button { font: 700 16px system-ui; background: #14233a; color: #ffb020; border: 0; border-radius: 999px; padding: 10px 20px; cursor: pointer; }
 button:disabled { opacity: .4; cursor: default; }
</style></head><body>
<h1>Put Honeyclone on __NET__</h1>
<p class="sub">Your wallet signs two transactions. Your keys stay in the wallet; this page never sees them.</p>
<p><button id="go">Connect the wallet and start</button> <span id="who"></span></p>
<ol>
 <li><b>1. The alert format in EAS</b><span class="st" id="s1">waiting</span><br><small>Registers <code>__SCHEMA__</code>, so every alert is also an attestation any app can read. Skipped if someone already registered it.</small></li>
 <li><b>2. The alerts contract</b><span class="st" id="s2">waiting</span><br><small>No owner, no admin: once created, nobody can change it.</small></li>
 <li><b>3. What to paste</b><div id="s3"><span class="st">waiting</span></div></li>
</ol>
<script>
"use strict";
const D = __DATA__;
const $ = (id) => document.getElementById(id);
const say = (id, text, cls) => { $(id).textContent = text; $(id).className = "st " + cls; };
const word = (n) => BigInt(n).toString(16).padStart(64, "0");
const strip = (h) => h.replace(/^0x/, "");
const w = () => window.ethereum;
const ask = (method, params = []) => w().request({ method, params });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let me = null;

async function receipt(hash) {
  for (let i = 0; i < 120; i++) {
    const r = await ask("eth_getTransactionReceipt", [hash]);
    if (r) { if (r.status !== "0x1") throw new Error("the transaction failed on chain"); return r; }
    await sleep(2000);
  }
  throw new Error("no confirmation after 4 minutes; look it up: " + D.explorer + "/tx/" + hash);
}

async function connect() {
  if (!w()) throw new Error("No wallet in this browser. Install MetaMask, then reload.");
  [me] = await ask("eth_requestAccounts");
  if (Number(await ask("eth_chainId")) !== D.chain) {
    const id = "0x" + D.chain.toString(16);
    try { await ask("wallet_switchEthereumChain", [{ chainId: id }]); }
    catch (e) {
      if (e.code !== 4902) throw new Error("Switch your wallet to " + D.network + ".");
      await ask("wallet_addEthereumChain", [{ chainId: id, chainName: D.network, rpcUrls: [D.rpc], blockExplorerUrls: [D.explorer], nativeCurrency: { name: "Ether", symbol: "ETH", decimals: 18 } }]);
    }
    if (Number(await ask("eth_chainId")) !== D.chain) throw new Error("Switch your wallet to " + D.network + ".");
  }
  $("who").textContent = "Signing as " + me + " on " + D.network;
}

async function schema() {
  const got = await ask("eth_call", [{ to: D.registry, data: D.sel["getSchema(bytes32)"] + strip(D.sid) }, "latest"]);
  if (BigInt("0x" + strip(got).slice(64, 128)) !== 0n) return say("s1", "already registered ✓", "ok");
  say("s1", "your wallet asks you to sign…", "wait");
  const b = [...new TextEncoder().encode(D.schema)].map((x) => x.toString(16).padStart(2, "0")).join("");
  const data = D.sel["register(string,address,bool)"] + word(0x60) + word(0) + word(1) + word(b.length / 2) + b.padEnd(Math.ceil(b.length / 64) * 64, "0");
  const hash = await ask("eth_sendTransaction", [{ from: me, to: D.registry, data }]);
  say("s1", "sent, waiting for the network…", "wait");
  await receipt(hash);
  say("s1", "registered ✓", "ok");
}

async function contract() {
  const kept = localStorage.getItem("hc.deployed." + D.chain);
  if (kept && strip(await ask("eth_getCode", [kept, "latest"])).length > 2) { say("s2", "already created ✓ " + kept, "ok"); return kept; }
  say("s2", "your wallet asks you to sign…", "wait");
  const hash = await ask("eth_sendTransaction", [{ from: me, data: D.code + word(D.eas) + strip(D.sid) }]);
  say("s2", "sent, waiting for the network…", "wait");
  const addr = (await receipt(hash)).contractAddress;
  const easOk = strip(await ask("eth_call", [{ to: addr, data: D.sel["eas()"] }, "latest"])).endsWith(strip(D.eas).toLowerCase());
  const sidOk = strip(await ask("eth_call", [{ to: addr, data: D.sel["schema()"] }, "latest"])) === strip(D.sid);
  if (!easOk || !sidOk) throw new Error("the contract at " + addr + " does not point to EAS as expected");
  localStorage.setItem("hc.deployed." + D.chain, addr);
  say("s2", "created ✓ " + addr, "ok");
  return addr;
}

$("go").addEventListener("click", async () => {
  $("go").disabled = true;
  let step = "s1";
  try {
    await connect();
    await schema();
    step = "s2";
    const addr = await contract();
    $("s3").innerHTML = "";
    const pre = document.createElement("pre");
    pre.textContent = `site/config.js:\n  alerts: "${addr}",\n\nCommand line:\n  export HC_EVM_ALERTS=${addr}\n\nBrowser extension options, alerts contract:\n  ${addr}\n\nSee it: ${D.explorer}/address/${addr}\nNext: open site/circle.html to create your first circle.`;
    $("s3").append(pre);
  } catch (e) {
    say(step, "stopped: " + (e.message || e), "bad");
    $("go").disabled = false;
  }
});
</script></body></html>"""
html = html.replace("__DATA__", data).replace("__NET__", network).replace("__SCHEMA__", SCHEMA)
os.makedirs(out, exist_ok=True)
p = os.path.join(out, "deploy-base.html")
open(p, "w", encoding="utf-8").write(html)
print(f"{p}\nschema {sid}\nnetwork {network} ({chain})\nserve it: cd {out} && python3 -m http.server 8771, then open http://localhost:8771/deploy-base.html")
