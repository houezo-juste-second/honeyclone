"use strict";
const $ = (id) => document.getElementById(id);
chrome.runtime.sendMessage({ kind: "settings" }, (a) => {
  const s = a && a.ok ? a.r : {};
  $("circles").value = (s.circles || []).join("\n"); $("rpc").value = s.rpc || ""; $("alerts").value = s.alerts || ""; $("app").value = s.app || "";
});
$("save").onclick = () => {
  const circles = $("circles").value.toLowerCase().split(/\s+/).filter((c) => /^0x[0-9a-f]{40}:[a-z0-9-]{3,32}$/.test(c));
  chrome.storage.sync.set({ circles, rpc: $("rpc").value.trim(), alerts: $("alerts").value.trim(), app: $("app").value.trim() }, () => { $("said").textContent = "Saved."; });
};
