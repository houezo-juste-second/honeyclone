// Honeyclone for VS Code: when a folder is not trusted yet, test it in the
// sealed machine before you trust it. Nothing of the folder runs here: the
// extension only starts `honeyclone.py check <folder>` (in WSL on Windows) and
// shows the answer. Restricted Mode keeps tasks, debugging and other
// extensions off until you trust the folder; Honeyclone tells you whether to.
"use strict";
const vscode = require("vscode");
const cp = require("child_process");
const path = require("path");
const fs = require("fs");

let out, bar, last = null, running = null;
const SAY = {
  CAUGHT: "this code did what code you install must never do: it reached for a fake secret, sent data out, stayed on the computer or spread. Do not trust this folder.",
  SUSPECT: "no theft was seen, but the code does things code you install has no reason to do. Read the signs before you trust it.",
  "NOTHING SEEN": "nothing bad was seen in the sealed machine. This is not a promise that the code is safe.",
  "NOT TESTED": "the project, or the part that matters, could not run in the sealed machine, so Honeyclone says nothing about it.",
  "NOTHING FOUND": "light mode found no known malware, no Gno alert and no sign when reading. The code was NOT run: this is no test of what it does.",
};
const ICON = { CAUGHT: "$(error)", SUSPECT: "$(warning)", "NOTHING SEEN": "$(pass)", "NOT TESTED": "$(question)", "NOTHING FOUND": "$(eye)" };

// On Windows, light mode runs with Python for Windows, which is "python" there
const winPython = (p) => (process.platform === "win32" && p === "python3" ? "python" : p);

function settings() {
  // Only the user's own values: a folder's .vscode/settings.json is never read here
  const c = vscode.workspace.getConfiguration("honeyclone");
  const own = (k, d) => { const i = c.inspect(k); return (i && (i.globalValue ?? i.defaultValue)) ?? d; };
  return { home: own("path", ""), distro: own("wslDistro", "Ubuntu"), python: winPython(own("python", "python3")),
           light: own("lightMode", false), onOpen: c.get("testOnOpen", "ask") };
}

function run(file, args) {
  return new Promise((ok, fail) => {
    const p = cp.spawn(file, args, { windowsHide: true });
    let stdout = "";
    p.stdout.on("data", (d) => { stdout += d; });
    p.stderr.on("data", (d) => out.append(d.toString()));
    p.on("error", fail);
    p.on("close", (code) => ok({ code, stdout }));
    running = p;
  });
}

// The command that tests a folder: in WSL on Windows, directly on Linux
async function command(folder) {
  const s = settings();
  if (!s.home) throw new Error("Set honeyclone.path in your user settings to the Honeyclone folder (the one with honeyclone.py).");
  // No sealed machine here (a Mac, Windows without WSL, or lightMode on): light mode, nothing of the code runs
  const light = () => [s.python, [path.join(s.home, "honeyclone.py"), "light-check", folder]];
  if (s.light || process.platform === "darwin") return light();
  if (process.platform === "win32") {
    let py = "", dir = "";
    try {
      const conv = async (p) => (await run("wsl.exe", ["-d", s.distro, "--exec", "wslpath", "-a", p])).stdout.trim();
      py = await conv(path.join(s.home, "honeyclone.py"));
      dir = await conv(folder);
    } catch { /* no wsl.exe */ }
    if (!py || !dir) { out.appendLine(`WSL (${s.distro}) did not answer: light mode (known malware, Gno alerts, the code read; nothing runs).`); return light(); }
    return ["wsl.exe", ["-d", s.distro, "--exec", "python3", py, "check", dir]];
  }
  return [s.python, [path.join(s.home, "honeyclone.py"), "check", folder]];
}

function showBar(v) {
  bar.text = v ? `${ICON[v] || "$(shield)"} Honeyclone: ${v.toLowerCase()}` : "$(shield) Honeyclone";
  bar.backgroundColor = v === "CAUGHT" ? new vscode.ThemeColor("statusBarItem.errorBackground")
    : v === "SUSPECT" || v === "NOT TESTED" ? new vscode.ThemeColor("statusBarItem.warningBackground") : undefined;
  bar.tooltip = v ? `${v}: ${SAY[v] || ""}` : "Test this folder in Honeyclone's sealed machine";
  bar.show();
}

function report(folder, r) {
  out.appendLine("");
  out.appendLine(`${r.verdict}${r.cached ? " (tested before)" : ` (${r.seconds} s)`}: ${SAY[r.verdict] || ""}`);
  for (const f of r.facts || []) out.appendLine("  - " + f);
  if ((r.signs || []).length) { out.appendLine("Signs (not proof):"); for (const s of r.signs) out.appendLine("  - " + s); }
  if (r.why) out.appendLine("Notes: " + r.why);
}

async function answer(r) {
  const name = vscode.workspace.name || "This folder";
  const first = (r.facts || [])[0] || (r.signs || [])[0] || r.why || "";
  if (r.verdict === "CAUGHT") {
    const pick = await vscode.window.showErrorMessage(`Honeyclone: ${name} was CAUGHT. ${first ? first + ". " : ""}Do not trust it, do not run its tasks or install its packages.`,
      { modal: true }, "Close the folder", "Show what it did");
    if (pick === "Close the folder") vscode.commands.executeCommand("workbench.action.closeFolder");
    if (pick === "Show what it did") out.show(true);
  } else if (r.verdict === "NOTHING SEEN" || r.verdict === "NOTHING FOUND") {
    const pick = await vscode.window.showInformationMessage(`Honeyclone: ${r.verdict.toLowerCase()} in ${name}. ${SAY[r.verdict]}`, "Trust this folder", "Show details");
    if (pick === "Trust this folder") vscode.commands.executeCommand("workbench.trust.manage");
    if (pick === "Show details") out.show(true);
  } else {
    const pick = await vscode.window.showWarningMessage(`Honeyclone: ${r.verdict} for ${name}. ${first || SAY[r.verdict] || ""}`, "Show details", "Trust anyway");
    if (pick === "Show details") out.show(true);
    if (pick === "Trust anyway") vscode.commands.executeCommand("workbench.trust.manage");
  }
}

async function test() {
  const folder = vscode.workspace.workspaceFolders && vscode.workspace.workspaceFolders[0];
  if (!folder || folder.uri.scheme !== "file") { vscode.window.showInformationMessage("Honeyclone: open a folder first."); return; }
  if (running) { out.show(true); return; }
  out.appendLine(`\nHoneyclone tests ${folder.uri.fsPath}. Nothing of it runs on this computer.`);
  bar.text = "$(sync~spin) Honeyclone: testing";
  bar.show();
  try {
    const [file, args] = await command(folder.uri.fsPath);
    const r = await vscode.window.withProgress(
      { location: vscode.ProgressLocation.Notification, title: "Honeyclone: testing this folder in the sealed machine", cancellable: true },
      async (_p, token) => {
        token.onCancellationRequested(() => running && running.kill());
        const done = await run(file, args);
        const line = done.stdout.trim().split("\n").pop() || "";
        try { return JSON.parse(line); } catch { throw new Error(`Honeyclone gave no answer (exit ${done.code}). See the Honeyclone output.`); }
      });
    last = r;
    report(folder.uri.fsPath, r);
    showBar(r.verdict);
    answer(r);
  } catch (e) {
    showBar(null);
    out.appendLine("Not tested: " + e.message);
    const pick = await vscode.window.showWarningMessage("Honeyclone: " + e.message, "Open settings");
    if (pick === "Open settings") vscode.commands.executeCommand("workbench.action.openSettings", "honeyclone");
  } finally {
    running = null;
  }
}

async function activate(context) {
  out = vscode.window.createOutputChannel("Honeyclone");
  if (process.env.HONEYCLONE_LOG) {  // tests: the same lines in a file
    const log = process.env.HONEYCLONE_LOG, real = out;
    out = { append: (t) => { real.append(t); fs.appendFileSync(log, t); }, appendLine: (t) => { real.appendLine(t); fs.appendFileSync(log, t + "\n"); },
            show: (...a) => real.show(...a), dispose: () => real.dispose() };
  }
  bar = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Left, 100);
  bar.command = "honeyclone.test";
  showBar(null);
  context.subscriptions.push(out, bar,
    vscode.commands.registerCommand("honeyclone.test", test),
    vscode.commands.registerCommand("honeyclone.show", () => { out.show(true); if (last) answer(last); }));
  if (vscode.workspace.isTrusted || !vscode.workspace.workspaceFolders) return;
  const { onOpen } = settings();
  if (onOpen === "always") return test();
  if (onOpen === "ask") {
    const pick = await vscode.window.showInformationMessage(
      "Honeyclone: this folder is not trusted yet. Test it in the sealed machine before you trust it?", "Test it", "Not now");
    if (pick === "Test it") test();
  }
}

function deactivate() { if (running) running.kill(); }

module.exports = { activate, deactivate };
