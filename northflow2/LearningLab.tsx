import { useEffect, useState } from "react";
import {
  Activity,
  ArrowUpDown,
  History,
  ScanLine,
  ChevronLeft,
  ChevronRight,
  Eye,
  BookOpen,
} from "lucide-react";
import "./pattern.css";
import "./learning.css";
const files = import.meta.glob<string>("../research/sf05/web/*.json", {
  query: "?url",
  import: "default",
  eager: true,
});
async function read(name: string) {
  const r = await fetch(files["../research/sf05/web/" + name + ".json"]);
  if (!r.ok) throw Error("Archive unavailable");
  return r.json();
}
const pools: Record<string, string> = {
  continuation: "Continuation · 20 sessions",
  sector: "Emerging sectors · 5 sessions",
  shadow: "Early shadow · 5 sessions",
  base10: "Continuation · 10 sessions",
  sector3: "Emerging sectors · 3 sessions",
  broad: "Stock only · 20 sessions",
};
const names: Record<string, string> = {
  expanding: "Expanding",
  decay: "Adaptive · 126 half-life",
  frozen: "Frozen",
  quarter: "Quarterly expanding",
  roll126: "Rolling · 126",
  roll252: "Rolling · 252",
  baseline: "Momentum",
  stockOnly: "Without sector data",
};
type Case = [string, string, number];
type Rank = {
  pool: string;
  symbol: string;
  sector: string;
  date: string;
  trainingEnd: string;
  matured: string;
  rows: number;
  positive: string;
  negative: string;
  estimate: number;
  support: number;
  analogues: number;
  win: Case | null;
  loss: Case | null;
};
type Replay = {
  regime: string;
  market: number;
  cut: string;
  examples: Case[];
  items: [
    string,
    string,
    number,
    string,
    string,
    number,
    number,
    number,
    number,
  ][];
};
type Fold = [
  string,
  string,
  string,
  string,
  string,
  string,
  number,
  number,
  number,
  number,
  number,
  number,
  number,
  number,
  number,
  string,
];
type DataSet = {
  days: Record<string, string[]>;
  ranks: Rank[];
  folds: Fold[];
  models: ({ pool: string; model: string; start: string; end: string } & Record<
    string,
    number
  >)[];
  curves: { pool: string; model: string; points: [string, number, number][] }[];
  segments: {
    pool: string;
    model: string;
    dimension: string;
    group: string;
    n: number;
    win: number;
    mae: number;
    mean: number;
  }[];
};
const pct = (v: number) =>
    !Number.isFinite(v) ? "—" : (100 * v).toFixed(2) + "%",
  num = (v: number) => (v == null ? "—" : v.toLocaleString("en-US")),
  dec = (v: number) => (v == null ? "—" : v.toFixed(4));
const driver = (key: string) =>
  (
    ({
      m5: "5-session momentum",
      m20: "20-session momentum",
      rs: "3-session return",
      rs3: "3-session peer gap",
      support: "Transition × return",
      eff: "Trend efficiency",
      momentum: "Momentum rank",
      market: "Market trend",
      liquid: "Log turnover",
      sigma: "Volatility",
      tight: "3-session range",
      higher: "Higher low",
      risk5: "5-session risk",
      interaction: "Efficiency × impulse",
      gap: "Peer lead",
      retained: "Retained impulse",
    }) as Record<string, string>
  )[key] ?? key;
const past = (r: Case | null) =>
  r ? r[0] + " · " + r[1] + " · " + pct(r[2]) : "—";
function Stat({
  name,
  value,
  note,
}: {
  name: string;
  value: string;
  note: string;
}) {
  return (
    <div className="stat">
      <small>{name}</small>
      <b>{value}</b>
      <small>{note}</small>
    </div>
  );
}
type Value = string | number | null;
function Table({ titles, rows }: { titles: string[]; rows: Value[][] }) {
  const [sort, set] = useState(-1),
    [dir, sign] = useState(1);
  const val = (v: Value) =>
    typeof v === "string" && v.endsWith("%") ? parseFloat(v) : v;
  const ordered =
    sort < 0
      ? rows
      : [...rows].sort((a, b) => {
          const l = val(a[sort]),
            r = val(b[sort]);
          return l == null
            ? 1
            : r == null
              ? -1
              : dir *
                (typeof l === "number"
                  ? l - Number(r)
                  : l.localeCompare(String(r), undefined, { numeric: true }));
        });
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            {titles.map((t, i) => (
              <th key={t}>
                <button
                  onClick={() => {
                    sign(i === sort ? -dir : 1);
                    set(i);
                  }}
                >
                  {t}
                  {i === sort ? (
                    dir === 1 ? (
                      " ↑"
                    ) : (
                      " ↓"
                    )
                  ) : (
                    <ArrowUpDown size={10} />
                  )}
                </button>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {ordered.map((a, i) => (
            <tr key={i}>
              {a.map((v, j) => (
                <td
                  key={j}
                  className={
                    typeof v === "string" && v.endsWith("%")
                      ? parseFloat(v) < 0
                        ? "neg"
                        : "pos"
                      : ""
                  }
                >
                  {v ?? "—"}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
function Plot({
  x,
  y,
  z,
  title,
  select,
  format = pct,
}: {
  x: string[];
  y: number[];
  z: number[];
  title: string;
  select?: (i: number) => void;
  format?: (n: number) => string;
}) {
  const [hover, set] = useState(-1);
  const i = hover < 0 || hover >= x.length ? x.length - 1 : hover;
  const max = Math.max(...y, ...z),
    min = Math.min(...y, ...z),
    X = (j: number) => (j * 600) / (x.length - 1),
    Y = (v: number) => 130 - (120 * (v - min)) / (max - min || 1);
  const line = (values: number[]) =>
    values.map((v, j) => X(j) + "," + Y(v)).join(" ");
  return (
    <div className="trace">
      <div className="row">
        <b>{title}</b>
        <small>
          {x[i]}　<span className="pos">{format(y[i])}</span>　
          <span className="blue">{format(z[i])}</span>
        </small>
      </div>
      <svg
        viewBox="0 0 600 140"
        role="img"
        aria-label={title}
        preserveAspectRatio="none"
        onPointerMove={(e) => {
          const r = e.currentTarget.getBoundingClientRect();
          set(Math.round(((x.length - 1) * (e.clientX - r.left)) / r.width));
        }}
        onPointerLeave={() => set(-1)}
        onClick={() => select?.(i)}
      >
        {[10, 50, 90, 130].map((v) => (
          <path
            key={v}
            d={"M0 " + v + " H600"}
            stroke="#28394c"
            strokeDasharray="4 4"
          />
        ))}
        <polyline
          points={line(z)}
          stroke="#7fa4eb"
          fill="none"
          strokeWidth="1.7"
        />
        <polyline
          points={line(y)}
          stroke="#46d7b1"
          fill="none"
          strokeWidth="2.2"
        />
        <path d={"M" + X(i) + " 0v140"} stroke="#8796af" />
        <circle cx={X(i)} cy={Y(y[i])} r="4" fill="#46d7b1" />
      </svg>
      <div className="row">
        <small>{x[0]}</small>
        <small>
          {format(min)} to {format(max)}
        </small>
        <small>{x.at(-1)}</small>
      </div>
    </div>
  );
}
function Review({ d, pool }: { d: DataSet; pool: string }) {
  const models = d.models.filter((m) => m.pool === pool),
    [id, set] = useState("expanding"),
    m = models.find((v) => v.model === id)!;
  const [month, change] = useState(""),
    [cut, split] = useState("regime");
  const times = (k: string) =>
    d.curves.find((c) => c.pool === pool && c.model === k)!.points;
  const a = times(id),
    b = times("frozen"),
    folds = (k: string) => d.folds.filter((f) => f[0] === pool && f[1] === k);
  const f = folds(id),
    g = folds("frozen"),
    r = f.find((v) => v[2] === month) || f.at(-1)!,
    sector = pool.startsWith("sector");
  const segments = d.segments.filter((t) => t.pool === pool && t.model === id);
  return (
    <>
      <div className="row">
        <div className="row">
          <select
            aria-label="Learning method"
            value={id}
            onChange={(e) => set(e.target.value)}
          >
            {models.map((t) => (
              <option value={t.model} key={t.model}>
                {names[t.model]}
              </option>
            ))}
          </select>
          <small>
            Signals　{m.start} — {m.end}　·　{num(m.dates)} sessions
          </small>
        </div>
        <small>
          {sector
            ? "Gross sector baskets · illustrative only"
            : "Next open · 60 bp round trip · idle cash included"}
        </small>
      </div>
      <div className="stats">
        {[
          ["Portfolio return", pct(m.portfolio), num(m.trades) + " positions"],
          ["Max drawdown", pct(m.maxDD), pct(m.utilization) + " slots used"],
          ["Mean per slot", pct(m.slots), pct(m.win) + " positive outcomes"],
          ["Direction accuracy", pct(m.accuracy), "All resolved candidates"],
          ["Brier score", dec(m.brier), "Training prior　" + dec(m.baseBrier)],
        ].map(([name, value, note]) => (
          <Stat key={name} {...{ name, value, note }} />
        ))}
      </div>
      <section className="box">
        <div className="row">
          <h3>Capital over time</h3>
          <small>
            <span className="pos">● {names[id]}</span>　　{" "}
            <span className="blue">● Frozen</span>
          </small>
        </div>
        <div className="pair">
          {[1, 2].map((j) => (
            <Plot
              key={j}
              title={
                j === 1
                  ? "Month-end equity · start 1.00"
                  : "Worst drawdown by month"
              }
              x={a.map((p) => p[0])}
              y={a.map((p) => +p[j])}
              z={b.map((p) => +p[j])}
              format={j === 1 ? dec : pct}
            />
          ))}
        </div>
      </section>
      <section className="box">
        <h3>Learning policies on identical dates</h3>
        <Table
          titles={[
            "Method",
            "Mean / slot",
            "Win rate",
            "Accuracy",
            "Brier ↓",
            "Portfolio",
            "Max drawdown",
            "Sharpe",
            ...(sector ? [] : ["30 bp", "100 bp"]),
          ]}
          rows={models.map((t) => [
            names[t.model],
            pct(t.slots),
            pct(t.win),
            pct(t.accuracy),
            dec(t.brier),
            pct(t.portfolio),
            pct(t.maxDD),
            dec(t.sharpe),
            ...(sector ? [] : [pct(t.cost30), pct(t.cost100)]),
          ])}
        />
        <p>
          Returns are cumulative for portfolios and per holding period for
          slots. The momentum benchmark ranks candidates without probability
          estimates. No adaptive comparison passed the corrected 5% test.
        </p>
      </section>
      <section className="box">
        <div className="row">
          <h3>Monthly test history</h3>
          <select
            aria-label="Test month"
            value={r[2]}
            onChange={(e) => change(e.target.value)}
          >
            {f.map((v) => (
              <option key={v[2]}>{v[2]}</option>
            ))}
          </select>
        </div>
        {id !== "baseline" && (
          <>
            <p>
              Training signals　{r[3]} — {r[4]}　·　{num(r[6])}{" "}
              examples　·　Last fit　{r[5]}　·　Coefficient with largest
              magnitude　{driver(r[15])}
            </p>
            <div className="pair">
              {[8, 9].map((j) => (
                <Plot
                  key={j}
                  title={
                    j === 8
                      ? "Direction accuracy"
                      : "Brier score · lower is better"
                  }
                  x={f.map((v) => v[2])}
                  y={f.map((v) => +v[j])}
                  z={g.map((v) => +v[j])}
                  select={(i) => change(f[i][2])}
                  format={j === 8 ? pct : dec}
                />
              ))}
            </div>
            <Plot
              title="Training examples by test month"
              x={f.map((v) => v[2])}
              y={f.map((v) => v[6])}
              z={g.map((v) => v[6])}
              select={(i) => change(f[i][2])}
              format={num}
            />
          </>
        )}
        <p>
          {num(r[7])} candidates　·　Mean per slot {pct(r[10])}　·　{num(r[13])}{" "}
          nonpositive selections　·　{num(r[14])} touched 7% then finished
          nonpositive
        </p>
      </section>
      <section className="box">
        <div className="row">
          <h3>Selected signals by group</h3>
          <select
            aria-label="Group results"
            value={cut}
            onChange={(e) => split(e.target.value)}
          >
            {[...new Set(segments.map((s) => s.dimension))].map((k) => (
              <option key={k}>{k}</option>
            ))}
          </select>
        </div>
        <Table
          key={cut}
          titles={[
            "Group",
            "Selections",
            "Mean return",
            "Positive / selected",
            "Mean adverse move",
          ]}
          rows={segments
            .filter((s) => s.dimension === cut)
            .map((s) => [s.group, s.n, pct(s.mean), pct(s.win), pct(s.mae)])}
        />
        <p>
          Rising means positive average 20-session momentum. Unresolved paths
          count in selections but have no measured return.
        </p>
      </section>
    </>
  );
}
function ReplayPanel({ d, pool }: { d: DataSet; pool: string }) {
  const dates = d.days[pool],
    [i, set] = useState(Math.floor(dates.length * 0.75)),
    day = dates[i];
  const [data, load] = useState<Record<string, Replay>>({}),
    [error, fail] = useState(false),
    [show, reveal] = useState(false),
    [h, horizon] = useState(1);
  const year = day.slice(0, 4),
    v = data[day],
    hs = [3, 5, 10, 20];
  useEffect(() => {
    let active = true;
    fail(false);
    read(pool + year)
      .then((y) => {
        if (active) load(y);
      })
      .catch(() => {
        if (active) fail(true);
      });
    return () => {
      active = false;
    };
  }, [pool, year]);
  function move(n: number) {
    reveal(false);
    set(n);
  }
  return (
    <>
      <section className="box">
        <div className="row">
          <h3>Replay a trading session</h3>
          <div className="row">
            <button
              disabled={!i}
              aria-label="Earlier session"
              onClick={() => move(i - 1)}
            >
              <ChevronLeft />
            </button>
            <select
              aria-label="Trading session"
              value={i}
              onChange={(e) => move(+e.target.value)}
            >
              {dates.map((v, j) => (
                <option key={v} value={j}>
                  {v}
                </option>
              ))}
            </select>
            <button
              disabled={i === dates.length - 1}
              aria-label="Later session"
              onClick={() => move(i + 1)}
            >
              <ChevronRight />
            </button>
          </div>
        </div>
        <input
          type="range"
          aria-label="Timeline"
          min="0"
          max={dates.length - 1}
          value={i}
          onChange={(e) => move(+e.target.value)}
        />
        <div className="row">
          <small>{dates[0]}</small>
          <small>SF05.1 · Monthly expanding history</small>
          <small>{dates.at(-1)}</small>
        </div>
      </section>
      {v ? (
        <>
          <section className="box">
            <div className="row">
              <h3>At the close · {day}</h3>
              <small>
                Last training signal　{v.cut}　·　Market trend　{pct(v.market)}
                　·　{v.regime}
              </small>
            </div>
            <Table
              key={day + String(show)}
              titles={[
                "Rank",
                "Name",
                "Group",
                "Forecast",
                "Positive driver",
                "Negative driver",
                ...(show ? [hs[h] + " sessions"] : []),
              ]}
              rows={v.items.map((a, j) => [
                j + 1,
                a[0],
                a[1],
                pct(a[2]),
                driver(a[3]),
                driver(a[4]),
                ...(show ? [pct(a[h + 5] as number)] : []),
              ])}
            />
            <div className="row">
              <p>
                Forecast for {pool === "continuation" ? 20 : 5} sessions ·{" "}
                {pool === "sector" ? "gross basket" : "after 60 bp"} · Missing
                paths shown as —
              </p>
              <div className="row">
                <select
                  aria-label="Outcome horizon"
                  value={h}
                  onChange={(e) => {
                    horizon(+e.target.value);
                    reveal(false);
                  }}
                >
                  {hs.map((n, j) => (
                    <option value={j} key={n}>
                      {n} sessions
                    </option>
                  ))}
                </select>
                <button className="accent" onClick={() => reveal(!show)}>
                  <Eye />
                  {show ? "Hide outcomes" : "Reveal outcomes"}
                </button>
              </div>
            </div>
          </section>
          <section className="box">
            <h3>Prior cases for {v.items[0][0]}</h3>
            <div className="row">
              {v.examples.map((r) => (
                <b key={r[1]}>{past(r)}</b>
              ))}
            </div>
            <p>
              These comparisons use only outcomes available by the training
              cutoff. They illustrate similarities after the forecast was
              recorded and do not influence it.
            </p>
          </section>
        </>
      ) : (
        <p>
          {error ? "Session archive unavailable" : "Opening session archive…"}
        </p>
      )}
    </>
  );
}
function Snapshot({ d, pool }: { d: DataSet; pool: string }) {
  const rows = d.ranks.filter((v) => v.pool === pool),
    r = rows[0];
  return (
    <section className="box">
      <div className="row">
        <h3>Expanding refit · {r.date}</h3>
        <span className="stamp">Experimental · no production signals</span>
      </div>
      <p>
        {num(r.rows)} examples through {r.trainingEnd} · Outcomes through{" "}
        {r.matured} · Includes all qualifying groups in the snapshot
      </p>
      <Table
        titles={[
          "Name",
          "Sector",
          "Estimate",
          "Positive driver",
          "Negative driver",
          "Positive cases",
          "Prior gain",
          "Prior loss",
        ]}
        rows={rows.map((a) => [
          a.symbol,
          a.sector,
          pct(a.estimate),
          driver(a.positive),
          driver(a.negative),
          a.support + " / " + a.analogues,
          past(a.win),
          past(a.loss),
        ])}
      />
      <p>
        Drivers show contributions relative to the training mean. These return
        estimates are uncertain. Nearby historical cases are descriptive and can
        overlap. Sector coverage ends in October. The separate December stock
        check has incomplete action coverage.
      </p>
    </section>
  );
}
export default function LearningLab() {
  const [d, load] = useState<DataSet>(),
    [error, fail] = useState(false),
    [pool, set] = useState("continuation"),
    [tab, go] = useState(0);
  useEffect(() => {
    read("summary")
      .then(load)
      .catch(() => fail(true));
  }, []);
  if (!d)
    return (
      <p>
        {error ? "Research summary unavailable" : "Opening historical results…"}
      </p>
    );
  return (
    <div className="sf4 learn">
      <div className="row">
        <div>
          <div className="tag">
            NORTH FLOW　 /　 SF05.1　 /　 HISTORICAL SIMULATION
          </div>
          <h1>Historical Learning Lab</h1>
        </div>
        <span className="stamp">
          Research only　·　Archive through 30 Oct 2026
        </span>
      </div>
      <div className="row modes">
        {[Activity, History, ScanLine].map((Icon, i) => (
          <button
            key={i}
            className={tab === i ? "active" : ""}
            onClick={() => {
              if (i && !d.days[pool]) set("continuation");
              go(i);
            }}
          >
            <Icon />
            {["Walk-forward results", "Market replay", "Research rankings"][i]}
          </button>
        ))}
        <select
          aria-label="Research universe"
          value={pool}
          onChange={(e) => set(e.target.value)}
        >
          {Object.entries(pools)
            .filter(([k]) => !tab || d.days[k])
            .map(([k, v]) => (
              <option key={k} value={k}>
                {v}
              </option>
            ))}
        </select>
      </div>
      {tab === 0 ? (
        <Review key={pool} {...{ pool, d }} />
      ) : tab === 1 ? (
        <ReplayPanel key={pool} {...{ pool, d }} />
      ) : (
        <Snapshot key={pool} {...{ pool, d }} />
      )}
      <p>
        <BookOpen size={13} />
        　Each simulation learns from completed outcomes after a two-session
        embargo. Historical development periods overlap earlier research.
        Production v3.2 remains separate.
      </p>
    </div>
  );
}
