// Talks to HoneycloneAlerts on Base (evm/src/HoneycloneAlerts.sol) with no
// library: reads by eth_call on a public node, writes through the visitor's
// wallet (MetaMask or any EIP-1193 wallet). The wallet signs; this page never
// sees a key.
"use strict";
(() => {
  const C = window.HONEYCLONE;
  // Function selectors, from `cast sig` (keccak256 of the signature).
  const SEL = {
    round: "ebf857ea", circle: "f4562418", hasCircle: "13d515ec", recentCount: "def398a3", recent: "41d41daf",
    join: "d3b12ea8", makeCircle: "101f8e0a", open: "42d2bbd4", close: "2fdcf8b7", withdraw: "3ccfd60b", credit: "d5d44d80",
  };

  // ---------- ABI, the few types used here ----------
  const enc = new TextEncoder(), dec = new TextDecoder();
  const hex = (b) => [...b].map((x) => x.toString(16).padStart(2, "0")).join("");
  const word = (n) => BigInt(n).toString(16).padStart(64, "0");
  const strip = (h) => h.replace(/^0x/, "").toLowerCase();
  // a git tree: sha1 fills the left 20 bytes, sha256 all 32
  const tree32 = (t) => strip(t).padEnd(64, "0");
  const dyn = (s) => { const b = enc.encode(s); return word(b.length) + hex(b).padEnd(Math.ceil(b.length / 32) * 64, "0"); };

  // args: [type, value] with type address | uint | bytes32 | string | address[]
  function encode(sel, args) {
    let head = "", tail = "";
    const size = args.length * 32;
    for (const [t, v] of args) {
      if (t === "string") { head += word(size + tail.length / 2); tail += dyn(v); }
      else if (t === "address[]") { head += word(size + tail.length / 2); tail += word(v.length) + v.map((a) => strip(a).padStart(64, "0")).join(""); }
      else if (t === "address") head += strip(v).padStart(64, "0");
      else if (t === "bytes32") head += strip(v).padStart(64, "0");
      else head += word(v);
    }
    return "0x" + sel + head + tail;
  }

  // types: address | uint | bytes32 | bool | string | address[]
  function decode(types, h) {
    const d = strip(h);
    const at = (i) => d.slice(i * 2, i * 2 + 64);
    const num = (i) => Number(BigInt("0x" + at(i)));
    return types.map((t, k) => {
      const w = at(k * 32);
      if (t === "address") return "0x" + w.slice(24);
      if (t === "bytes32") return "0x" + w;
      if (t === "bool") return BigInt("0x" + w) !== 0n;
      if (t === "uint") return BigInt("0x" + w);
      const o = num(k * 32);
      const n = num(o);
      if (n > 4096) throw new Error("bad answer from the node");
      if (t === "string") return dec.decode(Uint8Array.from(d.slice((o + 32) * 2, (o + 32 + n) * 2).match(/../g) || [], (x) => parseInt(x, 16)));
      return Array.from({ length: n }, (_, i) => "0x" + at(o + 32 + i * 32).slice(24)); // address[]
    });
  }

  // ---------- reading ----------
  async function rpc(method, params) {
    const r = await fetch(C.rpc, { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ jsonrpc: "2.0", id: 1, method, params }) });
    const j = await r.json();
    if (j.error) throw new Error(j.error.message || "refused");
    return j.result;
  }
  const view = (data) => rpc("eth_call", [{ to: C.alerts, data }, "latest"]);

  // circle ids look like 0x<owner>:<name>
  const split = (id) => { const i = id.indexOf(":"); return [id.slice(0, i), id.slice(i + 1)]; };
  const PHASES = ["join", "open", "ready", "closed"];

  // The last round about a version of code, or null when nobody tested it.
  async function code(id, tree) {
    const [owner, name] = split(id);
    let out;
    try {
      out = decode(["uint", "string", "string", "string", "address[]", "bool", "uint", "bytes32"],
        await view(encode(SEL.round, [["address", owner], ["string", name], ["bytes32", tree32(tree)]])));
    } catch (err) {
      if (/nobody has tested|revert/i.test(err.message)) return null;
      throw err;
    }
    const [round, phase, state, facts, people, bondsHeld, closedAt, uid] = out;
    return { circle: id, tree, round: Number(round), phase, state, facts, people, bondsHeld, closedAt: Number(closedAt), uid };
  }

  async function circle(id) {
    const [owner, name] = split(id);
    const [witnesses, arbiters, bond, alerts] = decode(["address[]", "address[]", "uint", "uint"],
      await view(encode(SEL.circle, [["address", owner], ["string", name]])));
    return { witnesses, arbiters, bond, alerts: Number(alerts) };
  }

  async function hasCircle(id) {
    const [owner, name] = split(id);
    return decode(["bool"], await view(encode(SEL.hasCircle, [["address", owner], ["string", name]])))[0];
  }

  async function recent() {
    const n = Number(decode(["uint"], await view("0x" + SEL.recentCount))[0]);
    const list = [];
    for (let i = 0; i < Math.min(n, 20); i++) {
      const [owner, name, tree] = decode(["address", "string", "bytes32"], await view(encode(SEL.recent, [["uint", i]])));
      const id = `${owner}:${name}`;
      const t = tree.slice(2).endsWith("0".repeat(24)) ? tree.slice(2, 42) : tree.slice(2);
      list.push(await code(id, t));
    }
    return list;
  }

  async function credit(who) {
    return decode(["uint"], await view(encode(SEL.credit, [["address", who]])))[0];
  }

  // The seal a witness locks: plain sha256, the same bytes as sealOf in the
  // contract. Computed here, so the salt never leaves the browser early.
  async function seal(id, tree, round, who, answer, salt) {
    const [owner, name] = split(id);
    const sha = async (b) => new Uint8Array(await crypto.subtle.digest("SHA-256", b));
    const h = (s) => Uint8Array.from(strip(s).match(/../g), (x) => parseInt(x, 16));
    const parts = [enc.encode("HONEYCLONE/SEAL/EVM/1"), h(word(C.chainId)), h(strip(C.alerts)), h(strip(owner)),
      await sha(enc.encode(name)), h(tree32(tree)), h(word(round)), h(strip(who)), await sha(enc.encode(answer)), h(salt)];
    const all = new Uint8Array(parts.reduce((n, p) => n + p.length, 0));
    let k = 0;
    for (const p of parts) { all.set(p, k); k += p.length; }
    return "0x" + hex(await sha(all));
  }

  // ---------- writing, through the wallet ----------
  const wallet = () => window.ethereum;
  let me = null;

  async function connect() {
    if (!wallet()) throw new Error("No wallet in this browser. Install MetaMask (or another Ethereum wallet), then reload.");
    const [acc] = await wallet().request({ method: "eth_requestAccounts" });
    me = acc.toLowerCase();
    const chain = await wallet().request({ method: "eth_chainId" });
    if (Number(chain) !== C.chainId) {
      try {
        await wallet().request({ method: "wallet_switchEthereumChain", params: [{ chainId: "0x" + C.chainId.toString(16) }] });
      } catch { throw new Error(`Your wallet is on another network. Switch it to ${C.network}.`); }
    }
    return me;
  }

  async function send(data, value = 0n) {
    if (!me) await connect();
    const tx = { from: me, to: C.alerts, data };
    if (value) tx.value = "0x" + BigInt(value).toString(16);
    return wallet().request({ method: "eth_sendTransaction", params: [tx] });
  }

  const join = (id, tree, sealed, bond) => { const [o, n] = split(id); return send(encode(SEL.join, [["address", o], ["string", n], ["bytes32", tree32(tree)], ["bytes32", sealed]]), bond); };
  const open = (id, tree, answer, salt) => { const [o, n] = split(id); return send(encode(SEL.open, [["address", o], ["string", n], ["bytes32", tree32(tree)], ["string", answer], ["bytes32", salt]])); };
  const close = (id, tree) => { const [o, n] = split(id); return send(encode(SEL.close, [["address", o], ["string", n], ["bytes32", tree32(tree)]])); };
  const withdraw = () => send("0x" + SEL.withdraw);
  const makeCircle = (name, witnesses, arbiters, bond) => send(encode(SEL.makeCircle, [["string", name], ["address[]", witnesses], ["address[]", arbiters], ["uint", bond]]));
  // "0.001" ETH -> wei, exactly (no float)
  const wei = (eth) => { const m = String(eth).trim().match(/^(\d+)(?:\.(\d{0,18}))?$/); if (!m) throw new Error("Write the bond as a number, like 0.001."); return BigInt(m[1]) * 10n ** 18n + BigInt((m[2] || "").padEnd(18, "0")); };

  window.HC_EVM = { encode, decode, code, circle, hasCircle, recent, credit, seal, connect, join, open, close, withdraw, makeCircle, wei, me: () => me };
})();
