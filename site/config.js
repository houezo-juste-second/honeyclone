// Where the site reads and writes. Changed at deploy time only.
window.HONEYCLONE = {
  rpc: "https://sepolia.base.org", // a public Base node (JSON-RPC)
  chainId: 84532,                  // Base Sepolia; Base itself is 8453
  network: "Base Sepolia",
  alerts: "",                      // the HoneycloneAlerts contract, once deployed
  circles: [],                     // circles shown to a new visitor: "0x<owner>:<name>"
};
