import { useState } from "react";
const metrics = {
  week: "5D %",
  volume: "Volume",
  shares: "Average shares",
  avg_cr: "Average turnover Cr",
  ema20: "EMA 20",
  ema50: "EMA 50",
  rs_20d: "20D relative strength",
  quarter_return: "Quarter return %",
  distance9: "Distance from EMA 9 %",
  distance20: "Distance from EMA 20 %",
  distance21: "Distance from EMA 21 %",
  distance50: "Distance from EMA 50 %",
  distance100: "Distance from EMA 100 %",
  distance200: "Distance from EMA 200 %",

  close: "Close ₹",
  change: "Day %",
  month: "20D %",
  volume_ratio: "Relative volume",
  cap: "Cap ₹ Cr",
  delivery: "Delivery %",
  rsi14: "RSI 14",
  rank_score: "Setup score",
};
type Field = keyof typeof metrics;
type Rule = { field: Field; above: boolean; value: string };
export type Scan = { any: boolean; rules: Rule[] };
export const empty: Scan = { any: false, rules: [] };
export function matches(s: Record<Field, number | null>, scan: Scan) {
  const rules = scan.rules.filter((r) => r.value !== "");
  const pass = (r: Rule) => {
    const n = s[r.field];
    return n != null && (r.above ? n >= +r.value : n <= +r.value);
  };
  return !rules.length || (scan.any ? rules.some(pass) : rules.every(pass));
}
export function Rules({ scan, set }: { scan: Scan; set: (s: Scan) => void }) {
  const key = "nf2.numeric.v1";
  const [saved, update] = useState<[string, Scan][]>(() => {
    try {
      return JSON.parse(localStorage.getItem(key) || "[]");
    } catch {
      return [];
    }
  });
  const [name, label] = useState("");
  function save(items: [string, Scan][]) {
    try {
      localStorage.setItem(key, JSON.stringify(items));
      update(items);
    } catch {
      alert("Browser storage unavailable");
    }
  }
  return (
    <details>
      <summary>
        Additional numeric filters · {scan.rules.filter((r) => r.value !== "").length} active
      </summary>
      <div className="tools">
        <select
          aria-label="Match rules"
          value={+scan.any}
          onChange={(e) => set({ ...scan, any: !!+e.target.value })}
        >
          <option value="0">Match all</option>
          <option value="1">Match any</option>
        </select>
        <button
          onClick={() =>
            set({
              ...scan,
              rules: [
                ...scan.rules,
                { field: "rsi14", above: true, value: "" },
              ],
            })
          }
        >
          Add rule
        </button>
        <button onClick={() => set(empty)}>Clear rules</button>
      </div>
      {scan.rules.map((r, i) => {
        const edit = (change: Partial<Rule>) =>
          set({
            ...scan,
            rules: scan.rules.map((x, j) =>
              i === j ? { ...x, ...change } : x,
            ),
          });
        return (
          <div className="tools" key={i} style={{ flexWrap: "wrap" }}>
            <select
              aria-label="Metric"
              value={r.field}
              onChange={(e) => edit({ field: e.target.value as Field })}
            >
              {Object.entries(metrics).map(([k, v]) => (
                <option key={k} value={k}>
                  {v}
                </option>
              ))}
            </select>
            <button onClick={() => edit({ above: !r.above })}>
              {r.above ? "≥" : "≤"}
            </button>
            <input
              style={{ width: 95 }}
              aria-label="Threshold"
              type="number"
              step="any"
              value={r.value}
              onChange={(e) => edit({ value: e.target.value })}
            />
            <button
              aria-label="Remove rule"
              onClick={() =>
                set({ ...scan, rules: scan.rules.filter((_, j) => i !== j) })
              }
            >
              ×
            </button>
          </div>
        );
      })}
      <div className="tools">
        <input
          aria-label="Rule set name"
          placeholder="Rule set name"
          value={name}
          onChange={(e) => label(e.target.value)}
        />
        <button
          disabled={
            !name.trim() ||
            !scan.rules.length ||
            scan.rules.some((r) => !r.value)
          }
          onClick={() => {
            if (
              !saved.some(([n]) => n === name.trim()) ||
              confirm("Replace saved rules?")
            )
              save([
                [name.trim(), scan],
                ...saved.filter(([n]) => n !== name.trim()),
              ]);
          }}
        >
          Save rules locally
        </button>
      </div>
      {saved.map(([n, s]) => (
        <span key={n}>
          <button
            onClick={() => {
              label(n);
              set(s);
            }}
          >
            {n}
          </button>
          <button
            aria-label={"Delete " + n}
            onClick={() => {
              if (confirm("Delete saved rules?"))
                save(saved.filter(([x]) => x !== n));
            }}
          >
            ×
          </button>
        </span>
      ))}
    </details>
  );
}
