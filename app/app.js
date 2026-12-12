// Honeyclone app. Everything that comes from the tested project (file names,
// printed output) is shown with textContent, never as HTML.
const TOKEN = document.querySelector('meta[name="token"]').content;
const $ = (id) => document.getElementById(id);
const PASSES = [
  ["now", "Today"],
  ["skip", "Today, long waits cut short"],
  ["win", "As if on Windows"],
  ["mac", "As if on a Mac"],
  ["soon", "In a few weeks"],
  ["far", "In months to 3 years"],
];
// A system and a date in the same machine (a time bomb kept for one system): shown when they run
const COMBINED = { "win+soon": "As if on Windows, in a few weeks", "win+far": "As if on Windows, months to years ahead",
  "mac+soon": "As if on a Mac, in a few weeks", "mac+far": "As if on a Mac, months to years ahead" };
const WORD = { CAUGHT: "Caught.", SUSPECT: "Suspect.", "NOTHING SEEN": "Nothing seen.", "NOT TESTED": "Not tested." };
const SAY = {
  CAUGHT: "This version did what code you install must never do: it reached for a secret, sent data out, stayed on the computer or spread. Do not install or open it on your own computer.",
  "NOTHING SEEN": "Nothing bad was seen: today, with long waits cut short, as if on Windows, as if on a Mac, and on dates ahead. This is not a promise that the code is safe: it may wait for something we cannot give it.",
  SUSPECT: "No theft was seen, but this code does things code you install has no reason to do. Read the signs below before you open it on your own computer.",
  "NOT TESTED": "The project, or the part that matters, could not run here, so we say nothing about it. The notes below say why.",
};
// Signs, not proof: found by reading the code, or seen in the machines (same sentences as honeyclone.py)
const SIGN = {
  "install-runs": (d) => `its install hook (${d}) downloads or runs code from the internet`,
  "runs-at-folder-open": (d) => `starts ${d} as soon as the folder is opened in VS Code`,
  "runs-download": (d) => `downloads a script and runs it (${d})`,
  "runs-hidden-code": (d) => `runs code it decodes first (${d})`,
  obfuscated: (d) => `is scrambled to be unreadable (${d})`,
  "hidden-blob": (d) => `hides a large encoded block next to code that runs things (${d})`,
  "looks-for-secrets": (d) => `names places where browsers and wallets keep secrets (${d})`,
  "starts-with-system": (d) => `sets something to start with the computer (${d})`,
  "chat-webhook": (d) => `holds a ${d} bot address, often used to receive stolen data`,
  "shady-host": (d) => `contacts ${d}, a throwaway host, tunnel or paste site`,
  "ip-lookup": (d) => `asks ${d} where the computer is, as stealers do first`,
  "raw-ip": (d) => `calls an address written in the code: ${d}`,
  "gets-program": (d) => `names a Windows program to download (${d})`,
  "got-program": (d) => `downloaded a program from ${d}`,
  recon: (d) => `asked the system '${d}', what a thief checks first`,
  scanner: (d) => `GuardDog scanner: ${d}`,
  telemetry: (d) => `sends usage statistics to ${d} while installing or loading`,
};
const plainSigns = (list) => (list || []).map((f) => { const i = f.indexOf(":"); const k = i < 0 ? f : f.slice(0, i); return SIGN[k] ? SIGN[k](i < 0 ? "" : f.slice(i + 1)) : f; });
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
function plainFacts(facts) {
  if (!facts || facts === "none") return [];
  return facts.split(",").filter(Boolean).map((f) => {
    const kind = f.startsWith("leaked:machine-name:") ? "leaked:machine-name" : f.split(":")[0];
    const detail = f.slice(kind.length + 1);
    return SAID[kind] ? SAID[kind](detail) : f;
  });
}

const STATE = { CAUGHT: ["caught", "caught"], SUSPECT: ["suspect", "suspect"], "NOTHING SEEN": ["nothing", "nothing seen"], "NOT TESTED": ["not", "not tested"], STOPPED: ["skipped", "stopped: already caught"] };

async function api(path, body) {
  const r = await fetch(path, {
    method: body ? "POST" : "GET",
    headers: { "X-Token": TOKEN, "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.error || "something went wrong");
  return data;
}

function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined) e.textContent = text;
  return e;
}

function clock(t) {
  t = Math.round(t || 0);
  return `${Math.floor(t / 60)}:${String(t % 60).padStart(2, "0")}`;
}

function step(time, label, state, text) {
  const li = el("li");
  li.append(el("time", "", time), el("span", "", label), el("span", `st is-${state}`, text));
  return li;
}

function lightBaits(opened) {
  document.querySelectorAll(".bait").forEach((b) => {
    const hit = opened.some((o) => o.toLowerCase() === b.dataset.path.toLowerCase());
    b.classList.toggle("hit", hit);
    document.querySelector(`path[data-for="${b.dataset.bait}"]`).classList.toggle("on", hit);
  });
}

function showCode(name, files) {
  const lines = [name.replace(/\/$/, "") + "/"];
  const list = files.slice(0, 6);
  list.forEach((f, i) => lines.push(`${i === list.length - 1 && files.length <= 6 ? "└" : "├"} ${f}`));
  if (files.length > 6) lines.push(`└ … ${files.length - 6} more`);
  $("code").textContent = lines.join("\n");
}

function draw(s, start) {
  const fetched = s.events.find((e) => e.step === "fetched");
  const passes = Object.fromEntries(s.events.filter((e) => !["fetched", "read", "known", "scanner"].includes(e.step)).map((e) => [e.step, e]));
  const read = s.events.find((e) => e.step === "read");
  const known = s.events.find((e) => e.step === "known");
  const scanner = s.events.find((e) => e.step === "scanner");
  // Signs found so far, before the machines end: a warning, not a verdict
  const early = [...((read && read.suspect) || []), ...((scanner && scanner.suspect) || [])];
  const steps = $("steps");
  steps.replaceChildren();
  if (fetched) {
    const n = (fetched.packages || 0) + (fetched.wheels || 0);
    steps.append(step(clock(fetched.t), n ? `Code fetched, ${n} packages checked` : "Code fetched", "nothing", "done"));
    const name = s.source.split(/[/:]/).filter(Boolean).pop() || "project";
    showCode(name.replace(/\.git$/, ""), fetched.files || []);
    if (known) steps.append(step(clock(known.t), `Already alerted on Gno (circle ${known.circle})`, "caught", "caught"));
    else if (read) steps.append(step(clock(read.t), "Code read without running it", read.suspect && read.suspect.length ? "suspect" : "nothing", read.suspect && read.suspect.length ? `${read.suspect.length} sign${read.suspect.length > 1 ? "s" : ""}` : "no sign"));
    else if (!s.done) steps.append(step("…", "Reading the code without running it", "run", "working"));
    if (scanner && !known) steps.append(step(clock(scanner.t), "Scanner (GuardDog), beside the machines", scanner.suspect.length ? "suspect" : "nothing", scanner.suspect.length ? `${scanner.suspect.length} sign${scanner.suspect.length > 1 ? "s" : ""}` : "no sign"));
  } else if (s.done) {
    steps.append(step(clock(s.result.seconds), "Code not fetched", "failed", "failed"));
  } else {
    const p = s.progress;
    steps.append(step("…", p ? `Downloading packages: ${p.done} of ${p.total}` : "Fetching the code and its packages", "run", "working"));
  }
  const opened = [];
  let running = !!fetched && !s.done;
  for (const [key, label] of PASSES) {
    const p = passes[key];
    if (p) {
      const [cls, text] = STATE[p.verdict] || ["not", p.verdict.toLowerCase()];
      steps.append(step(clock(p.t), label, cls, text));
      opened.push(...(p.opened || []));
    } else if (running) {
      steps.append(step("…", label, "run", "running"));
      running = false;
    } else {
      steps.append(step("—", label, s.done ? "skipped" : "wait", s.done ? (fetched ? "skipped" : "not run") : "waiting"));
    }
  }
  for (const [key, label] of Object.entries(COMBINED)) {
    const p = passes[key];
    if (!p) continue;
    const [cls, text] = STATE[p.verdict] || ["not", p.verdict.toLowerCase()];
    steps.append(step(clock(p.t), label, cls, text));
    opened.push(...(p.opened || []));
  }
  lightBaits(opened);
  $("elapsed").textContent = s.done ? "" : `Running for ${clock((Date.now() - start) / 1000)}. Each pass runs in its own sealed machine.`;

  const first = Object.values(passes).find((p) => p.verdict === "CAUGHT");
  const v = s.done ? s.result.verdict : first || known ? "CAUGHT" : early.length ? "WAIT-SUSPECT" : "WAIT";
  $("verdict").dataset.v = v;
  $("word").textContent = WORD[v] || (v === "WAIT-SUSPECT" ? "Signs found…" : "Testing…");
  $("say").textContent = SAY[v] || (v === "WAIT-SUSPECT" ? `Do not open this code yet: reading it found ${early.length} sign${early.length > 1 ? "s" : ""} of danger (${plainSigns(early).slice(0, 2).join("; ")}). The machines are still checking, to know if it really steals.` : fetched ? "A machine is running the project with fake secrets." : s.progress && s.progress.total > 200 ? `A big project: ${s.progress.total} packages to download and check. The first time can take several minutes; the next tests reuse them.` : "Fetching the code. Nothing runs on this computer.");
  if (s.done) finish(s);
}

function finish(s) {
  const r = s.result;
  $("room").classList.remove("busy");
  $("go").disabled = false;
  $("go").textContent = "Test it";
  if (r.tree) {
    $("facts").hidden = false;
    const said = plainFacts(r.facts);
    const signs = plainSigns(r.suspect);
    const text = [said.length ? said.map((x) => "• " + x).join("\n") : "", signs.length ? "Signs, not proof:\n" + signs.map((x) => "◦ " + x).join("\n") : ""].filter(Boolean).join("\n\n");
    $("facts").textContent = text ? `${text}\n\nCode fingerprint: ${r.tree}` : `Code fingerprint: ${r.tree}`;  // the raw facts are in the witness line below
  }
  const node = Object.values(r.passes || {}).map((p) => p.node).find(Boolean);
  const b = r.before;
  const was = b ? `This exact version was tested ${b.times === 1 ? "once" : b.times + " times"} before; last time: ${(STATE[b.verdict] || ["", b.verdict])[1]}, on ${new Date(b.at * 1000).toLocaleDateString()}.` : "";
  const why = r.why ? r.why.replace(/[^.]$/, "$&.") : "";  // each note ends its sentence
  const notes = [was, why, node ? `Ran with Node ${node}.` : "", r.partial && r.partial.length ? `Not tried: ${r.partial.join("; ")}.` : ""].filter(Boolean).join(" ");
  $("notes").hidden = !notes;
  $("notes").textContent = notes ? `Notes: ${notes}` : "";
  const out = Object.values(r.passes || {}).map((p) => p.output).filter(Boolean).join("\n—\n");
  $("details").hidden = !out;
  $("output").textContent = out;
  if (r.verdict === "CAUGHT" && r.tree) {
    $("share").hidden = false;
    $("sharecode").textContent = `${r.tree} ${r.answer || r.facts}`;  // the stable answer witnesses seal
    $("sharetext").textContent = s.private
      ? "This project is private: the result stays on this computer. Witnesses can only confirm it if they get access to the same version."
      : "One test is not proof. Three witnesses of a circle test the same version on their own, then the alert becomes public on Gno and nobody can erase it.";
  }
  loadHistory();
}

async function follow(id) {
  const start = Date.now();
  for (;;) {
    let s;
    try {
      s = await api(`/api/scan/${id}`);
    } catch (e) {
      return fail(e.message);
    }
    draw(s, start);
    if (s.done) return;
    await new Promise((ok) => setTimeout(ok, 1000));
  }
}

function fail(msg) {
  $("error").hidden = false;
  $("error").textContent = msg;
  $("go").disabled = false;
  $("go").textContent = "Test it";
  $("room").classList.remove("busy");
}

async function loadHistory() {
  const h = await api("/api/history").catch(() => []);
  $("past").hidden = !h.length;
  $("history").replaceChildren(...h.reverse().map((x) => {
    const li = el("li");
    li.append(el("span", "mono", x.source), el("span", "", (STATE[x.verdict] || ["", x.verdict])[1]));
    return li;
  }));
}

// ?source=<git link> (from the browser extension) fills the field. It never starts a
// test by itself: a web page could link here, so a person always clicks "Test it".
{
  const asked = new URLSearchParams(location.search).get("source") || "";
  if (/^https:\/\/(github\.com|gitlab\.com|codeberg\.org)\/[\w.-]+\/[\w.-]+\/?$/.test(asked)) $("source").value = asked;
}

$("form").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const source = $("source").value.trim();
  $("error").hidden = true;
  if (!source) return fail("Paste a git link, or the path of a folder.");
  $("go").disabled = true;
  $("go").textContent = "Testing…";
  $("run").hidden = false;
  $("share").hidden = true;
  $("facts").hidden = $("notes").hidden = $("details").hidden = true;
  $("room").classList.add("busy");
  lightBaits([]);
  reset();
  try {
    const { id } = await api("/api/scan", { source, private: $("private").checked });
    follow(id);
  } catch (e) {
    $("run").hidden = true;  // refused before starting: no test to show
    fail(e.message);
  }
});

// A new test starts from an empty room: nothing of the previous project stays.
function reset() {
  $("code").replaceChildren(el("span", "dim", "your project"));
  $("steps").replaceChildren();
  $("verdict").dataset.v = "WAIT";
  $("word").textContent = "Testing…";
  $("say").textContent = "Fetching the code. Nothing runs on this computer.";
  $("facts").textContent = $("notes").textContent = $("output").textContent = "";
  $("elapsed").textContent = "";
}

$("copy").addEventListener("click", async () => {
  await navigator.clipboard.writeText($("sharecode").textContent).catch(() => {});
  $("copy").textContent = "Copied";
  setTimeout(() => ($("copy").textContent = "Copy for witnesses"), 1500);
});

loadHistory();
