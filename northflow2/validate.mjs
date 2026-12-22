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
