// Honeyclone browser extension: the network questions (OSV.dev, npm, PyPI,
// GitHub, Gno) are asked here; the pages only show the answers.
"use strict";
const DEFAULTS = {
  rpc: "https://rpc.onyx.testnets.gno.land",
  alerts: "gno.land/r/g103kg8hm52cs0qnf2ldv6h8h86wdwcnqxdqk6kk/honeyclone/alerts",
  circles: ["g103kg8hm52cs0qnf2ldv6h8h86wdwcnqxdqk6kk:honeyclone-demo"],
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

const b64 = (s) => btoa(String.fromCharCode(...new TextEncoder().encode(s)));
async function gno(owner, repo) {
  const s = await settings();
  const c = await json(`https://api.github.com/repos/${owner}/${repo}/commits/HEAD`, { headers: { Accept: "application/vnd.github+json" } });
  const tree = c.commit.tree.sha;
  for (const circle of s.circles) {
    const q = `${s.alerts}.Code(${JSON.stringify(circle)},${JSON.stringify(tree)})`;
    try {
      const r = await json(s.rpc, { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ jsonrpc: "2.0", id: 1, method: "abci_query", params: ["vm/qeval", b64(q), "0", false] }) });
      const data = r.result && r.result.response && r.result.response.ResponseBase && r.result.response.ResponseBase.Data;
      const text = data ? new TextDecoder().decode(Uint8Array.from(atob(data), (ch) => ch.charCodeAt(0))) : "";
      const m = text.match(/^\("(.*)" string\)$/s);
      const code = m ? JSON.parse(JSON.parse(`"${m[1]}"`)) : null;
      if (code && (code.state === "alert" || code.state === "disputed")) return { tree, circle, state: code.state, facts: code.facts || "" };
    } catch { /* this circle could not be asked: the next one */ }
  }
  return { tree, state: "none" };
}

chrome.runtime.onMessage.addListener((msg, _sender, reply) => {
  const job = msg.kind === "osv" ? osv(msg.eco, msg.name, msg.version)
    : msg.kind === "gno" ? gno(msg.owner, msg.repo)
    : msg.kind === "settings" ? settings() : Promise.reject(new Error("unknown question"));
  job.then((r) => reply({ ok: true, r }), (e) => reply({ ok: false, error: String(e.message || e) }));
  return true;  // the answer comes later
});
