import { asset } from "./snapshot";
import { useEffect, useState } from "react";
type Row = Record<string, any>;
type Data = {
  day: string;
  groups: Row[];
  radar: Row[];
  signals: Row[];
  rotation: Row[];
  scores: Record<string, Record<string, Row[]>>;
  days: Row[];
};
const views = [
  "Industry intelligence",
  "Rotation radar",
  "Rotation map",
  "Setup tracker",
  "Performance",
  "Data health",
];
const val = (x: unknown) =>
  x == null
    ? "—"
    : typeof x === "number"
      ? x.toLocaleString("en-IN", { maximumFractionDigits: 2 })
      : String(x);
function Grid({
  rows,
  fields,
  select,
}: {
  rows: Row[];
  fields: Record<string, string>;
  select?: (r: Row) => void;
}) {
  return rows.length ? (
    <section className="table">
      <table>
        <thead>
          <tr>
            {Object.values(fields).map((k) => (
              <th key={k}>{k}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>
              {Object.keys(fields).map((k, j) => (
                <td key={k}>
                  {j === 0 && select ? (
                    <button className="green" onClick={() => select(r)}>
                      {val(r[k])} ↗
                    </button>
                  ) : (
                    val(r[k])
                  )}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  ) : (
    <p>No matching records this session.</p>
  );
}
export function Research({
  day,
  industry,
  stock,
}: {
  day: string;
  industry: (s: string) => void;
  stock: (s: string) => void;
}) {
  const [data, load] = useState<Data>(),
    [error, fail] = useState(false),
    [view, change] = useState(0),
    [filter, set] = useState(""),
    [query, search] = useState(""),
    [source, origin] = useState("Recorded"),
    [n, windowSize] = useState("15"),
    [date, replay] = useState(day),
    [min, count] = useState(5),
    [action, choose] = useState("");
  useEffect(() => {
    fetch(asset("research.json"))
      .then((r) => r.json())
      .then((d) => (d.day === day ? load(d) : fail(true)))
      .catch(() => fail(true));
  }, [day]);
  if (!data)
    return (
      <p>
        {error
          ? "Session mismatch or missing snapshot. Refresh or open Classic."
          : "Loading research…"}
      </p>
    );
  const groups = data.groups
    .filter(
      (r) =>
        r.constituent_count >= min && (!action || action === r.final_action),
    )
    .sort(
      (a, b) =>
        b[filter || "current_strength"] - a[filter || "current_strength"],
    );
  const radar =
    filter === "Turnarounds"
      ? data.radar.filter(
          (r) => r.v3_2_strength < 55 && r.early_radar_score >= 60,
        )
      : filter === "All groups"
        ? data.radar
        : data.radar.slice(0, 5);
  const flags = [
    "Hidden accumulation",
    "Market divergence",
    "Delivery accumulation",
    "Ignition",
  ];
  const match = (v: string) => v?.toLowerCase().includes(query.toLowerCase());
  const signals = data.signals.filter(
    (r) =>
      match(r.symbol) &&
      (!filter
        ? r.Stage !== "Inactive"
        : flags.includes(filter)
          ? r[filter]
          : r.Stage === filter),
  );
  const dots = data.rotation.filter(
    (r) => r.date === date && r.n >= min && match(r.industry),
  );
  const scale = Math.max(
    1,
    ...dots.flatMap((r) => [Math.abs(r.x), Math.abs(r.y)]),
  );
  const opts = (items: string[]) =>
    items.map((v) => <option key={v}>{v}</option>);
  return (
    <div className="research">
      <div className="tools">
        {views.map((v, i) => (
          <button
            key={v}
            className={i === view ? "on" : ""}
            onClick={() => {
              change(i);
              set("");
              search("");
            }}
          >
            {v}
          </button>
        ))}
      </div>
      {view < 4 && (
        <div className="tools">
          <label>
            <input
              placeholder={view === 3 ? "Find symbol" : "Find industry"}
              value={query}
              onChange={(e) => search(e.target.value)}
            />
          </label>
          {(view === 0 || view === 2) && (
            <label>
              Minimum stocks
              <input
                type="number"
                min="1"
                style={{ width: 63 }}
                value={min}
                onChange={(e) => count(Math.max(1, +e.target.value))}
              />
            </label>
          )}
          {view === 0 && (
            <>
              <select value={action} onChange={(e) => choose(e.target.value)}>
                <option value="">All actions</option>
                {opts([...new Set(data.groups.map((r) => r.final_action))])}
              </select>
              <select value={filter} onChange={(e) => set(e.target.value)}>
                <option value="">Model strength</option>
                <option value="breadth_50">Participation</option>
                <option value="avg_volume_ratio">Trading activity</option>
                <option value="score_change_5d">Momentum</option>
              </select>
            </>
          )}
          {view === 1 &&
            ["Top opportunities", "Turnarounds", "All groups"].map((x) => (
              <button
                key={x}
                className={(filter || "Top opportunities") === x ? "on" : ""}
                onClick={() => set(x)}
              >
                {x}
              </button>
            ))}
          {view === 2 && (
            <select value={date} onChange={(e) => replay(e.target.value)}>
              {opts([...new Set(data.rotation.map((r) => r.date))].reverse())}
            </select>
          )}
          {view === 3 && (
            <select value={filter} onChange={(e) => set(e.target.value)}>
              <option value="">Active stages</option>
              {opts([...flags, ...new Set(data.signals.map((s) => s.Stage))])}
            </select>
          )}
        </div>
      )}
      {view === 0 && (
        <Grid
          rows={groups.filter((r) => match(r.entity_name))}
          fields={{
            entity_name: "Industry",
            constituent_count: "Stocks",
            current_strength: "Strength",
            score_change_5d: "5D change",
            breadth_50: "Above EMA 50 %",
            avg_volume_ratio: "Vol ×",
            avg_return_5d: "5D %",
            flow_state: "Flow",
            final_action: "Model action",
            risk_score: "Risk",
            confidence_score: "Confidence",
          }}
          select={(r) => industry(r.entity_name)}
        />
      )}
      {view === 1 && (
        <>
          <p>
            Early accumulation · Shadow model. Turnarounds require strength
            below 55 and radar score of at least 60.
          </p>
          <Grid
            rows={radar.filter((r) => match(r.industry))}
            fields={{
              industry: "Industry",
              early_radar_score: "Radar",
              v3_2_strength: "Strength",
              alert_level: "Signal",
              expected_lead_days: "Est. sessions",
              constituents: "Stocks",
              cross_stock_synchronization: "Sync",
            }}
            select={(r) => industry(r.industry)}
          />
        </>
      )}
      {view === 2 && (
        <>
          <p>
            Horizontal 20D relative strength · Vertical 5D relative strength · ±
            {val(scale)}%. Select an industry to see its latest stocks.
          </p>
          <svg viewBox="0 0 700 350" style={{ maxHeight: 460, width: "100%" }}>
            <path stroke="#444" d="M350 0V350 M0 175H700" />
            {["Improving", "Leading", "Lagging", "Weakening"].map((x, i) => (
              <text
                key={x}
                x={i % 2 ? 610 : 12}
                y={i > 1 ? 336 : 20}
                fill="#aaa"
                fontSize={14}
              >
                {x}
              </text>
            ))}
            {dots.map((r) => (
              <circle
                key={r.industry}
                style={{ cursor: "pointer" }}
                onClick={() => industry(r.industry)}
                cx={350 + (330 * r.x) / scale}
                cy={175 - (150 * r.y) / scale}
                r={5}
                fill={
                  r.y > 0
                    ? r.x > 0
                      ? "#39ce95"
                      : "#34baff"
                    : r.x > 0
                      ? "#f6ba58"
                      : "#ff6671"
                }
                opacity=".82"
              >
                <title>
                  {r.industry} · {val(r.x)} / {val(r.y)}
                </title>
              </circle>
            ))}
          </svg>
          <Grid
            rows={dots.sort((a, b) => b.y - a.y)}
            fields={{
              industry: "Industry",
              n: "Stocks",
              x: "20D RS %",
              y: "5D RS %",
            }}
            select={(r) => industry(r.industry)}
          />
        </>
      )}
      {view === 3 && (
        <>
          <p>
            {signals.length} matches · {data.signals.length} stocks with
            lifecycle records
          </p>
          <Grid
            rows={signals}
            fields={{
              symbol: "Symbol",
              Stage: "Stage",
              Setup: "Setup",
              "Prior setup": "Prior setup",
              Liquid: "Liquid",
            }}
            select={(r) => stock(r.symbol)}
          />
        </>
      )}
      {view === 4 && (
        <>
          <div className="tools">
            <select value={source} onChange={(e) => origin(e.target.value)}>
              {opts(Object.keys(data.scores))}
            </select>
            <select value={n} onChange={(e) => windowSize(e.target.value)}>
              <option value="15">15 sessions</option>
              <option value="20">20 sessions</option>
            </select>
          </div>
          <p>
            Highest subsequent high from signal close over complete windows.
            Overlapping signals, before costs. Replay uses current membership.
          </p>
          <Grid
            rows={data.scores[source]?.[n] || []}
            fields={{
              screen: "Screen",
              signals: "Signals",
              priced: "Complete",
              hit5: "Reached 5% · %",
              hit7: "Reached 7% · %",
              median: "Median peak %",
            }}
          />
        </>
      )}
      {view === 5 && (
        <Grid
          rows={data.days}
          fields={{
            date: "Session",
            prices: "Price records",
            metrics: "Stock metrics",
            industries: "Industry metrics",
          }}
        />
      )}
    </div>
  );
}
