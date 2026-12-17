// Honeyclone browser extension: the network questions (OSV.dev, npm, PyPI,
// GitHub, Base) are asked here; the pages only show the answers.
"use strict";
const DEFAULTS = {
  rpc: "https://sepolia.base.org",  // a public Base node
  alerts: "",                       // the HoneycloneAlerts contract, once deployed
  circles: [],                      // "0x<owner>:<name>"
  app: "http://127.0.0.1:8411/",
};
const settings = () => chrome.storage.sync.get(DEFAULTS);
const json = async (url, init) => { const r = await fetch(url, init); if (!r.ok) throw Object.assign(new Error(`HTTP ${r.status}`), { status: r.status }); return r.json(); };

// The version that would be installed; "gone" when the registry took the package down
async function latest(eco, name) {
  try {
    if (eco === "npm") { const v = (await json(`https://registry.npmjs.org/${name.replace("/", "%2F")}/latest`)).version; return String(v).endsWith("-security") ? "gone" : v; }
    return (await json(`https://pypi.org/pypi/${encodeURIComponent(name)}/json`)).info.version;
  } catch (e) { return e.status === 404 ? "gone" : ""; }
}

async function osv(eco, name, version) {
  const v = version || await latest(eco, name);
  const body = { package: { name, ecosystem: eco }, ...(v && v !== "gone" ? { version: v } : {}) };
  const r = await json("https://api.osv.dev/v1/query", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const mal = (r.vulns || []).map((x) => x.id).filter((id) => id.startsWith("MAL-"));
  return { version: v === "gone" ? "" : v, gone: v === "gone", mal };
}

// look(owner, name, tree) on the alerts contract, encoded by hand (no library)
const word = (n) => BigInt(n).toString(16).padStart(64, "0");
function lookData(circle, tree) {
  const [owner, name] = circle.split(":");
  const b = [...new TextEncoder().encode(name)].map((x) => x.toString(16).padStart(2, "0")).join("");
  return "0x2be7556d" + owner.slice(2).padStart(64, "0") + word(0x60) + tree.padEnd(64, "0") + word(b.length / 2) + b.padEnd(Math.ceil(b.length / 64) * 64, "0");
}
function twoStrings(h) {
  const d = h.slice(2), num = (i) => Number(BigInt("0x" + d.slice(i * 2, i * 2 + 64)));
  return [0, 32].map((k) => { const o = num(k), n = num(o); if (n > 4096) throw new Error("bad answer");
    return new TextDecoder().decode(Uint8Array.from(d.slice((o + 32) * 2, (o + 32 + n) * 2).match(/../g) || [], (x) => parseInt(x, 16))); });
}

async function chain(owner, repo) {
  const s = await settings();
  const c = await json(`https://api.github.com/repos/${owner}/${repo}/commits/HEAD`, { headers: { Accept: "application/vnd.github+json" } });
  const tree = c.commit.tree.sha;
  if (!/^0x[0-9a-fA-F]{40}$/.test(s.alerts)) return { tree, state: "none" };
  for (const circle of s.circles) {
    try {
      const r = await json(s.rpc, { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ jsonrpc: "2.0", id: 1, method: "eth_call", params: [{ to: s.alerts, data: lookData(circle, tree) }, "latest"] }) });
      if (!r.result) continue;
      const [state, facts] = twoStrings(r.result);
      if (state === "alert" || state === "disputed") return { tree, circle, state, facts };
    } catch { /* this circle could not be asked: the next one */ }
  }
  return { tree, state: "none" };
}

chrome.runtime.onMessage.addListener((msg, _sender, reply) => {
  const job = msg.kind === "osv" ? osv(msg.eco, msg.name, msg.version)
    : msg.kind === "chain" ? chain(msg.owner, msg.repo)
    : msg.kind === "settings" ? settings() : Promise.reject(new Error("unknown question"));
  job.then((r) => reply({ ok: true, r }), (e) => reply({ ok: false, error: String(e.message || e) }));
  return true;  // the answer comes later
});
