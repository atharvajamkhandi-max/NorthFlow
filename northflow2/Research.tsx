/// <reference types="vite/client" />
import { Archives } from "./Archives";
import { asset } from "./snapshot";
import { useEffect, useState } from "react";
type Row = Record<string, any>;
type Data = {
  day: string;
  groups: Row[];
  radar: Row[];
  signals: Row[];
  scale?: Record<string, number>;
  changes?: Row[];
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
  "Historical similarity",
  "Personal setups",
  "Next day",
  "Breakout failures",
  "Model history",
  "Group comparison",
  ...(import.meta.env.MODE === "sf03" ? ["SF03 research"] : []),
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
      r.Liquid &&
      (filter !== "Ignition" || r.Impulse) &&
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
      {import.meta.env.MODE === "sf03" && view === 12 && <ResearchSnapshot />}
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
            {signals.length} liquid matches · {data.signals.length} stocks with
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
      {view===10 && <Archives day={day}/>}{view===11 && <Compare groups={data.groups} industry={industry}/>}{view >= 6 && view<=9 && <Study key={view} data={data} view={view} stock={stock} />}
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

function Study({
  data,
  view,
  stock,
}: {
  data: Data;
  view: number;
  stock: (s: string) => void;
}) {
  const rows = data.signals.filter((s) => s.Liquid);
  const [symbol, pick] = useState(rows[0]?.symbol || ""),
    [h, set] = useState("5"),
    [label, choose] = useState(""),
    [confirmed, confirm] = useState(view === 8),
    [clear, clean] = useState(false),
    [hot, heat] = useState(false);
  const [pool, load] = useState<{ columns: string[]; data: any[][] } | null>(),
    [text, search] = useState("");
  useEffect(() => {
    if (view !== 6 || !data.scale) return;
    const c = new AbortController();
    load(undefined);
    fetch(asset("matches" + h + ".json"), { signal: c.signal })
      .then((r) => r.json())
      .then((v) => {
        if (!c.signal.aborted) load(v);
      })
      .catch(() => {
        if (!c.signal.aborted) load(null);
      });
    return () => c.abort();
  }, [view, h, data]);
  if (!data.scale) return <p>This archive predates detailed setup research.</p>;
  const target = rows.find((s) => s.symbol === symbol);
  if (view === 6) {
    const matches: Row[] = [];
    if (pool && target) {
      const dims = Object.entries(data.scale).map(([k, w]) => ({
        i: pool.columns.indexOf(k),
        w,
        v: target[k],
      }));
      const best = new Map<string, Row>();
      for (const a of pool.data) {
        const distance = Math.sqrt(
          dims.reduce(
            (sum, d) =>
              d.v == null || a[d.i] == null
                ? Infinity
                : sum + ((a[d.i] - d.v) / d.w) ** 2,
            0,
          ) / dims.length,
        );
        if (distance <= 1 && distance < (best.get(a[0])?.Distance ?? Infinity))
          best.set(a[0], {
            Distance: distance,
            ...Object.fromEntries(pool.columns.map((k, i) => [k, a[i]])),
          });
      }
      matches.push(
        ...[...best.values()]
          .sort((a, b) => a.Distance - b.Distance)
          .slice(0, 30),
      );
    }
    return (
      <>
        <div className="tools">
          <label>
            Compare{" "}
            <select value={symbol} onChange={(e) => pick(e.target.value)}>
              {rows
                .map((r) => r.symbol)
                .sort()
                .map((k) => (
                  <option key={k}>{k}</option>
                ))}
            </select>
          </label>
          <label>
            Forward sessions{" "}
            <select value={h} onChange={(e) => set(e.target.value)}>
              {[1, 3, 5, 10, 20].map((n) => (
                <option key={n}>{n}</option>
              ))}
            </select>
          </label>
        </div>
        <p>
          Closest match per stock across nine measures. Only outcomes completed
          before the selected session. Lower distance means closer.
        </p>
        {pool ? (
          <Grid
            rows={matches}
            fields={{
              symbol: "Stock",
              date: "Session",
              Distance: "Distance",
              Setup: "Setup",
              Risk: "Risk",
              RSI: "RSI",
              "Volume x": "Vol ×",
              "Forward %": "Return %",
              "Best close %": "Best %",
              "Worst close %": "Worst %",
            }}
            select={(r) => stock(r.symbol)}
          />
        ) : (
          <p>{pool === null ? "History unavailable" : "Loading history…"}</p>
        )}
        <h3>{symbol} · Stage changes</h3>
        <Grid
          rows={data.changes?.filter((r) => r.symbol === symbol) || []}
          fields={{
            date: "Session",
            Stage: "Stage",
            "Prior setup": "Prior setup",
            Risk: "Risk",
            Close: "Close",
            RSI: "RSI",
          }}
        />
      </>
    );
  }
  const key = view === 9 ? "Risk" : "Setup";
  const labels = [
    ...new Set<string>(
      rows.flatMap((r) => (r[key] || "").split(" | ")).filter(Boolean),
    ),
  ].sort();
  const hits = rows.filter(
    (r) =>
      r.symbol.includes(text.trim().toUpperCase()) &&
      (!hot || r.Ignition) &&
      (!confirmed || r.Stage === "Confirmed") &&
      (!clear || !r.Risk) &&
      (!label || r[key]?.split(" | ").includes(label)) &&
      (view === 9
        ? r.Risk
        : view === 7
          ? r.Setup
          : !r.Risk &&
            [
              "Approaching EMA 21",
              "Setup ready",
              "Developing",
              "Confirmed",
            ].includes(r.Stage) &&
            (r.Setup ||
              r.Ignition ||
              r["Hidden accumulation"] ||
              r["Delivery accumulation"])),
  );
  return (
    <>
      <div className="tools">
        <input
          placeholder="Filter symbol"
          value={text}
          onChange={(e) => search(e.target.value)}
        />
        <select
          aria-label={key + " family"}
          value={label}
          onChange={(e) => choose(e.target.value)}
        >
          <option value="">All {key.toLowerCase()} types</option>
          {labels.map((k) => (
            <option key={k}>{k}</option>
          ))}
        </select>
        <button className={hot ? "on" : ""} onClick={() => heat(!hot)}>
          Igniting industries
        </button>
        {view !== 9 && (
          <button
            className={confirmed ? "on" : ""}
            onClick={() => confirm(!confirmed)}
          >
            Confirmed only
          </button>
        )}
        {view === 7 && (
          <button className={clear ? "on" : ""} onClick={() => clean(!clear)}>
            No risk flags
          </button>
        )}
      </div>
      <p>
        {hits.length} liquid stocks ·{" "}
        {view === 9
          ? "Select Lost breakout to isolate failures from other warning flags."
          : view === 8
            ? "Excludes flagged and extended stocks. Review at the next session."
            : "Select a family to narrow the radar."}
      </p>
      <Grid
        rows={hits}
        fields={{
          symbol: "Stock",
          industry: "Industry",
          Stage: "Stage",
          Setup: "Setup",
          Risk: "Risk",
          RSI: "RSI",
          "Volume x": "Vol ×",
          "Sector breadth %": "Breadth %",
        }}
        select={(r) => stock(r.symbol)}
      />
    </>
  );
}

function Compare({
  groups,
  industry,
}: {
  groups: Row[];
  industry: (name: string) => void;
}) {
  const [names, select] = useState<string[]>(
    groups.slice(0, 2).map((r) => r.entity_name),
  );
  const [query, find] = useState("");
  const selected = names.map((n) => groups.find((r) => r.entity_name === n)!);
  const keys = Object.keys(groups[0] || {}).filter(
    (k) => k !== "entity_name" && k.toLowerCase().includes(query.toLowerCase()),
  );
  return (
    <>
      <p>
        Choose up to five groups. Select a column heading to open its stocks.
      </p>
      <div className="tools">
        <select
          aria-label="Add industry"
          value=""
          onChange={(e) => {
            if (e.target.value) select([...names, e.target.value]);
          }}
          disabled={names.length >= 5}
        >
          <option value="">Add industry</option>
          {groups
            .map((r) => r.entity_name)
            .sort()
            .filter((n) => !names.includes(n))
            .map((n) => (
              <option key={n}>{n}</option>
            ))}
        </select>
        {names.map((n) => (
          <button key={n} onClick={() => select(names.filter((v) => v !== n))}>
            {n} ×
          </button>
        ))}
      </div>
      <input
        placeholder="Find metric"
        value={query}
        onChange={(e) => find(e.target.value)}
      />
      <section className="table">
        <table>
          <thead>
            <tr>
              <th>Metric</th>
              {names.map((n) => (
                <th key={n}>
                  <button onClick={() => industry(n)}>{n} ↗</button>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {keys.map((k) => (
              <tr key={k}>
                <td>{k.replaceAll("_", " ")}</td>
                {selected.map((r) => (
                  <td key={r.entity_name}>{val(r[k])}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </>
  );
}

// Research branch only. Vite removes this import from normal builds.
function ResearchSnapshot() {
  const [html, setHtml] = useState("");
  useEffect(() => {
    if (import.meta.env.MODE === "sf03") {
      import("../research/sf03/radar.html?raw")
        .then(({ default: markup }) => setHtml(markup))
        .catch(() => setHtml("<p>Research snapshot unavailable.</p>"));
    }
  }, []);
  if (!html) return <p>Loading historical research…</p>;
  return (
    <iframe
      title="Historical SF03 Sector Radar"
      sandbox="allow-scripts"
      srcDoc={html}
      style={{ width: "100%", height: "85vh", border: 0 }}
    />
  );
}
