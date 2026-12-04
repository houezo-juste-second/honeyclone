// Loaded first in "skip" mode: long timers end at once and the date follows.
'use strict';
const T = globalThis.setTimeout, D = Date, now = D.now.bind(D);
let ahead = 0;
function skip(ms) { ms = +ms; if (!(ms > 2000)) return ms; ahead += ms; return 1; }
globalThis.setTimeout = Object.assign((f, ms, ...a) => T(f, skip(ms), ...a), T);
const I = globalThis.setInterval;
globalThis.setInterval = (f, ms, ...a) => I(f, +ms > 2000 ? (ahead += +ms, 500) : ms, ...a);
globalThis.Date = class Date extends D { constructor(...a) { a.length ? super(...a) : super(now() + ahead); } static now() { return now() + ahead; } };
const p = require('timers/promises'), S = p.setTimeout;
p.setTimeout = (ms, ...a) => S(skip(ms), ...a);
require('module').syncBuiltinESMExports();
