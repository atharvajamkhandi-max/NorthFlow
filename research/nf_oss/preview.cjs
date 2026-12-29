// Local read-only snapshot check. Bundle opportunity.ts with the app's esbuild first.
const fs = require('node:fs'), path = require('node:path'), assert = require('node:assert/strict');
const root = process.env.NORTHFLOW_REPLAY_DIR;
const { explain } = require(path.resolve(root,'nf_oss','explain.cjs'));
const input = 'northflow2/public/data';
const m = JSON.parse(fs.readFileSync(path.join(input,'market.json')));
const sectors = new Map();
for (const row of m.rows) {
  if (row.change == null) continue;
  const s = sectors.get(row.macro_sector) || {name:row.macro_sector, priced:0, up:0};
  s.priced++;
  if (row.change > 0) s.up++;
  sectors.set(s.name,s);
}
const results = [];
for (const row of m.rows) {
  if (!row.file) continue;
  const prices = JSON.parse(fs.readFileSync(path.join(input,row.file+'.json')));
  const view = explain(prices,m.day,sectors.get(row.macro_sector));
  if (!view.group) continue;
  assert.ok(view.group.n > 0 && m.day > view.cutoff);
  assert.deepEqual(view,explain([...prices,['2099-01-01',1,2,1,2,5]],m.day,sectors.get(row.macro_sector)));
  results.push({symbol:row.symbol,reference:prices.at(-1)[4],...view});
}
const bars = Array.from({length:24},(_,i)=>['2026-10-'+String(i+1).padStart(2,'0'),100+i,101+i,99+i,100+i,500]);
assert.equal(explain(bars,'2026-10-24').group,null);
assert.equal(explain(bars,'2026-10-23').group,undefined);
const dir = path.resolve(root,'nf_oss','snapshots');
fs.mkdirSync(dir,{recursive:true});
const file = path.join(dir,m.day+'.json');
const serialized = JSON.stringify({day:m.day,universe:m.rows.length,results});
if(fs.existsSync(file)) assert.equal(fs.readFileSync(file,'utf8'),serialized,'Changed inputs require a new snapshot path');
else fs.writeFileSync(file,serialized,{flag:'wx'});
console.log(m.day,m.rows.length,results.length);
