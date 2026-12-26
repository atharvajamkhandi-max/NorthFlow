import { readFileSync, readdirSync, statSync } from "node:fs";
import assert from "node:assert/strict";
const files = readdirSync("dist", { recursive: true }).filter((p) =>
  statSync("dist/" + p).isFile(),
);
assert(files.length < 20000);
for (const path of files)
  assert(statSync("dist/" + path).size < 25 * 1024 * 1024, path);
const read = (name) =>
  JSON.parse(readFileSync("dist/data/" + name + ".json", "utf8"));
const { stocks, day, rows, charts } = read("market");
assert.equal(rows.length, stocks);
const board = read("market").tomorrow;
if (board != null) {
  const allowed = new Set(rows.filter(s=>s.eligible && s.close>0).map(s=>s.symbol));
  assert.equal(new Set(board.map(s=>s.symbol)).size,board.length);
  for (const s of board) {
    assert(allowed.has(s.symbol));
    assert(!s.surge || (s.observations >= 12 && s.multiple >= 1.5 && s.qty > 0));
    assert(!s.lag || s.peers >= 3);
  }
}
assert.equal(read("status").day, day);
assert.equal(new Set(rows.map((r) => r.symbol)).size, stocks);
for (const row of rows) {
  if (row.file == null) {
    assert.equal(row.close, null);
    continue;
  }
  const bars = read(row.file);
  assert(bars.length);
  assert(
    bars.every(
      ([d, o, h, l, c], i) =>
        d <= day &&
        (!i || d > bars[i - 1][0]) &&
        l > 0 &&
        h >= Math.max(o, c) &&
        l <= Math.min(o, c),
    ),
    row.symbol,
  );
  if (row.close != null) {
    assert.equal(bars.at(-1)[0], day, row.symbol);
    assert(Math.abs(bars.at(-1)[4] - row.close) < 0.001, row.symbol);
  }
}
console.log({ day, stocks, charts, files: files.length });
assert.equal(read("research").day, day);

const mood = read("mood");
assert(mood.n > 0 && mood.lookup.length === mood.n && mood.tiles.length > 0);
assert(
  readFileSync("dist/data/market.pdf").subarray(0, 4).toString() === "%PDF",
);
for (const s of rows.filter((s) => s.reason === "Qualified")) {
  for (const key of ["Daily", "Weekly", "Monthly", "Long term"])
    assert(Number.isFinite(s[key]), s.symbol + " " + key);
}

for (const n of [1, 3, 5, 10, 20]) {
  const pool = read("matches" + n);
  assert(pool.columns[0] === "symbol" && pool.columns[1] === "date");
  assert(pool.data.every((row) => row[1] < day && Number.isFinite(row[4])));
}

const archive=read("archive")
assert.equal(archive.day,day)
assert(archive.last<=day && archive.forward<=day)
const {gunzipSync}=await import("node:zlib")
function unpack(name){
 const obj=JSON.parse(gunzipSync(readFileSync("dist/data/"+name+".bin")).toString())
 assert(obj.columns.length>0 && obj.data.every(r=>r.length===obj.columns.length))
 return obj.data.length
}
let count=0
for (const id of new Set(archive.entities.map(r=>Math.floor(r.entity_key/128))))count+=unpack("ledger-"+id)
assert.equal(count,archive.total)
for(const name of ["predictions","matured","signals"])assert(unpack(name)>0)
console.log("Archive records",count)
const lengths = new Map();
for (let i = 0; i < 4; i++) {
  const block = JSON.parse(gunzipSync(readFileSync("dist/data/candles-" + i + ".bin")));
  for (const [symbol, series] of Object.entries(block)) {
    assert(!lengths.has(symbol) && series.length > 0, symbol);
    assert(series.every(bar => bar.length === 6 && bar[0] <= day), symbol);
    lengths.set(symbol, series.length);
  }
}
assert.equal(lengths.size, charts);
for (const row of rows) {
  assert.equal(lengths.get(row.symbol) ?? 0, row.sessions, row.symbol);
  if (row.ipo === "Listing session") assert.equal(row.sessions, 1);
}
console.log("Verified scan histories", lengths.size);
