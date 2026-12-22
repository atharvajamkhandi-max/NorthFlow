export function rsi(values: number[], n: number) {
  let u = 0,
    d = 0;
  return values.map((v, i) => {
    if (!i) return NaN;
    const diff = v - values[i - 1],
      k = i <= n ? 1 / i : 1 / n;
    u += (Math.max(diff, 0) - u) * k;
    d += (Math.max(-diff, 0) - d) * k;
    return i < n ? NaN : u + d === 0 ? 50 : (100 * u) / (u + d);
  });
}
export type Bar = [string, number, number, number, number, number];
export function aggregate(rows: Bar[], tf: string) {
  if (tf === "Daily") return rows;
  const groups = new Map<string, Bar>();
  for (const row of rows) {
    const t = new Date(row[0]);
    t.setUTCDate(t.getUTCDate() - ((t.getUTCDay() + 6) % 7));
    const k =
      tf === "Monthly" ? row[0].slice(0, 7) : t.toISOString().slice(0, 10);
    const b = groups.get(k);
    groups.set(
      k,
      b
        ? [
            row[0],
            b[1],
            Math.max(b[2], row[2]),
            Math.min(b[3], row[3]),
            row[4],
            b[5] + row[5],
          ]
        : row,
    );
  }
  return [...groups.values()];
}
