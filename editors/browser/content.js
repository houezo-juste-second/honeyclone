// Shows Honeyclone's answer on npm, PyPI and GitHub pages. Everything from the
// network is written with textContent: a page can never turn it into HTML.
"use strict";
const ask = (msg) => new Promise((ok) => chrome.runtime.sendMessage(msg, (r) => ok(r || { ok: false })));

function banner(kind, lines, link) {
  document.getElementById("honeyclone-banner")?.remove();
  const box = document.createElement("div");
  box.id = "honeyclone-banner";
  box.className = "hc-" + kind;
  const title = document.createElement("strong");
  title.textContent = "Honeyclone";
  box.append(title);
  for (const l of lines) { const p = document.createElement("span"); p.textContent = l; box.append(p); }
  if (link) { const a = document.createElement("a"); a.textContent = link.text; a.href = link.href; a.target = "_blank"; a.rel = "noopener"; box.append(a); }
  const close = document.createElement("button");
  close.textContent = "×"; close.title = "Hide"; close.onclick = () => box.remove();
  box.append(close);
  document.body.append(box);
}

async function packagePage(eco, name, version) {
  const a = await ask({ kind: "osv", eco, name, version });
  if (!a.ok) return;
  const label = `${name}${a.r.version ? "@" + a.r.version : ""}`;
  if (a.r.mal.length) banner("bad", [`${label} is known malware (${a.r.mal.join(", ")} on osv.dev).`, "Do not install it."]);
  else if (a.r.gone) banner("warn", [`${name} was taken down by the registry.`, "Do not install it from elsewhere."]);
  else banner("ok", [`${label}: not known as malware (osv.dev).`, "This is not a test of what it does."]);
}

async function repoPage(owner, repo) {
  const s = await ask({ kind: "settings" });
  const link = { text: "Test it before cloning", href: `${(s.ok && s.r.app) || "http://127.0.0.1:8411/"}?source=${encodeURIComponent(`https://github.com/${owner}/${repo}`)}` };
  const a = await ask({ kind: "chain", owner, repo });
  if (a.ok && a.r.state !== "none") banner("bad", [`Witnesses on Base have an ${a.r.state} about this exact version (circle ${a.r.circle}).`, "Do not clone, install or open it."], link);
  else banner("ok", ["No alert about this version on Base.", "Test it in the sealed machine before you run it."], link);
}

const path = location.pathname.split("/").filter(Boolean).map(decodeURIComponent);
if (location.host === "www.npmjs.com" && path[0] === "package") {
  const scoped = path[1] && path[1].startsWith("@");
  const name = scoped ? `${path[1]}/${path[2]}` : path[1];
  const rest = path.slice(scoped ? 3 : 2);
  if (name) packagePage("npm", name, rest[0] === "v" ? rest[1] : null);
} else if (location.host === "pypi.org" && path[0] === "project" && path[1]) {
  packagePage("PyPI", path[1], path[2] || null);
} else if (location.host === "github.com" && path.length >= 2 && !["settings", "orgs", "marketplace", "topics", "search", "notifications", "login"].includes(path[0])
           && (path.length === 2 || path[2] === "tree")) {
  repoPage(path[0], path[1].replace(/\.git$/, ""));
}
