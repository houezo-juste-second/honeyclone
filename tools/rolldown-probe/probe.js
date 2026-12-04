const fs = require('fs');
const dir = 'node_modules/@rolldown/binding-linux-x64-gnu';
console.log('files', fs.readdirSync(dir));
try { require('@rolldown/binding-linux-x64-gnu'); console.log('LOADED OK'); } catch (e) { console.log('LOAD FAIL', e.message.slice(0, 600)); }
console.log('report glibc', process.report && process.report.getReport().header.glibcVersionRuntime);
