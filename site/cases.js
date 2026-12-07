// Real recordings from the sealed machine (Datadog's public malware dataset,
// December 2026 run). Only what the machine recorded is here: the package
// name, the verdict, the facts and the time. No malware code.
window.HC_CASES = [
  {
    id: "edgeone", name: "edgeone", version: "1.6.41", eco: "npm", verdict: "CAUGHT", seconds: 190,
    facts: ["sent-data-to:tencentcs.com"],
  },
  {
    id: "abi-tools", name: "@stellarshift/abi-tools", version: "1.0.1", eco: "npm", verdict: "CAUGHT", seconds: 29, pass: "win",
    facts: ["ran:powershell", "ran-download:myqcloud.com"],
  },
  {
    id: "git-config-sync", name: "git-config-sync", version: "0.1.0", eco: "pypi", verdict: "CAUGHT", seconds: 19,
    facts: ["read:.aws/credentials", "read:.config/BraveSoftware/Brave-Browser/Default/Login Data", "read:.config/Exodus/exodus.wallet/seed.seco", "read:.config/gh/hosts.yml"],
  },
  {
    id: "python-ledgercommon", name: "python-ledgercommon", version: "1.56.10", eco: "pypi", verdict: "CAUGHT", seconds: 14,
    facts: ["leaked:machine-name:webhook.site", "sent-to:webhook.site"],
  },
  {
    id: "crc32fast", name: "crc32fast", version: "1.0.99", eco: "pypi", verdict: "CAUGHT", seconds: 35,
    facts: ["leaked:machine-name:oastify.com", "sent-to:oastify.com", "sent-data-to:oastify.com"],
  },
  {
    id: "marshmellows", name: "marshmellows", version: "1.0.0", eco: "pypi", verdict: "NOTHING SEEN", seconds: 17,
    facts: [], note: "Read afterwards: it only writes a flag file on a Windows drive. Nothing stolen, nothing sent.",
  },
  {
    id: "web-page", name: "@zaka13/thing", version: "1.0.0", eco: "npm", verdict: "NOT TESTED", seconds: 33,
    facts: [], note: "Only a web page: nothing in it runs when a developer installs or loads it.",
  },
];
