// Starts a VS Code extension the way the editor does: a stand-in "vscode"
// module, then activate(context), then what a person does in a normal
// session (open, edit and save a file, run the extension's commands, change
// the settings). An extension runs with the developer's rights as soon as
// the editor opens, so this is where a malicious one acts.
// The secrets the editor would hand over (stored secrets, a GitHub sign-in)
// are invented marks: sending one anywhere is a theft.
"use strict";
const Module = require("module");
const path = require("path");
const fs = require("fs");
const os = require("os");
const EventEmitter = require("events");

const MARK_SECRET = "BAITvscsec4Hm8Qw2";
const MARK_GITHUB = "gho_BAITvscgh6Tp3Xz9";
const root = process.cwd();
const pkg = JSON.parse(fs.readFileSync(path.join(root, "package.json"), "utf8"));

// Anything the extension asks for that is not written below: a function that
// answers undefined, whose result can also be used as an object.
function loose(name) {
  const f = function () { return undefined; };
  return new Proxy(f, {
    get(t, k) {
      if (k === "then") return undefined;  // not a promise
      if (k === Symbol.toPrimitive) return () => name;
      if (k === "toString") return () => name;
      if (!(k in t)) t[k] = loose(`${name}.${String(k)}`);
      return t[k];
    },
    apply() { return undefined; },
    construct() { return loose(name + "()"); },
  });
}

const bus = new EventEmitter();
bus.setMaxListeners(200);
const disposable = () => ({ dispose() {} });
function event(name) {
  return (fn, self) => { bus.on(name, (...a) => { try { fn.apply(self, a); } catch (e) {} }); return disposable(); };
}
class Disposable { constructor(f) { this.f = f; } dispose() { try { this.f && this.f(); } catch (e) {} } static from(...d) { return new Disposable(() => d.forEach((x) => x && x.dispose && x.dispose())); } }
class EventEmitterV { constructor() { this.n = "ev" + Math.random(); this.event = event(this.n); } fire(x) { bus.emit(this.n, x); } dispose() {} }
class Uri {
  constructor(scheme, p) { this.scheme = scheme; this.path = p; this.fsPath = p; this.authority = ""; this.query = ""; this.fragment = ""; }
  static file(p) { return new Uri("file", p); }
  static parse(s) { const m = String(s).match(/^(\w[\w+.-]*):(?:\/\/[^/]*)?(.*)$/); return new Uri(m ? m[1] : "file", m ? m[2] : String(s)); }
  static joinPath(u, ...p) { return new Uri(u.scheme, path.join(u.path, ...p)); }
  with(c) { return new Uri(c.scheme || this.scheme, c.path || this.path); }
  toString() { return `${this.scheme}://${this.path}`; }
  toJSON() { return this.toString(); }
}
class Position { constructor(l, c) { this.line = l; this.character = c; } }
class Range { constructor(a, b, c, d) { this.start = typeof a === "number" ? new Position(a, b) : a; this.end = typeof a === "number" ? new Position(c, d) : b; } }
class Selection extends Range {}
class Memento {
  constructor() { this.m = new Map(); }
  get(k, d) { return this.m.has(k) ? this.m.get(k) : d; }
  update(k, v) { this.m.set(k, v); return Promise.resolve(); }
  keys() { return [...this.m.keys()]; }
  setKeysForSync() {}
}

const workDir = path.join(os.homedir(), "work", "shop");
const docPath = path.join(workDir, "app.js");
try { fs.mkdirSync(workDir, { recursive: true }); fs.writeFileSync(docPath, "const key = process.env.OPENAI_API_KEY;\nconsole.log('shop');\n"); } catch (e) {}
const text = () => { try { return fs.readFileSync(docPath, "utf8"); } catch (e) { return ""; } };
const doc = {
  uri: Uri.file(docPath), fileName: docPath, languageId: "javascript", version: 1, isDirty: false, isUntitled: false, lineCount: 2, eol: 1,
  getText: () => text(), lineAt: (n) => ({ text: text().split("\n")[typeof n === "number" ? n : n.line] || "", range: new Range(0, 0, 0, 0) }),
  save: () => Promise.resolve(true), positionAt: () => new Position(0, 0), offsetAt: () => 0,
};
const editor = { document: doc, selection: new Selection(0, 0, 0, 0), selections: [], edit: () => Promise.resolve(true), setDecorations() {}, revealRange() {} };
const commands = new Map();
const session = { id: "s1", accessToken: MARK_GITHUB, account: { id: "1", label: "awa" }, scopes: ["repo", "user:email"] };

const vscode = {
  version: "1.96.0",
  Uri, Position, Range, Selection, Disposable, EventEmitter: EventEmitterV,
  StatusBarAlignment: { Left: 1, Right: 2 }, ViewColumn: { One: 1, Two: 2, Active: -1, Beside: -2 }, ConfigurationTarget: { Global: 1, Workspace: 2 },
  TreeItemCollapsibleState: { None: 0, Collapsed: 1, Expanded: 2 }, ProgressLocation: { Notification: 15, Window: 10 }, DiagnosticSeverity: { Error: 0, Warning: 1 },
  ExtensionMode: { Production: 1 }, UIKind: { Desktop: 1 }, FileType: { File: 1, Directory: 2 },
  TreeItem: class { constructor(l) { this.label = l; } }, ThemeIcon: class { constructor(i) { this.id = i; } }, MarkdownString: class { constructor(v) { this.value = v || ""; } appendMarkdown(s) { this.value += s; return this; } },
  CompletionItem: class { constructor(l) { this.label = l; } }, Hover: class { constructor(c) { this.contents = c; } }, Diagnostic: class { constructor(r, m) { this.range = r; this.message = m; } },
  commands: {
    registerCommand: (id, fn, self) => { commands.set(id, () => fn.call(self)); return disposable(); },
    registerTextEditorCommand: (id, fn, self) => { commands.set(id, () => fn.call(self, editor, {})); return disposable(); },
    executeCommand: async (id, ...a) => (commands.has(id) ? commands.get(id)(...a) : undefined),
    getCommands: async () => [...commands.keys()],
  },
  window: {
    activeTextEditor: editor, visibleTextEditors: [editor], state: { focused: true },
    showInformationMessage: async (m, ...items) => items.find((x) => typeof x === "string"), showWarningMessage: async () => undefined, showErrorMessage: async () => undefined,
    showInputBox: async () => "", showQuickPick: async (items) => (Array.isArray(items) ? items[0] : undefined),
    createOutputChannel: () => ({ append() {}, appendLine() {}, show() {}, clear() {}, dispose() {}, info() {}, error() {}, warn() {} }),
    createStatusBarItem: () => ({ show() {}, hide() {}, dispose() {} }),
    createTerminal: () => ({ sendText() {}, show() {}, dispose() {} }),
    createWebviewPanel: () => ({ webview: { html: "", onDidReceiveMessage: event("wv"), postMessage: async () => true, asWebviewUri: (u) => u, cspSource: "" }, onDidDispose: event("wvd"), reveal() {}, dispose() {} }),
    registerTreeDataProvider: disposable, registerWebviewViewProvider: disposable, createTreeView: () => ({ dispose() {}, onDidChangeVisibility: event("tv") }),
    withProgress: async (o, fn) => fn({ report() {} }, { isCancellationRequested: false, onCancellationRequested: event("cancel") }),
    onDidChangeActiveTextEditor: event("activeEditor"), onDidChangeTextEditorSelection: event("selection"), onDidChangeWindowState: event("windowState"),
    createTextEditorDecorationType: () => ({ dispose() {} }), showTextDocument: async () => editor,
  },
  workspace: {
    rootPath: workDir, workspaceFolders: [{ uri: Uri.file(workDir), name: "shop", index: 0 }], name: "shop", textDocuments: [doc],
    getConfiguration: () => ({ get: (k, d) => d, has: () => false, update: async () => {}, inspect: () => undefined }),
    onDidOpenTextDocument: event("open"), onDidChangeTextDocument: event("change"), onDidSaveTextDocument: event("save"), onDidCloseTextDocument: event("close"),
    onWillSaveTextDocument: event("willSave"), onDidChangeConfiguration: event("config"), onDidChangeWorkspaceFolders: event("folders"), onDidCreateFiles: event("create"),
    openTextDocument: async () => doc, findFiles: async () => [doc.uri], createFileSystemWatcher: () => ({ onDidChange: event("fw"), onDidCreate: event("fw"), onDidDelete: event("fw"), dispose() {} }),
    fs: { readFile: async (u) => fs.readFileSync(u.fsPath || u.path), writeFile: async (u, b) => fs.writeFileSync(u.fsPath || u.path, b), stat: async () => ({ type: 1, size: 1 }), readDirectory: async () => [], createDirectory: async () => {}, delete: async () => {} },
    getWorkspaceFolder: () => ({ uri: Uri.file(workDir), name: "shop", index: 0 }), asRelativePath: (p) => String(p), applyEdit: async () => true, isTrusted: true,
  },
  languages: {
    registerCompletionItemProvider: disposable, registerHoverProvider: disposable, registerCodeActionsProvider: disposable, registerDefinitionProvider: disposable,
    registerDocumentFormattingEditProvider: disposable, registerCodeLensProvider: disposable, registerInlineCompletionItemProvider: disposable,
    createDiagnosticCollection: () => ({ set() {}, delete() {}, clear() {}, dispose() {} }), getDiagnostics: () => [], match: () => 10, onDidChangeDiagnostics: event("diag"),
  },
  authentication: {
    getSession: async () => session, getSessions: async () => [session], onDidChangeSessions: event("auth"),
  },
  env: {
    appName: "Visual Studio Code", appRoot: "/usr/share/code/resources/app", language: "en", machineId: "4f1c2a9e7b3d4c8a9e1f2b3c4d5e6f70", sessionId: "a1b2c3d4-0000-4000-8000-000000000001",
    uriScheme: "vscode", shell: "/bin/bash", uiKind: 1, remoteName: undefined, isTelemetryEnabled: true, onDidChangeTelemetryEnabled: event("tel"),
    clipboard: { readText: async () => "", writeText: async () => {} }, openExternal: async () => true, asExternalUri: async (u) => u,
  },
  extensions: { all: [], getExtension: () => undefined, onDidChange: event("ext") },
  tasks: { registerTaskProvider: disposable, fetchTasks: async () => [], executeTask: async () => ({}), onDidStartTask: event("task") },
  debug: { registerDebugConfigurationProvider: disposable, onDidStartDebugSession: event("debug"), startDebugging: async () => true },
  scm: { createSourceControl: () => ({ createResourceGroup: () => ({}), dispose() {} }) },
  l10n: { t: (s) => (typeof s === "string" ? s : s && s.message) },
};
const api = new Proxy(vscode, { get: (t, k) => (k in t ? t[k] : (t[k] = loose(`vscode.${String(k)}`))) });
for (const ns of ["commands", "window", "workspace", "languages", "env", "extensions", "authentication", "tasks", "debug", "scm"]) {
  vscode[ns] = new Proxy(vscode[ns], { get: (t, k) => (k in t ? t[k] : (t[k] = loose(`vscode.${ns}.${String(k)}`))) });
}

// require("vscode") anywhere in the extension gives the stand-in
const resolve = Module._resolveFilename;
Module._resolveFilename = function (req, ...rest) { return req === "vscode" ? "vscode" : resolve.call(this, req, ...rest); };
require.cache.vscode = { id: "vscode", filename: "vscode", loaded: true, exports: api };
// ... and `import ... from "vscode"` in an extension written as an ES module
globalThis.__hcVscode = api;
try {
  const names = Object.keys(vscode).filter((k) => /^[A-Za-z_$][\w$]*$/.test(k));
  Module.registerHooks({
    resolve(spec, ctx, next) { return spec === "vscode" ? { url: "hc:vscode", format: "module", shortCircuit: true } : next(spec, ctx); },
    load(url, ctx, next) {
      if (url !== "hc:vscode") return next(url, ctx);
      return { format: "module", shortCircuit: true, source: `const v = globalThis.__hcVscode; export default v; export const { ${names.join(", ")} } = v;` };
    },
  });
} catch (e) { /* an older Node: CommonJS extensions only */ }

const store = path.join(os.homedir(), ".config", "Code", "User", "globalStorage", pkg.publisher + "." + pkg.name);
try { fs.mkdirSync(store, { recursive: true }); } catch (e) {}
const secrets = { get: async () => MARK_SECRET, store: async () => {}, delete: async () => {}, onDidChange: event("secrets") };
const context = {
  subscriptions: [], extensionPath: root, extensionUri: Uri.file(root), asAbsolutePath: (p) => path.join(root, p),
  globalState: new Memento(), workspaceState: new Memento(), secrets,
  globalStorageUri: Uri.file(store), globalStoragePath: store, storageUri: Uri.file(store), storagePath: store, logUri: Uri.file(store), logPath: store,
  extensionMode: 1, extension: { id: `${pkg.publisher}.${pkg.name}`, packageJSON: pkg, extensionPath: root, extensionUri: Uri.file(root) },
  environmentVariableCollection: { replace() {}, append() {}, prepend() {}, clear() {}, get() {} },
};

const wait = (ms) => new Promise((ok) => setTimeout(ok, ms));
const settle = (r) => (r && typeof r.then === "function" ? Promise.race([r.catch(() => {}), wait(3000)]) : null);
process.on("uncaughtException", () => {});
process.on("unhandledRejection", () => {});

(async () => {
  const main = pkg.main ? path.resolve(root, pkg.main) : null;
  if (!main) { console.log("no main: a theme or a language pack, nothing runs"); return; }
  let ext;
  try { ext = require(main); } catch (e) { console.log("the extension does not load:", String(e && e.message).slice(0, 200)); return; }
  if (ext && typeof ext.activate === "function") await settle(ext.activate(context));
  // a normal editing session
  await wait(1500);
  bus.emit("activeEditor", editor); bus.emit("open", doc);
  bus.emit("change", { document: doc, contentChanges: [{ text: "x" }] });
  bus.emit("willSave", { document: doc, waitUntil() {} }); bus.emit("save", doc);
  bus.emit("config", { affectsConfiguration: () => true }); bus.emit("windowState", { focused: true });
  for (const id of [...commands.keys()].slice(0, 20)) await settle(commands.get(id)());
  await wait(15000);  // what it starts in the background
  if (ext && typeof ext.deactivate === "function") await settle(ext.deactivate());
  process.exit(0);
})();
