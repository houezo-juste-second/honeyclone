// Loaded before any code of the project, in the "Windows" and "Mac" passes:
// every question a script can ask about the system answers Windows or macOS,
// so a virus that keeps its attack for those systems shows it here.
// The answer comes from a file the machine wrote at start (/run/id/os).
"use strict";
let want = "";
try { want = require("fs").readFileSync("/run/id/os", "utf8").trim(); } catch (e) {}
if (want === "win32" || want === "darwin") {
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
}
