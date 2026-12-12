"use strict";
const $ = (id) => document.getElementById(id);
chrome.runtime.sendMessage({ kind: "settings" }, (a) => {
  const s = a && a.ok ? a.r : {};
  $("circles").value = (s.circles || []).join("\n"); $("rpc").value = s.rpc || ""; $("alerts").value = s.alerts || ""; $("app").value = s.app || "";
});
$("save").onclick = () => {
  const circles = $("circles").value.split(/\s+/).filter((c) => /^g1[a-z0-9]{38}:[a-z0-9-]{3,32}$/.test(c));
  chrome.storage.sync.set({ circles, rpc: $("rpc").value.trim(), alerts: $("alerts").value.trim(), app: $("app").value.trim() }, () => { $("said").textContent = "Saved."; });
};
