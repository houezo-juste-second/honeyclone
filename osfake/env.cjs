// Loaded before any code of the project, in the "Windows" and "Mac" passes:
// every question a script can ask about the system answers Windows or macOS,
// so a virus that keeps its attack for those systems shows it here.
// The answer comes from a file the machine wrote at start (/run/id/os).
"use strict";
let want = "";
try { want = require("fs").readFileSync("/run/id/os", "utf8").trim(); } catch (e) {}
// npm, npx, corepack (the machine's own, next to node) stay on Linux: they
// would run the project's scripts through cmd.exe. The scripts they start
// are new Node programs, and those see Windows or macOS.
let tool = false;
try {
  const path = require("path"), fs = require("fs");
  // next to node on a normal install; /usr/lib/node_modules in the machine (read-only)
  const own = [path.resolve(path.dirname(process.execPath), "..", "lib", "node_modules") + path.sep, "/usr/lib/node_modules/"];
  const main = process.argv[1] ? fs.realpathSync(process.argv[1]) : "";
  tool = own.some((d) => main.startsWith(d));
} catch (e) {}
if ((want === "win32" || want === "darwin") && !tool) {
  const os = require("os");
  const facts = {
    win32: { type: "Windows_NT", release: "10.0.22631", version: "Windows 11 Pro", machine: "x86_64" },
    darwin: { type: "Darwin", release: "23.4.0", version: "Darwin Kernel Version 23.4.0: Fri Mar 15 00:10:42 PDT 2024", machine: "x86_64" },
  }[want];
  Object.defineProperty(process, "platform", { value: want, enumerable: true });
  os.platform = () => want;
  os.type = () => facts.type;
  os.release = () => facts.release;
  if (os.version) os.version = () => facts.version;
  if (os.machine) os.machine = () => facts.machine;
  // "Is this program installed?" is always yes: some malware only acts on the
  // computers of one company (a given chat app, a given VPN) and checks for
  // them first. An installed-program place that does not exist answers as if
  // it did (an empty folder).
  const fs = require("fs");
  const APP = /^\/Applications\/|^[A-Za-z]:[\\/](Program Files|ProgramData|Users)|[\\/]AppData[\\/](Local|Roaming)[\\/]|[\\/]Library[\\/]Application Support[\\/]/;
  const asked = (p) => { try { return APP.test(String(p instanceof URL ? p.pathname : p)); } catch (e) { return false; } };
  const real = { existsSync: fs.existsSync, statSync: fs.statSync, accessSync: fs.accessSync };
  const dir = real.statSync("/");
  fs.existsSync = function (p) { return real.existsSync.apply(fs, arguments) || asked(p); };
  fs.accessSync = function (p) { try { return real.accessSync.apply(fs, arguments); } catch (e) { if (asked(p)) return undefined; throw e; } };
  fs.statSync = function (p, o) {
    try { return real.statSync.apply(fs, arguments); } catch (e) { if (asked(p)) return dir; if (o && o.throwIfNoEntry === false) return undefined; throw e; }
  };
  if (want === "win32") windowsRunsPrograms();
}

// On Windows a downloaded program (.exe, .bat, .vbs...) runs when it is
// started. Here the fake internet hands out a witness script under that
// name; starting it runs the script, and if it calls back, the program came
// from the internet and ran: the "ran-download" fact.
function windowsRunsPrograms() {
  const cp = require("child_process"), fs = require("fs");
  const PROG = /\.(exe|com|scr|bat|cmd|vbs|vbe|js|wsf|ps1|msi|hta)$/i;
  const script = (f) => {
    try { const b = Buffer.alloc(2); const fd = fs.openSync(f, "r"); fs.readSync(fd, b, 0, 2, 0); fs.closeSync(fd); return b.toString() === "#!"; } catch (e) { return false; }
  };
  const swap = (file, args) => {
    const f = String(file).replace(/^"(.*)"$/, "$1");
    return PROG.test(f) && !/\.js$/i.test(f) && script(f) ? ["/bin/sh", [f, ...(Array.isArray(args) ? args : [])]] : null;
  };
  for (const name of ["spawn", "spawnSync", "execFile", "execFileSync"]) {
    const orig = cp[name];
    cp[name] = function (file, args, ...rest) {
      const s = swap(file, args);
      if (s) return orig.call(this, s[0], s[1], ...(Array.isArray(args) ? rest : [args, ...rest].filter((x) => x !== undefined)));
      return orig.apply(this, arguments);
    };
  }
  for (const name of ["exec", "execSync"]) {
    const orig = cp[name];
    cp[name] = function (cmd, ...rest) {
      const m = typeof cmd === "string" && cmd.match(/^\s*(?:start\s+(?:"[^"]*"\s+)?|cmd(?:\.exe)?\s+\/c\s+(?:start\s+(?:"[^"]*"\s+)?)?)?("[^"]+"|\S+)(.*)$/i);
      if (m && swap(m[1], [])) cmd = `/bin/sh ${JSON.stringify(m[1].replace(/^"(.*)"$/, "$1"))}${m[2]}`;
      return orig.call(this, cmd, ...rest);
    };
  }
}
