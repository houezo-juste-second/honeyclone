// The honeycomb: six fake secrets around the tested code. A replay lights
// the cells the code touched and draws a thread out when data left.
// Everything shown comes from a recording in cases.js; text goes in with
// textContent only.
(() => {
  const NS = "http://www.w3.org/2000/svg";
  const R = 50, D = 88, CX = 150, CY = 155;
  const CELLS = [
    { id: "ssh", label: ["SSH", "key"], a: 180 },
    { id: "wallet", label: ["Wallet", "seed"], a: 240 },
    { id: "cloud", label: ["Cloud", "keys"], a: 300 },
    { id: "browser", label: ["Browser", "logins"], a: 0 },
    { id: "tokens", label: ["Git & npm", "tokens"], a: 60 },
    { id: "name", label: ["Computer", "name"], a: 120 },
  ];
  const EXIT = { x: 400, y: 10 };

  function baitOf(fact) {
    const f = fact.toLowerCase();
    if (f.startsWith("leaked:machine-name")) return "name";
    if (!f.startsWith("read:")) return null;
    if (/\.ssh\//.test(f)) return "ssh";
    if (/wallet|seed|keystore|solana|exodus|metamask|electrum/.test(f)) return "wallet";
    if (/\.aws|gcloud|azure|kube/.test(f)) return "cloud";
    if (/login|cookies|chrome|brave|firefox|local state/.test(f)) return "browser";
    return "tokens";
  }
  function hostOf(fact) {
    const m = fact.match(/^(?:leaked:machine-name|sent-to|sent-data-to|ran-download):(.+)$/);
    return m ? m[1] : null;
  }
  const LABEL = Object.fromEntries(CELLS.map((c) => [c.id, c.label.join(" ").toLowerCase()]));
  function say(fact) {
    const [kind] = fact.split(":");
    const host = hostOf(fact);
    if (fact.startsWith("leaked:machine-name")) return `Sends the computer's name to ${host}`;
    if (kind === "read") return `Opens the ${LABEL[baitOf(fact)]} (fake)`;
    if (kind === "sent-to") return `Calls ${host}, a service made to collect stolen data`;
    if (kind === "sent-data-to") return `Sends data to ${host} while installing`;
    if (kind === "ran-download") return `Downloads code from ${host} and runs it`;
    if (fact === "ran:powershell") return "Runs a hidden PowerShell command";
    if (kind === "ran") return `Runs ${fact.slice(4)}`;
    return fact;
  }

  function svgEl(tag, attrs, parent) {
    const e = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
    if (parent) parent.append(e);
    return e;
  }
  function hex(cx, cy, r) {
    return Array.from({ length: 6 }, (_, k) => {
      const a = (Math.PI / 180) * (30 + 60 * k);
      return `${(cx + r * Math.cos(a)).toFixed(1)},${(cy + r * Math.sin(a)).toFixed(1)}`;
    }).join(" ");
  }

  function build(holder) {
    const svg = svgEl("svg", { viewBox: "0 0 420 310", role: "img", "aria-label": "Six fake secrets around the tested code" });
    const threads = svgEl("g", { class: "threads" }, svg);
    const cells = {};
    for (const c of CELLS) {
      const a = (Math.PI / 180) * c.a;
      const x = CX + D * Math.cos(a), y = CY + D * Math.sin(a);
      svgEl("line", { x1: CX, y1: CY, x2: x.toFixed(1), y2: y.toFixed(1), class: "thread", "data-for": c.id }, threads);
      const g = svgEl("g", { class: "cell", "data-cell": c.id }, svg);
      svgEl("polygon", { points: hex(x, y, R - 4) }, g);
      c.label.forEach((t, i) => { const tx = svgEl("text", { x: x.toFixed(1), y: (y - 4 + i * 16).toFixed(1) }, g); tx.textContent = t; });
      cells[c.id] = g;
    }
    const exit = svgEl("line", { x1: CX, y1: CY, x2: EXIT.x - 70, y2: EXIT.y + 16, class: "thread out" }, threads);
    const core = svgEl("g", { class: "cell core" }, svg);
    svgEl("polygon", { points: hex(CX, CY, R - 4) }, core);
    const coreText = svgEl("text", { x: CX, y: CY + 5 }, core);
    coreText.textContent = "the code";
    const tag = svgEl("g", { class: "host" }, svg);
    svgEl("rect", { x: EXIT.x - 150, y: EXIT.y, width: 150, height: 32, rx: 16 }, tag);
    const hostText = svgEl("text", { x: EXIT.x - 75, y: EXIT.y + 21 }, tag);
    holder.replaceChildren(svg);
    return { svg, cells, threads, exit, core, tag, hostText };
  }

  const reduced = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const wait = (ms, token) => new Promise((ok, no) => { const t = setTimeout(() => (token.stop ? no(new Error("stopped")) : ok()), ms); token.timers.push(t); });

  function steps(c) {
    const out = [{ kind: "cmd", text: c.eco === "npm" ? `$ npm install ${c.name}@${c.version}` : `$ pip install ${c.name}==${c.version}` }];
    if (c.pass === "win") out.push({ kind: "step", text: "The machine passes for a Windows laptop" });
    out.push({ kind: "step", text: c.eco === "npm" ? "Its install scripts run, then the package is loaded" : "pip runs its setup, then Python loads it" });
    for (const f of c.facts) out.push({ kind: "fact", text: say(f), fact: f });
    return out;
  }

  // One honeycomb in `figure`: .comb (drawing), .log (lines), .verdict
  function create(figure) {
    const parts = build(figure.querySelector(".comb"));
    const log = figure.querySelector(".log");
    const verdict = figure.querySelector(".verdict");
    let token = { stop: false, timers: [] };

    function reset() {
      figure.dataset.v = "run";
      Object.values(parts.cells).forEach((g) => g.classList.remove("hit"));
      parts.threads.querySelectorAll(".thread").forEach((l) => l.classList.remove("on"));
      parts.core.classList.remove("hit");
      parts.tag.classList.remove("on");
      log.replaceChildren();
      verdict.textContent = "";
    }
    function apply(s) {
      const li = document.createElement("li");
      li.className = s.kind;
      li.textContent = s.text;
      log.append(li);
      if (!s.fact) return;
      const bait = baitOf(s.fact), host = hostOf(s.fact);
      parts.core.classList.add("hit");
      if (bait) {
        parts.cells[bait].classList.add("hit");
        parts.threads.querySelector(`[data-for="${bait}"]`).classList.add("on");
      }
      if (host) {
        parts.hostText.textContent = host.length > 18 ? host.slice(0, 17) + "…" : host;
        parts.exit.classList.add("on");
        parts.tag.classList.add("on");
      }
    }
    function end(c) {
      figure.dataset.v = c.verdict === "CAUGHT" ? "caught" : c.verdict === "NOTHING SEEN" ? "nothing" : "not";
      verdict.textContent = { CAUGHT: "Caught", "NOTHING SEEN": "Nothing seen", "NOT TESTED": "Not tested" }[c.verdict];
      if (c.note) {
        const li = document.createElement("li");
        li.className = "note";
        li.textContent = c.note;
        log.append(li);
      }
    }
    function show(c) { stop(); reset(); steps(c).forEach(apply); end(c); }

    async function play(c, { pace = 900, onStep } = {}) {
      stop();
      token = { stop: false, timers: [] };
      const mine = token;
      reset();
      if (reduced()) { steps(c).forEach(apply); end(c); return; }
      const list = steps(c);
      try {
        for (let i = 0; i < list.length; i++) {
          apply(list[i]);
          if (onStep) onStep(i, list.length);
          await wait(i === 0 ? pace * 1.3 : pace, mine);
        }
        end(c);
      } catch { /* stopped */ }
    }
    function stop() { token.stop = true; token.timers.forEach(clearTimeout); }
    return { play, show, stop, steps };
  }

  window.HC_COMB = { create, say };
})();
