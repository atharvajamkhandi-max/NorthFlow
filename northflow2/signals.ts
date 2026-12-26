import { aggregate, rsi, type Bar } from "./studies";
export const periods = ["Daily", "Weekly", "Monthly"];
export const measures = [
  "Close",
  "Open",
  "High",
  "Low",
  "Volume",
  "EMA",
  "SMA",
  "RSI",
  "Volume SMA",
  "Relative volume",
  "MACD",
  "Signal",
  "Histogram",
  "Return %",
  "Highest high",
  "Lowest low",
  "Number",
];
export type Term = {
  field: string;
  tf: string;
  n: number;
  slow: number;
  signal: number;
  lag: number;
  value: number;
};
export const term = (
  field: string,
  n = 20,
  tf = "Daily",
  value = 50,
): Term => ({ field, n, tf, value, lag: 0, slow: 26, signal: 9 });
export const condition = () => ({
  a: term("Close"),
  op: ">",
  b: term("EMA", 21),
  factor: 1,
});
export type Rule = ReturnType<typeof condition>;
export type Plan = {
  name: string;
  join: string;
  groups: { mode: string; rules: Rule[] }[];
};
export const ops = [">", ">=", "<", "<=", "Crosses above", "Crosses below"];
export function valid(s: Plan) {
  return (
    typeof s.name === "string" &&
    s.name.length < 100 &&
    ["ALL", "ANY"].includes(s.join) &&
    s.groups.length > 0 &&
    s.groups.length <= 8 &&
    s.groups.every(
      (g) =>
        ["ALL", "ANY"].includes(g.mode) &&
        g.rules.length > 0 &&
        g.rules.length <= 12 &&
        g.rules.every(
          (r) =>
            ops.includes(r.op) &&
            Number.isFinite(r.factor) &&
            r.a.field !== "Number" &&
            (!r.op.startsWith("Cross") ||
              r.b.field === "Number" ||
              r.a.tf === r.b.tf) &&
            [r.a, r.b].every(
              (t) =>
                measures.includes(t.field) &&
                periods.includes(t.tf) &&
                Number.isFinite(t.value) &&
                Number.isInteger(t.lag) &&
                t.lag >= 0 &&
                t.lag <= 250 &&
                [t.n, t.slow, t.signal].every(
                  (n) => Number.isInteger(n) && n >= 1 && n <= 500,
                ) &&
                (!macd(t) || t.n < t.slow),
            ),
        ),
    )
  );
}
export const macd = (t: Term) =>
  ["MACD", "Signal", "Histogram"].includes(t.field);
export function ema(x: number[], n: number) {
  let v = NaN,
    count = 0;
  return x.map((y) => {
    if (!Number.isFinite(y)) return NaN;
    v = Number.isFinite(v) ? v + (2 * (y - v)) / (n + 1) : y;
    return ++count >= n ? v : NaN;
  });
}
function sma(x: number[], n: number) {
  let sum = 0;
  return x.map((v, i) => {
    sum += v - (i >= n ? x[i - n] : 0);
    return i + 1 < n ? NaN : sum / n;
  });
}
export function series(b: Bar[], t: Term) {
  const { field: f, n } = t;
  const k = ["", "Open", "High", "Low", "Close", "Volume"].indexOf(f);
  if (k > 0) return b.map((r) => Number(r[k]));
  const c = b.map((r) => r[4]);
  if (f === "EMA") return ema(c, n);
  if (f === "SMA") return sma(c, n);
  if (f === "RSI") return rsi(c, n);
  if (f === "Volume SMA" || f === "Relative volume") {
    const v = b.map((r) => r[5]),
      avg = sma(v, n);
    return f === "Volume SMA" ? avg : v.map((y, i) => y / avg[i - 1]);
  }
  if (f === "Return %") return c.map((v, i) => 100 * (v / c[i - n] - 1));
  if (f === "Highest high" || f === "Lowest low") {
    const high = f === "Highest high",
      v = b.map((a) => a[high ? 2 : 3]);
    return v.map((_, i) =>
      i + 1 < n
        ? NaN
        : (high ? Math.max : Math.min)(...v.slice(i + 1 - n, i + 1)),
    );
  }
  const slow = ema(c, t.slow),
    line = ema(c, n).map((v, i) => v - slow[i]),
    sig = ema(line, t.signal);
  return f === "MACD"
    ? line
    : f === "Signal"
      ? sig
      : line.map((v, i) => v - sig[i]);
}
export function passes(bars: Bar[], s: Plan, day: string) {
  if (bars.at(-1)?.[0] !== day) return false;
  const frames = new Map<string, Bar[]>(),
    cache = new Map<string, number[]>();
  const val = (t: Term, lag = 0) => {
    if (t.field === "Number") return t.value;
    const key = JSON.stringify(t);
    if (!frames.has(t.tf)) frames.set(t.tf, aggregate(bars, t.tf));
    if (!cache.has(key)) cache.set(key, series(frames.get(t.tf)!, t));
    return cache.get(key)!.at(-1 - t.lag - lag) ?? NaN;
  };
  function test({ a, b, factor, op }: Rule) {
    const d = val(a) - val(b) * factor;
    if (!Number.isFinite(d)) return false;
    if (op.startsWith("Cross")) {
      const p = val(a, 1) - val(b, 1) * factor;
      return (
        Number.isFinite(p) &&
        (op === ops[4] ? d > 0 && p <= 0 : d < 0 && p >= 0)
      );
    }
    return [d > 0, d >= 0, d < 0, d <= 0][ops.indexOf(op)];
  }
  return s.groups[s.join === "ALL" ? "every" : "some"]((g) =>
    g.rules[g.mode === "ALL" ? "every" : "some"](test),
  );
}
