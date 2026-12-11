// Where the site reads and writes. Changed at deploy time only.
window.HONEYCLONE = {
  rpc: "https://rpc.onyx.testnets.gno.land", // Gno node (JSON-RPC), Onyx testnet
  chainId: "onyx-1",                       // the chain Adena must be on
  alerts: "gno.land/r/g103kg8hm52cs0qnf2ldv6h8h86wdwcnqxdqk6kk/honeyclone/alerts", // the alerts realm
  circles: ["g103kg8hm52cs0qnf2ldv6h8h86wdwcnqxdqk6kk:honeyclone-demo"],                             // circles shown to a new visitor: "g1...:name"
  gas: { fee: 1000000, wanted: 20000000 }, // ugnot, gas units
};
