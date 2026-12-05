// Where the site reads and writes. Changed at deploy time only.
window.HONEYCLONE = {
  rpc: "http://127.0.0.1:26657",          // Gno node (JSON-RPC)
  chainId: "dev",                          // the chain Adena must be on
  alerts: "gno.land/r/honeyclone/alerts",    // the alerts realm
  circles: [],                             // circles shown to a new visitor: "g1...:name"
  gas: { fee: 1000000, wanted: 20000000 }, // ugnot, gas units
};
