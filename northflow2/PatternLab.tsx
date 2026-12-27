import { useEffect, useState } from "react";
import {
  Radar,
  History,
  ChartNoAxesCombined,
  FlaskConical,
  ArrowUpRight,
  LockKeyhole,
  Eye,
} from "lucide-react";
import { Chart } from "./Chart";
import url from "../research/sf04/terminal.json?url";
import "./pattern.css";

type Case = {
  date: string;
  family: string;
  symbol: string;
  distance: number;
  pre: number[];
  after: number[];
  id: string;
};
type Base = { name: string; family: string; cases: Case[]; pre: number[] };
type Sector = Base & {
  kind: "sector";
  history: number[][];
  dates: string[];
  rel: number;
};
type Stock = Base & {
  kind: "stock";
  group: string;
  industry: string;
  sector: string;
  metric: string;
  value: number;
  turn: number;
  rs: number;
  volume: number;
  delivery: number;
  volatility: number;
  signals: string[];
  bars: [string, number, number, number, number, number][];
};
type Model = {
  pool: string;
  model: string;
  signals: number;
  h: number;
  coverage: number;
  net: number;
  median: number;
  trade: number;
  low: number;
  high: number;
  maxDD: number;
  sharpe: number;
  sortino: number;
  gross: number;
  brier: number;
  priorBrier: number;
  ece: number;
};
type Pack = {
  day: string;
  sectors: Sector[];
  stocks: Stock[];
  models: Model[];
  reliability: {
    pool: string;
    forecast: number;
    observed: number;
    n: number;
  }[];
};
const pct = (v: number) => (v == null ? "—" : (100 * v).toFixed(1) + "%");
const fmt = (v: number) => (v == null ? "—" : v.toFixed(2));
const color = (v: number) => (v >= 0 ? "pos" : "neg");
const last = (a: number[]) => a[a.length - 1];
const names = [
  "Strength rank",
  "Emerging",
  "Acceleration",
  "Breadth",
  "Turnover share",
  "20D return",
  "Durability",
];
const trace = (s: Sector, i: number) => s.history.map((r) => r[i]);
function Lines({
  a,
  b = [],
  mini = false,
}: {
  a: number[];
  b?: number[];
  mini?: boolean;
}) {
  const min = Math.min(...a, ...b),
    max = Math.max(...a, ...b);
  const h = mini ? 30 : 150;
  const points = (v: number[]) =>
    v
      .map((y, i) =>
        [
          (i * 500) / (a.length - 1),
          h - 4 - ((h - 8) * (y - min)) / (max - min || 1),
        ].join(","),
      )
      .join(" ");
  return (
    <svg
      className={mini ? "mini" : "lines"}
      viewBox={"0 0 500 " + h}
      preserveAspectRatio="none"
      aria-label="Historical trajectory"
      role="img"
    >
      {!mini &&
        [4, 39, 75, 111, 146].map((y) => (
          <path key={y} d={"M0 " + y + "H500"} stroke="#253343" />
        ))}
      {[a, b].map(
        (v, i) =>
          v.length > 1 && (
            <polyline
              key={i}
              fill="none"
              stroke={i ? "#80aaff" : "#41d9ad"}
              vectorEffect="non-scaling-stroke"
              strokeWidth={mini ? 1.4 : 2.2}
              points={points(v)}
            />
          ),
      )}
    </svg>
  );
}
function Stat({ name, v }: { name: string; v: string }) {
  return (
    <div className="stat">
      <small>{name}</small>
      <b>{v}</b>
    </div>
  );
}
function Explorer({ item }: { item: Stock | Sector }) {
  const [h, set] = useState(20),
    [reveal, show] = useState(false),
    [id, pick] = useState(0);
  const cs = item.cases,
    c = cs[id];
  if (!c) return <p>Insufficient comparable history</p>;
  const values = cs.map((r) => r.after[h - 1]).sort((x, y) => x - y);
  const times = cs
    .map((r) => r.after.slice(0, h).findIndex((y) => y >= 0.07) + 1)
    .filter(Boolean);
  const path = c.pre.concat(reveal ? c.after.slice(0, h) : []);
  return (
    <div className="lab-grid explorer">
      <div className="box">
        <div className="row">
          <h3>Comparable sessions · {cs.length}</h3>
          <select
            aria-label="Horizon"
            value={h}
            onChange={(e) => set(+e.target.value)}
          >
            {[5, 10, 20].map((v) => (
              <option value={v} key={v}>
                {v} sessions
              </option>
            ))}
          </select>
        </div>
        <p>Similarity = 100 / (1 + standardized distance). Descriptive only.</p>
        <div className="cases">
          {cs.map((r, i) => (
            <button
              key={r.id}
              className={i === id ? "active" : ""}
              onClick={() => {
                pick(i);
                show(false);
              }}
            >
              <span>
                <b>{r.symbol}</b>
                <small>
                  {r.date} · {r.family}
                </small>
              </span>
              <Lines a={r.pre} mini />
              <span>
                {(100 / (1 + r.distance)).toFixed(0)} / 100
                {reveal && (
                  <small className={color(r.after[h - 1])}>
                    {pct(r.after[h - 1])}
                  </small>
                )}
              </span>
            </button>
          ))}
        </div>
      </div>
      <div className="box">
        <div className="row">
          <h3>Historical replay</h3>
          <button className="accent" onClick={() => show(!reveal)}>
            {reveal ? <LockKeyhole /> : <Eye />}
            {reveal ? "Hide outcomes" : "Reveal outcomes"}
          </button>
        </div>
        <p>
          <b className="pos">
            {c.symbol} · {c.date}
          </b>{" "}
          &nbsp; / &nbsp; <b className="blue">{item.name} · 30 Sep 2026</b>
        </p>
        <Lines a={path} b={item.pre} />
        <div className="row">
          <small>20 sessions before</small>
          <small>
            {reveal
              ? "+" + h + " sessions"
              : "Signal close · normalized to zero"}
          </small>
        </div>
        {reveal ? (
          <>
            <div className="stats">
              <Stat name="Selected case" v={pct(c.after[h - 1])} />
              <Stat
                name="Median"
                v={pct(
                  (values[Math.floor((values.length - 1) / 2)] +
                    values[Math.floor(values.length / 2)]) /
                    2,
                )}
              />
              <Stat
                name="Nonpositive"
                v={values.filter((x) => x <= 0).length + " / " + cs.length}
              />
              <Stat
                name="Worst close"
                v={pct(Math.min(...cs.flatMap((r) => r.after.slice(0, h))))}
              />
            </div>
            <h3>Closing returns · low to high</h3>
            <div className="hist">
              {values.map((v, i) => (
                <i
                  key={i}
                  title={pct(v)}
                  style={{
                    height: Math.max(
                      3,
                      (Math.abs(v) / Math.max(...values.map(Math.abs), 0.001)) *
                        60,
                    ),
                    background: v >= 0 ? "#28b597" : "#db737a",
                  }}
                />
              ))}
            </div>
            <p>
              First +7% close within {h} sessions · {times.length} cases
              {times.length
                ? " · days " + times.sort((a, b) => a - b).join(", ")
                : ""}
            </p>
            <small>
              Price only, before costs. Overlapping market windows can reduce
              independent support.{" "}
              {cs.length < 8
                ? "Insufficient evidence."
                : "No validated probability."}
            </small>
          </>
        ) : (
          <p className="lock">
            Outcomes hidden. Compare both paths through the signal date before
            revealing subsequent price changes.
          </p>
        )}
      </div>
    </div>
  );
}
function Workspace({ data }: { data: Pack }) {
  const { sectors, stocks } = data;
  const [view, set] = useState(0),
    [metric, sort] = useState(0),
    [q, search] = useState(""),
    [pool, choose] = useState("continuation");
  const ordered = [...sectors].sort(
    (a, b) => last(trace(b, metric)) - last(trace(a, metric)),
  );
  const [s, focus] = useState(ordered[0]),
    [b, compare] = useState(ordered[1]),
    [stock, inspect] = useState(stocks[0]);
  const [example, open] = useState<Stock | Sector>(s);
  const examples = [...stocks, ...sectors];
  const model = data.models.find(
    (m) => m.pool === pool && m.model === "trajectory",
  )!;
  const pick = (v: Stock | Sector) => {
    open(v);
    set(1);
  };
  const list = stocks.filter((r) => r.sector === s.name);
  const chooseStock = (v: Stock) => {
    inspect(v);
    set(2);
  };
  const filtered = ordered.filter((v) =>
    v.name.toLowerCase().includes(q.toLowerCase()),
  );
  const track = trace(s, metric);
  return (
    <section className="sf4">
      <div className="row">
        <div>
          <small className="tag">
            SF04.1 &nbsp; / &nbsp; HISTORICAL RESEARCH
          </small>
          <h1>Pattern intelligence</h1>
        </div>
        <div className="stamp">
          NSE close · {data.day} &nbsp; / &nbsp; Development sample
        </div>
      </div>
      <div className="modes">
        {[Radar, History, ChartNoAxesCombined, FlaskConical].map((Icon, i) => (
          <button
            key={i}
            className={i === view ? "active" : ""}
            onClick={() => set(i)}
          >
            <Icon />
            {
              [
                "Sector radar",
                "Pattern explorer",
                "Stock intelligence",
                "Strategy lab",
              ][i]
            }
          </button>
        ))}
      </div>
      {view === 0 && (
        <>
          <div className="lab-grid">
            <div className="box">
              <div className="row">
                <h3>Sector ranking</h3>
                <input
                  placeholder="Filter sectors"
                  aria-label="Filter sectors"
                  value={q}
                  onChange={(e) => search(e.target.value)}
                />
              </div>
              <div className="row">
                <select
                  aria-label="Rank metric"
                  value={metric}
                  onChange={(e) => sort(+e.target.value)}
                >
                  {names.map((v, i) => (
                    <option key={v} value={i}>
                      {v}
                    </option>
                  ))}
                </select>
                <small>30 sessions · high to low</small>
              </div>
              <div className="ranks">
                {filtered.map((v, i) => {
                  const t = trace(v, metric),
                    y = last(t);
                  return (
                    <button
                      key={v.name}
                      className={s === v ? "active" : ""}
                      onClick={() => focus(v)}
                    >
                      <small>{i + 1}</small>
                      <span>
                        {v.name}
                        <i
                          style={{
                            width: Math.min(100, Math.abs(y) * 100) + "%",
                          }}
                        />
                      </span>
                      <Lines a={t} mini />
                      <b className={color(y)}>{pct(y)}</b>
                    </button>
                  );
                })}
                {!filtered.length && <p>No matching sectors</p>}
              </div>
            </div>
            <div className="stack">
              <div className="box">
                <div className="row">
                  <h2>{s.name}</h2>
                  <button onClick={() => pick(s)}>
                    Compare patterns <ArrowUpRight />
                  </button>
                </div>
                <div className="stats">
                  {[1, 2, 3, 4].map((i) => (
                    <Stat key={i} name={names[i]} v={pct(last(trace(s, i)))} />
                  ))}
                </div>
                <div className="row">
                  <span className="pos">
                    {names[metric]} · {pct(last(track))}
                  </span>
                  <select
                    className="blue"
                    aria-label="Comparison sector"
                    value={b.name}
                    onChange={(e) =>
                      compare(sectors.find((v) => v.name === e.target.value)!)
                    }
                  >
                    {sectors.map((v) => (
                      <option key={v.name}>{v.name}</option>
                    ))}
                  </select>
                </div>
                <Lines a={track} b={trace(b, metric)} />
                <div className="row">
                  <small>{s.dates[0]}</small>
                  <small>{data.day}</small>
                </div>
                <p>
                  {s.family} · 5D rank change{" "}
                  {fmt(100 * (last(trace(s, 0)) - trace(s, 0).at(-6)!))} pts ·
                  vs sector mean {pct(s.rel)} over 20 sessions
                </p>
              </div>
              <div className="box">
                <div className="row">
                  <h3>Industry &amp; stock examples</h3>
                  <small>Selected historical cases</small>
                </div>
                {list.map((v) => (
                  <button
                    className="pick"
                    key={v.name}
                    onClick={() => chooseStock(v)}
                  >
                    <b>{v.name}</b>
                    <small>{v.industry}</small>
                    <span>{v.group}</span>
                    <ArrowUpRight />
                  </button>
                ))}
                {!list.length && (
                  <p>No examples with continuous bars for this group.</p>
                )}
              </div>
            </div>
          </div>
          <div className="box">
            <h3>Sector history · {names[metric]}</h3>
            <p>
              Each cell shows one session. Darker cells indicate lower values.
              Hover for the date and value.
            </p>
            {filtered.map((v) => (
              <button key={v.name} className="heat" onClick={() => focus(v)}>
                <span>{v.name}</span>
                {trace(v, metric).map((y, i) => (
                  <i
                    key={i}
                    title={v.dates[i] + " · " + pct(y)}
                    style={{
                      background: y < 0 ? "#f68087" : "#40deb2",
                      opacity:
                        0.12 +
                        Math.min(
                          1,
                          Math.abs(y) * (metric >= 4 && metric <= 5 ? 5 : 1),
                        ) *
                          0.88,
                    }}
                  />
                ))}
              </button>
            ))}
          </div>
          <small>
            20-day return percentile measures strength. Emerging averages
            movement, residual change, resilience, trend shifts, participation
            and activity. Acceleration combines changes in relative return and
            rank. All are descriptive.
          </small>
        </>
      )}
      {view === 1 && (
        <>
          <div className="row">
            <select
              aria-label="Research case"
              value={example.name}
              onChange={(e) =>
                open(examples.find((v) => v.name === e.target.value)!)
              }
            >
              {examples.map((v) => (
                <option key={v.name} value={v.name}>
                  {v.name} · {v.family}
                </option>
              ))}
            </select>
            <small>
              Complete 20-session historical windows · {stocks.length} stocks
              and {sectors.length} sectors
            </small>
          </div>
          <Explorer key={example.name} item={example} />
        </>
      )}
      {view === 2 && (
        <div className="box">
          <div className="row">
            <select
              aria-label="Stock"
              value={stock.name}
              onChange={(e) =>
                inspect(stocks.find((v) => v.name === e.target.value)!)
              }
            >
              {stocks.map((v) => (
                <option key={v.name} value={v.name}>
                  {v.name} · {v.group}
                </option>
              ))}
            </select>
            <button className="accent" onClick={() => pick(stock)}>
              Historical analogues <ArrowUpRight />
            </button>
          </div>
          <h2>
            {stock.name} · ₹{fmt(stock.bars.at(-1)![4])}
          </h2>
          <p>
            {stock.sector} / {stock.industry} · {stock.family} · Highest
            available {stock.metric} ({fmt(stock.value)}) within the sector
            candidate group
          </p>
          <div className="stats">
            <Stat name="3D relative strength" v={pct(stock.rs)} />
            <Stat name="Daily volatility" v={pct(stock.volatility)} />
            <Stat name="Turnover" v={"₹" + fmt(stock.turn / 1e7) + " Cr"} />
            <Stat name="Relative volume" v={fmt(stock.volume) + "×"} />
          </div>
          <Chart
            key={stock.name}
            day={data.day}
            file={null}
            history={stock.bars}
          />
          <p>Last ten eligible observations · {stock.signals.join(" → ")}</p>
          <a href="https://www.tradingview.com/">
            TradingView Lightweight Charts™
          </a>
        </div>
      )}
      {view === 3 && (
        <div className="box">
          <div className="row">
            <h3>Chronological comparisons</h3>
            <select
              aria-label="Strategy"
              value={pool}
              onChange={(e) => choose(e.target.value)}
            >
              {["continuation", "shadow", "sector"].map((k) => (
                <option key={k}>{k}</option>
              ))}
            </select>
          </div>
          <p>
            July 2025 – September 2026 · {model.h} sessions ·{" "}
            {pool === "sector" ? "Gross sector returns" : "60 bp round trip"} ·
            No prospective validation
          </p>
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  {[
                    "Model",
                    "Picks",
                    "Coverage",
                    "Gross",
                    "Median",
                    "Slot mean",
                    "95% interval",
                    "Max DD",
                    "Sharpe",
                    "Sortino",
                  ].map((a) => (
                    <th key={a}>{a}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {data.models
                  .filter((m) => m.pool === pool)
                  .map((m) => (
                    <tr key={m.model}>
                      <td>
                        {m.model === "reference"
                          ? pool === "sector"
                            ? "20D momentum"
                            : pool === "shadow"
                              ? "SF03"
                              : "SF03 ex compression"
                          : m.model === "trajectory"
                            ? "SF04 path"
                            : m.model}
                      </td>
                      <td>{m.signals}</td>
                      <td>{pct(m.coverage)}</td>
                      <td>{pct(m.gross)}</td>
                      <td>{pct(m.median)}</td>
                      <td className={color(m.net)}>{pct(m.net)}</td>
                      <td>
                        {pct(m.low)} to {pct(m.high)}
                      </td>
                      <td>{pct(m.maxDD)}</td>
                      <td>{fmt(m.sharpe)}</td>
                      <td>{fmt(m.sortino)}</td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
          <p>
            Coverage counts allocated slots. Cash earns zero. v32 reconstructs
            production scoring. Other rows are historical experiments. Intervals
            use 20-session blocks.
          </p>
          <h3>Calibration · SF04 path</h3>
          <p>
            Positive outcomes · Brier {model.brier.toFixed(4)} vs prior{" "}
            {model.priorBrier.toFixed(4)} · Error {pct(model.ece)}. Forecasts
            are unvalidated.
          </p>
          {data.reliability
            .filter((r) => r.pool === pool)
            .map((r) => (
              <div className="cal" key={r.forecast}>
                <small>{r.n} samples</small>
                <span>
                  <i style={{ width: pct(r.forecast) }} />
                  <i style={{ width: pct(r.observed) }} />
                </span>
                <small>
                  Forecast {pct(r.forecast)} · Observed {pct(r.observed)}
                </small>
              </div>
            ))}
        </div>
      )}
    </section>
  );
}
export default function PatternLab() {
  const [data, set] = useState<Pack>(),
    [error, fail] = useState(false);
  useEffect(() => {
    const c = new AbortController();
    fetch(url, { signal: c.signal })
      .then((r) => r.json())
      .then((d) => {
        if (!d.sectors?.length || !d.stocks?.length || !d.models?.length)
          throw Error();
        set(d);
      })
      .catch(() => {
        if (!c.signal.aborted) fail(true);
      });
    return () => c.abort();
  }, []);
  return error ? (
    <p role="alert">Could not load the historical snapshot. Reload to retry.</p>
  ) : data ? (
    <Workspace data={data} />
  ) : (
    <p>Loading historical snapshot…</p>
  );
}
