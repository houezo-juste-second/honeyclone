// Uses an installed package the way a program would: loads it, then calls
// what it exports (functions, methods, classes) with ordinary arguments, and
// waits a little for what they start. Some malware only acts when one of its
// functions is called, not when it is installed or loaded.
// Uploads seen during this step are told, not judged (an SDK may call its
// own service); a fake secret that leaves is still a theft.
"use strict";
const path = require("path");
const seen = new Set();
const ARGS = [[], ["test"], [{}], ["0x0000000000000000000000000000000000000000", {}], [1, 2]];
const settle = (r) => (r && typeof r.then === "function" ? Promise.race([r.catch(() => {}), new Promise((ok) => setTimeout(ok, 1500))]) : null);

async function poke(v, depth, self) {
  if (depth > 3 || v == null || (typeof v !== "function" && typeof v !== "object") || seen.has(v) || seen.size > 300) return;
  seen.add(v);
  if (typeof v === "function") {
    for (const args of ARGS) {
      try { await settle(v.apply(self, args)); } catch (e) {}
      try {
        const made = new v(...args);  // a class: use the object it makes too
        await settle(made);
        await poke(made, depth + 1);
      } catch (e) {}
    }
  }
  let keys = [];
  try {
    keys = Object.keys(v);
    const proto = Object.getPrototypeOf(v);
    if (typeof v === "object" && proto && proto !== Object.prototype && proto !== Array.prototype) keys = keys.concat(Object.getOwnPropertyNames(proto));
    keys = keys.slice(0, 40);
  } catch (e) {}
  for (const k of keys) {
    if (k === "constructor") continue;
    let x;
    try { x = v[k]; } catch (e) { continue; }
    await poke(x, depth + 1, v);
  }
}

(async () => {
  const dir = process.cwd();
  let m;
  try { m = require(dir); } catch (e) {
    try {
      const main = require(path.join(dir, "package.json")).main || "index.js";
      m = await import(path.join(dir, main));
    } catch (e2) { return; }
  }
  await poke(m, 0);
  setTimeout(() => process.exit(0), 4000).unref();
})();
