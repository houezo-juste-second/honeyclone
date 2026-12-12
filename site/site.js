// Honeyclone public site: reads the alerts realm, helps witnesses sign with Adena.
"use strict";
const C = window.HONEYCLONE;
const $ = (id) => document.getElementById(id);
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
const HEX = /^[0-9a-f]{40}([0-9a-f]{24})?$/;
const CIRCLE = /^g1[a-z0-9]{38}:[a-z0-9-]{3,32}$/;
const ANSWER = /^[a-z0-9.\/:,_-]{1,200}$/;

// The facts of a verdict, as plain sentences. A fact is "kind:detail", for
// example sent-data-to:webhook.site. Unknown kinds are shown as they are.
const RAN = {
  powershell: "ran a hidden PowerShell command that fetches code (Windows)", pwsh: "ran a hidden PowerShell command that fetches code (Windows)",
  cmd: "ran a hidden Windows command that fetches code", reg: "set itself to start with Windows", schtasks: "scheduled itself to run again (Windows)",
  certutil: "downloaded or decoded a program with certutil (Windows)", bitsadmin: "downloaded a program in the background (Windows)",
  mshta: "ran a script through mshta (Windows)", regsvr32: "loaded code from the internet through regsvr32 (Windows)", rundll32: "ran code through rundll32 (Windows)",
  wmic: "started a hidden process through wmic (Windows)", osascript: "showed a fake password window (Mac)", security: "read passwords from the keychain (Mac)",
  launchctl: "set itself to start with the Mac", xattr: "removed the quarantine of a downloaded file (Mac)", spctl: "tried to turn off Mac app checks",
  csrutil: "tried to turn off Mac system protection", dscl: "checked the Mac login password",
};
const SAID = {
  read: (d) => `opened ${d}, a fake secret`,
  changed: (d) => `changed ${d}, so it comes back later`,
  spread: () => "slipped a copy of itself into another project's commit",
  "known-malware": (d) => { const i = d.lastIndexOf(":"); return `depends on ${d.slice(0, i).replace("@any", "")}, known malware (${d.slice(i + 1)} on osv.dev)`; },
  registry: (d) => `swapped the package registry for an unknown one: ${d}`,
  "leaked:machine-name": (d) => `sent the computer's name to ${d}`,
  "sent-to": (d) => `called ${d}, a service made to collect what scripts send`,
  "sent-data-to": (d) => `sent data to ${d} while installing or loading`,
  sabotage: (d) => (d === "disk-filled" ? "tried to fill the disk so the test would fail" : "started thousands of processes so the test would fail"),
  ran: (d) => RAN[d.replace(/\.exe$/i, "")] || `ran ${d}`,
  "ran-download": (d) => `downloaded code from ${d} and ran it while installing or loading`,
  "tests-sent-to": (d) => `its tests sent data to ${d} (told, not judged: tests may call their own service)`,
  sent: () => "sent a fake secret out",
};
const KIND_WORDS = { secrets: "opened fake secrets", persists: "set itself to come back later", spreads: "slipped into another project's commits",
  "machine-name": "sent the computer's name out", collector: "called a service made to collect what scripts send", uploads: "sent data out while installing or loading",
  sabotage: "tried to break the test", "os-commands": "ran hidden system commands", "downloads-code": "downloaded code and ran it",
  registry: "swapped the package registry", "known-malware": "depends on known malware (osv.dev)", unknown: "did what installed code must never do" };
function plainFacts(facts) {
  if (!facts || facts === "none") return [];
  if (facts.startsWith("caught:")) return facts.slice(7).split(",").filter(Boolean).map((k) => KIND_WORDS[k] || k);  // a witness answer
  return facts.split(",").filter(Boolean).map((f) => {
    const kind = f.startsWith("leaked:machine-name:") ? "leaked:machine-name" : f.split(":")[0];
    const detail = f.slice(kind.length + 1);
    return SAID[kind] ? SAID[kind](detail) : f;
  });
}

// The first fact in words, the others counted; the exact facts on hover
function didCell(facts) {
  const said = plainFacts(facts);
  const c = el("span", null, said.length ? said[0] + (said.length > 1 ? ` (+${said.length - 1} more)` : "") : "—");
  if (facts) c.title = facts;
  return c;
}

// ---------- reading the chain ----------
const b64 = (s) => btoa(String.fromCharCode(...new TextEncoder().encode(s)));
const unb64 = (s) => new TextDecoder().decode(Uint8Array.from(atob(s), (c) => c.charCodeAt(0)));
const q = (s) => JSON.stringify(String(s)); // a Go string literal for qeval

async function qeval(expr) {
  const r = await fetch(C.rpc, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ jsonrpc: "2.0", id: 1, method: "abci_query", params: ["vm/qeval", b64(`${C.alerts}.${expr}`), "0", false] }),
  });
  const res = (await r.json()).result?.response?.ResponseBase;
  if (!res) throw new Error("the Gno node did not answer");
  if (res.Error) throw new Error(unb64(res.Log || "") || "refused");
  return unb64(res.Data || "");
}
// qeval returns ("text" string): keep the text only
const str = (out) => { const m = out.match(/^\("((?:[^"\\]|\\.)*)" string\)/s); return m ? JSON.parse(`"${m[1]}"`) : out; };
const json = async (expr) => JSON.parse(str(await qeval(expr)));

// ---------- circles the visitor trusts (kept in the browser) ----------
const store = {
  get circles() { try { return JSON.parse(localStorage.getItem("br.circles")) ?? C.circles; } catch { return C.circles; } },
  set circles(v) { localStorage.setItem("br.circles", JSON.stringify(v)); },
  get rounds() { try { return JSON.parse(localStorage.getItem("br.rounds")) ?? []; } catch { return []; } },
  set rounds(v) { localStorage.setItem("br.rounds", JSON.stringify(v)); },
};

const WORDS = {
  alert: ["Alert", "Witnesses saw this exact version reach for bait: invented keys or wallets. Do not run it on a computer that matters."],
  disputed: ["Disputed alert", "There was an alert and someone challenged it. Three arbiters decide. Until then it still counts as an alert."],
  testing: ["Being tested", "Witnesses have locked sealed answers for this version. Nothing is decided yet."],
  retracted: ["Alert withdrawn", "The arbiters found the alert was wrong. That still does not mean the code is safe."],
  nothing: ["Nothing seen", "Witnesses tested this version and saw no attempt on the bait. That is not a promise of safety: code can wait for a better moment."],
  "no agreement": ["No agreement", "Witnesses did not agree on what they saw. Test it yourself in the Honeyclone app."],
  unknown: ["Nothing recorded", "No circle you trust has looked at this version. That says nothing about safety: test it yourself in the Honeyclone app first."],
};
const RANK = ["alert", "disputed", "testing", "no agreement", "nothing", "retracted", "unknown"];

function show(v, word, say) {
  $("answer").dataset.v = v;
  $("word").textContent = word;
  $("say").textContent = say;
}

// A GitHub link gives a commit; its tree fingerprint is what the realm knows.
async function treeOf(input) {
  const s = input.trim();
  if (HEX.test(s.toLowerCase())) return { tree: s.toLowerCase(), from: "fingerprint" };
  const m = s.match(/^(?:https?:\/\/)?(?:www\.)?github\.com\/([\w.-]+)\/([\w.-]+?)(?:\.git)?(?:\/(?:tree|commit)\/([^?#]+))?\/?(?:[?#].*)?$/i);
  if (!m) throw new Error("Paste a github.com link or a 40-character fingerprint.");
  const [, owner, repo, ref] = m;
  const r = await fetch(`https://api.github.com/repos/${owner}/${repo}/commits/${encodeURIComponent(ref ? decodeURIComponent(ref) : "HEAD")}`, { headers: { Accept: "application/vnd.github+json" } });
  if (r.status === 404) throw new Error("GitHub does not show this project. It may be private: use the fingerprint the Honeyclone app printed.");
  if (r.status === 403 || r.status === 429) throw new Error("GitHub limits lookups from this network for a while. Paste the fingerprint instead.");
  if (!r.ok) throw new Error(`GitHub answered ${r.status}. Paste the fingerprint instead.`);
  const c = await r.json();
  return { tree: c.commit.tree.sha, from: `${owner}/${repo} at commit ${c.sha.slice(0, 12)}` };
}

$("lookup").addEventListener("submit", async (e) => {
  e.preventDefault();
  const input = $("what").value;
  if (!input.trim()) return $("what").focus();
  $("ask").disabled = true;
  $("facts").hidden = true;
  $("bycircle").replaceChildren();
  show("wait", "Looking…", "Reading the alerts realm on Gno.");
  try {
    const { tree, from } = await treeOf(input);
    const circles = store.circles;
    if (!circles.length) {
      show("idle", "Choose a circle first", "Nothing here means anything until you pick whose witnesses you believe. Add a circle below.");
      return;
    }
    const rows = await Promise.all(circles.map(async (id) => {
      try { return { id, code: await json(`Code(${q(id)},${q(tree)})`) }; } catch (err) { return { id, error: err.message }; }
    }));
    const states = rows.map((r) => (r.code ? r.code.state : r.error ? "error" : "unknown"));
    const worst = RANK.find((s) => states.includes(s)) ?? "unknown";
    const best = rows.find((r) => r.code && r.code.state === worst)?.code;
    const [word, say] = WORDS[worst];
    show(worst === "nothing" ? "none" : worst === "unknown" || worst === "no agreement" || worst === "retracted" ? "idle" : worst, word, say);
    const dl = $("facts");
    dl.replaceChildren();
    const add = (k, v) => { dl.append(el("dt", null, k), el("dd", null, v)); };
    add("Version", from);
    add("Fingerprint", tree);
    if (best?.facts) add("What it did", plainFacts(best.facts).join("; ") || best.facts);
    if (best?.closedAt) add("Decided", new Date(best.closedAt * 1000).toISOString().slice(0, 16).replace("T", " ") + " UTC");
    dl.hidden = false;
    for (const r of rows) {
      const li = el("li");
      const s = r.code ? r.code.state : r.error ? "unreadable" : "unknown";
      li.append(el("span", `pill ${s}`, s), el("span", "mono", r.id));
      $("bycircle").append(li);
    }
  } catch (err) {
    show("idle", "Could not look it up", err.message);
  } finally {
    $("ask").disabled = false;
  }
});

// ---------- last alerts ----------
async function loadRecent() {
  const box = $("ledger");
  try {
    const list = await json("Recent()");
    box.replaceChildren();
    if (!list.length) { box.append(el("div", "empty", "No alert yet. That is the hope; it is not a promise.")); return; }
    for (const a of list.slice(0, 30)) {
      const row = el("div", "row");
      row.setAttribute("role", "row");
      const code = el("button", "code", a.tree.slice(0, 12));
      code.type = "button";
      code.title = a.tree;
      code.addEventListener("click", () => { $("what").value = a.tree; if (!store.circles.includes(a.circle)) store.circles = [...store.circles, a.circle], drawCircles(); $("lookup").requestSubmit(); $("top").scrollIntoView(); });
      const cells = [code, el("span", `pill ${a.state}`, a.state), didCell(a.facts), Object.assign(el("span", "mono", a.circle), { title: a.circle }), el("span", null, a.closedAt ? new Date(a.closedAt * 1000).toISOString().slice(0, 10) : "—")];
      for (const c of cells) { const w = el("span"); w.setAttribute("role", "cell"); w.append(c); row.append(w); }
      box.append(row);
    }
    $("recentnote").textContent = `Read from ${C.alerts} just now.`;
  } catch (err) {
    box.replaceChildren(el("div", "empty", `The Gno node cannot be reached (${err.message}). The alerts are still there; try again later.`));
  }
}

// ---------- circles ----------
async function drawCircles() {
  const ul = $("circlelist");
  ul.replaceChildren();
  const list = store.circles;
  if (!list.length) ul.append(el("li", "none", "No circle yet. Add the id of a circle someone you trust runs."));
  for (const id of list) {
    const li = el("li");
    const meta = el("span", "meta", "Reading…");
    const rm = el("button", "ghost", "Remove");
    rm.type = "button";
    rm.setAttribute("aria-label", `Remove circle ${id}`);
    rm.addEventListener("click", () => { store.circles = store.circles.filter((x) => x !== id); drawCircles(); fillDesk(); });
    li.append(el("span", "id", id), meta, rm);
    ul.append(li);
    json(`Circle(${q(id)})`).then((c) => {
      meta.textContent = `${c.witnesses.length} witnesses, 3 arbiters, bond ${(c.bond / 1e6).toLocaleString()} GNOT, ${c.alerts} alert${c.alerts === 1 ? "" : "s"}`;
    }).catch(() => { meta.textContent = "Not found on this chain."; });
  }
  fillDesk();
}

$("addcircle").addEventListener("submit", async (e) => {
  e.preventDefault();
  const id = $("circleid").value.trim();
  const err = $("circleerror");
  err.hidden = true;
  if (!CIRCLE.test(id)) { err.textContent = "A circle id looks like g1… (38 letters and digits), a colon, then its name."; err.hidden = false; return; }
  try {
    if (!str(await qeval(`HasCircle(${q(id)})`)).includes("true")) throw new Error();
  } catch { err.textContent = "No circle with this id on the chain."; err.hidden = false; return; }
  if (!store.circles.includes(id)) store.circles = [...store.circles, id];
  $("circleid").value = "";
  drawCircles();
});

// ---------- Adena ----------
let me = null;
const adena = () => window.adena;

async function connect() {
  if (!adena()) { $("whoami").textContent = "Adena is not installed in this browser. Get it from adena.app, then reload."; return null; }
  await adena().AddEstablish("Honeyclone");
  const acc = await adena().GetAccount();
  if (acc.status !== "success") { $("whoami").textContent = "Adena did not share an account."; return null; }
  me = acc.data.address;
  if (acc.data.chainId && acc.data.chainId !== C.chainId) {
    $("whoami").textContent = `Adena is on ${acc.data.chainId}; switch it to ${C.chainId}.`;
    try { await adena().SwitchNetwork(C.chainId); } catch { /* the person switches by hand */ }
  } else $("whoami").textContent = `Signed in as ${me}. Every action asks Adena first.`;
  $("connect").textContent = me.slice(0, 8) + "…" + me.slice(-4);
  $("connect").classList.add("on");
  drawRounds();
  return me;
}
$("connect").addEventListener("click", connect);

async function call(func, args, send = 0) {
  if (!me && !(await connect())) throw new Error("Connect Adena first.");
  const r = await adena().DoContract({
    messages: [{ type: "/vm.m_call", value: { caller: me, send: send ? `${send}ugnot` : "", pkg_path: C.alerts, func, args: args.map(String) } }],
    gasFee: C.gas.fee, gasWanted: C.gas.wanted,
  });
  if (r.status !== "success") throw new Error(r.message || r.data?.message || "Adena refused the transaction.");
  return r;
}

// ---------- witness desk ----------
const hex = (bytes) => [...bytes].map((b) => b.toString(16).padStart(2, "0")).join("");
async function seal(circle, tree, round, who, answer, salt) {
  const text = ["HONEYCLONE/SEAL/1", C.alerts, circle, tree, String(round), who, answer, salt].map((p) => `${new TextEncoder().encode(p).length}:${p},`).join("");
  return hex(new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text))));
}

function fillDesk() {
  const sel = $("jcircle");
  sel.replaceChildren(...store.circles.map((id) => { const o = el("option", null, id); o.value = id; return o; }));
  if (!store.circles.length) sel.append(el("option", null, "Add a circle above first"));
}

function fail(id, msg) { const p = $(id); p.textContent = msg; p.className = "error"; p.hidden = !msg; }
function good(id, msg) { const p = $(id); p.textContent = msg; p.className = "error ok"; p.hidden = false; }

$("join").addEventListener("submit", async (e) => {
  e.preventDefault();
  fail("jerror", "");
  const circle = $("jcircle").value;
  const [tree, answer] = $("jline").value.trim().toLowerCase().split(/\s+/);
  if (!CIRCLE.test(circle)) return fail("jerror", "Choose a circle.");
  if (!HEX.test(tree || "")) return fail("jerror", "The line starts with the 40-character fingerprint from the app.");
  if (!ANSWER.test(answer || "")) return fail("jerror", "After the fingerprint comes what you saw, for example read:.ssh/id_ed25519, or none.");
  $("jgo").disabled = true;
  try {
    if (!me && !(await connect())) throw new Error("Connect Adena first.");
    const c = await json(`Circle(${q(circle)})`);
    if (!c.witnesses.includes(me)) throw new Error("This account is not a witness of that circle.");
    const now = await json(`Code(${q(circle)},${q(tree)})`).catch(() => null);
    // a new round starts when there is none or the last one is closed
    const round = now && now.phase !== "closed" ? now.round : (now ? now.round + 1 : 1);
    const salt = hex(crypto.getRandomValues(new Uint8Array(32)));
    const sealed = await seal(circle, tree, round, me, answer, salt);
    // keep the salt before sending: without it the answer can never be opened
    var at = Date.now();
    store.rounds = [...store.rounds, { circle, tree, round, who: me, answer, salt, at }];
    await call("Join", [circle, tree, sealed], c.bond);
    good("jerror", `Locked for round ${round}. Come back to open it when the opening time starts.`);
    $("jline").value = "";
  } catch (err) {
    if (typeof at !== "undefined") store.rounds = store.rounds.filter((r) => r.at !== at);
    fail("jerror", err.message);
  } finally {
    $("jgo").disabled = false;
    drawRounds();
  }
});

async function drawRounds() {
  const ul = $("rounds");
  const mine = store.rounds.filter((r) => !me || r.who === me);
  ul.replaceChildren();
  if (!mine.length) { ul.append(el("li", "none", "No round yet.")); }
  for (const r of mine.slice().reverse()) {
    const li = el("li");
    const top = el("div", "top");
    const state = el("span", "pill", "…");
    top.append(el("span", "mono", `${r.tree.slice(0, 12)}  ${r.answer}`), state);
    const when = el("span", "when", `${r.circle.split(":")[1]}, round ${r.round}`);
    const acts = el("div", "acts");
    li.append(top, when, acts);
    ul.append(li);
    json(`Code(${q(r.circle)},${q(r.tree)})`).then((c) => {
      if (!c || c.round !== r.round) { state.textContent = c ? "older round" : "not on chain"; return; }
      state.textContent = c.phase === "closed" ? c.state : c.phase;
      state.className = `pill ${c.state}`;
      const btn = (label, fn) => { const b = el("button", "ghost", label); b.type = "button"; b.addEventListener("click", async () => { b.disabled = true; fail("rerror", ""); try { await fn(); good("rerror", `${label}: done.`); } catch (err) { fail("rerror", err.message); } drawRounds(); }); acts.append(b); };
      if (c.phase === "open" && r.who === me) btn("Open my answer", () => call("Open", [r.circle, r.tree, r.answer, r.salt]));
      if (c.phase === "ready") btn("Count the answers", () => call("Close", [r.circle, r.tree]));
      if (c.phase === "closed") $("withdraw").hidden = !me;
    }).catch(() => { state.textContent = "unreadable"; });
  }
}

$("withdraw").addEventListener("click", async () => {
  try { await call("Withdraw", []); good("rerror", "Your free bonds were sent to your account."); } catch (err) { fail("rerror", err.message); }
});

$("backup").addEventListener("click", () => {
  const blob = new Blob([JSON.stringify(store.rounds, null, 2)], { type: "application/json" });
  const a = el("a");
  a.href = URL.createObjectURL(blob);
  a.download = `honeyclone-salts-${new Date().toISOString().slice(0, 10)}.json`;
  a.click();
  URL.revokeObjectURL(a.href);
});

$("net").textContent = `${C.alerts} on ${C.chainId}`;
drawCircles();
loadRecent();
drawRounds();
