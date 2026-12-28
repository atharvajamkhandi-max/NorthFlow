import { Builder } from "./Builder";
import { type Plan } from "./signals";
import { Controls, defaults, Mark, SectorIcon } from "./Display";
import {
  LayoutGrid,
  Table2,
  Maximize2,
  TrendingUp,
  TrendingDown,
  Sparkles,
  Radio,
} from "lucide-react";
import { Tomorrow, type Candidate } from "./Tomorrow";
import { lazy, Suspense } from "react";
const Advanced = lazy(() =>
  import("./Advanced").then((m) => ({ default: m.Advanced })),
);
import { currentSessions } from "./snapshot";
import { Mood } from "./Mood";
import { Intra } from "./Intra";
import { sessions, replay, asset, market, revision } from "./snapshot";
import { Rules, empty, matches } from "./Rules";
import { Research } from "./Research";
import { createRoot } from "react-dom/client";
import { useState, useEffect } from "react";
import {
  ArrowUpRight,
  Star,
  Search,
  ChartCandlestick,
  ListFilter,
  Layers,
  ExternalLink,
  Activity,
} from "lucide-react";
import { Chart } from "./Chart";
import "./style.css";
type Horizon = "Daily" | "Weekly" | "Monthly" | "Long term";
type Stock = Partial<Record<Horizon, number>> & {
  swing?: string[] | null;
  week: number | null;
  volume: number | null;
  ema20: number | null;
  ema50: number | null;
  rs_20d: number | null;
  quarter_return: number | null;
  distance9: number | null;
  distance20: number | null;
  distance21: number | null;
  distance50: number | null;
  distance100: number | null;
  distance200: number | null;
  shares: number | null;
  avg_cr: number | null;
  efficiency: number | null;
  breadth: number | null;
  leadership_score: number | null;
  symbol: string;
  company_name: string;
  industry: string;
  macro_sector: string;
  close: number | null;
  change: number | null;
  month: number | null;
  rsi14: number | null;
  volume_ratio: number | null;
  cap: number | null;
  delivery: number | null;
  listed: string | null;
  sessions?: number;
  ipo?: string | null;
  pattern: string | null;
  reason: string | null;
  rank_score: number | null;
  eligible: boolean | null;
  state: string | null;
  breakout: number;
  file: string | null;
};
type Market = {
  tomorrow?: Candidate[] | null;
  day: string;
  indices: {
    index_name: string;
    close: number;
    date: string;
    change: number;
  }[];
  rows: Stock[];
  caps: number;
};
const classic = "https://northflow-5p7zm7jbappk2vnhq9wm7yg.streamlit.app/";
const fmt = (v: number | null) =>
  v == null ? "—" : v.toLocaleString("en-IN", { maximumFractionDigits: 2 });
function Move({ v }: { v: number | null }) {
  return (
    <span className={v == null ? "" : v >= 0 ? "green" : "red"}>
      {v == null ? "—" : (v > 0 ? "+" : "") + v.toFixed(2) + "%"}
    </span>
  );
}
const Lab =
  import.meta.env.MODE === "sf04" || import.meta.env.MODE === "sf05"
    ? lazy(() => import("./PatternLab"))
    : null;
const Learning =
  import.meta.env.MODE === "sf05" ? lazy(() => import("./LearningLab")) : null;
const tabs = [
    "Stock desk",
    "Screener",
    "Sectors",
    "Watchlist",
    "Research",
    "Intra",
    "Setups & entries",
    "Market mood",
    "Recent IPOs",
    ...(Lab ? ["Pattern lab"] : []),
    ...(Learning ? ["Learning lab"] : []),
  ],
  icons = [
    ChartCandlestick,
    ListFilter,
    Layers,
    Star,
    Activity,
    ChartCandlestick,
    ListFilter,
    Activity,
    Sparkles,
    Activity,
    TrendingUp,
  ];
const key = "northflow.watchlists.v1";
type List = {
  name: string;
  items: { symbol: string; direction: string; level: number | null }[];
};
function lists(): List[] {
  return JSON.parse(
    localStorage.getItem(key) || '[{"name":"My watchlist","items":[]}]',
  );
}
function saved() {
  try {
    return lists()[0].items.map((i) => i.symbol);
  } catch {
    return [];
  }
}
function App({ market: m }: { market: Market }) {
  const [advanced, terminal] = useState(false);
  const [age, setAge] = useState(365);
  const [layout, view] = useState(2),
    [settings, configure] = useState(defaults);
  const [custom, filterBy] = useState<Set<string> | null>(null),
    [stage, qualify] = useState("All");
  const [deskList, focusList] = useState<Stock[] | null>(null);
  const [intra, seed] = useState("");
  function apply(hits: Set<string> | null, spec?: Plan) {
    filterBy(hits);
    pick("");
    if (!spec) return;
    const terms = spec.groups.flatMap((g) =>
      g.rules.flatMap((r) => [r.a, r.b]),
    );
    const tf =
      terms.find((t) =>
        ["EMA", "SMA", "RSI", "MACD", "Signal", "Histogram"].includes(t.field),
      )?.tf || terms[0].tf;
    const ns = (name: string) => [
      ...new Set(
        terms.filter((t) => t.tf === tf && t.field === name).map((t) => t.n),
      ),
    ];
    const mac = terms.find(
      (t) => t.tf === tf && ["MACD", "Signal", "Histogram"].includes(t.field),
    );
    configure({
      ...defaults,
      tf,
      ema: ns("EMA").join(","),
      sma: ns("SMA").join(","),
      rsi: ns("RSI")[0] || 0,
      macd: !!mac,
      fast: mac?.n || 12,
      slow: mac?.slow || 26,
      signal: mac?.signal || 9,
    });
  }
  const [page, nav] = useState(7),
    [query, search] = useState(""),
    [sector, group] = useState(""),
    [pattern, setup] = useState(""),
    [cap, min] = useState(0),
    [tag, scan] = useState("All"),
    [sort, rank] = useState<"rank_score" | "change" | "volume_ratio" | "month">(
      "rank_score",
    );
  const [symbol, pick] = useState(""),
    [status, region] = useState(""),
    [err, warn] = useState("");
  const [stars, save] = useState<string[]>(saved);
  const [manage, editor] = useState(false),
    [more, expand] = useState(false);
  useEffect(() => {
    const refresh = () => save(saved());
    window.addEventListener("storage", refresh);
    return () => window.removeEventListener("storage", refresh);
  }, []);
  useEffect(() => {
    if (replay) return;
    const timer = setInterval(async () => {
      if (document.hidden) return;
      try {
        const dates = await currentSessions();
        const day = Object.keys(dates).sort().pop()!;
        if (day > m.day) region("Update available");
      } catch {}
    }, 300000);
    fetch("/api/status")
      .then((r) => r.json())
      .then((d) => region(d.day > m.day ? "Update available" : d.region))
      .catch(() => {});
    return () => clearInterval(timer);
  }, []);
  function star(s: string) {
    const v = stars.includes(s) ? stars.filter((x) => x !== s) : [...stars, s];
    try {
      const all = lists();
      all[0].items = v.map(
        (symbol) =>
          all[0].items.find((i) => i.symbol === symbol) ?? {
            symbol,
            direction: "",
            level: null,
          },
      );
      localStorage.setItem(key, JSON.stringify(all));
      save(v);
      warn("");
    } catch {
      warn("Browser storage unavailable");
    }
  }
  const sectors = [
    ...new Set(m.rows.map((s) => s.macro_sector).filter(Boolean)),
  ].sort();
  const labels = (s: Stock) => [
    ...(s.pattern?.split(" + ") || []),
    ...(s.swing || []),
    ...(s.ipo ? ["IPO / " + s.ipo] : []),
  ];
  const patterns = [...new Set(m.rows.flatMap(labels).filter(Boolean))].sort();
  const [rules, setRules] = useState(empty);
  const [industry, setIndustry] = useState("");
  const [horizon, choose] = useState<Horizon>("Monthly"),
    [audit, inspect] = useState(false);
  const pool = (
    page === 6
      ? m.rows
          .filter(
            (s) =>
              audit || s.reason === "Qualified" || !!s.swing?.length || !!s.ipo,
          )
          .map((s) => ({ ...s, rank_score: s[horizon] ?? s.rank_score }))
      : page === 0 && deskList
        ? deskList
        : m.rows
  )
    .filter(
      (s) =>
        page !== 8 ||
        !!(
          s.listed &&
          s.listed <= m.day &&
          Date.parse(m.day) - Date.parse(s.listed) <= age * 86400000
        ),
    )
    .filter(
      (s) =>
        (page !== 1 ||
          (matches(s, rules) && (!custom || custom.has(s.symbol)))) &&
        (!industry || s.industry === industry) &&
        (page !== 3 || stars.includes(s.symbol)) &&
        (!sector || s.macro_sector === sector) &&
        (!cap || (s.cap != null && s.cap >= cap)) &&
        (s.symbol + " " + s.company_name + " " + s.industry)
          .toLowerCase()
          .includes(query.trim().toLowerCase()) &&
        (tag === "All" ||
          (tag === "Setups" && s.reason === "Qualified") ||
          (tag === "Breakouts" && s.breakout) ||
          (tag === "Volume 2×" && (s.volume_ratio ?? 0) >= 2) ||
          (tag === "Recent IPOs" &&
            s.listed &&
            s.listed <= m.day &&
            Date.parse(m.day) - Date.parse(s.listed) <= 365 * 86400000)),
    )
    .sort((a, b) =>
      page === 0 && deskList
        ? 0
        : (b[sort] ?? -Infinity) - (a[sort] ?? -Infinity) ||
          a.symbol.localeCompare(b.symbol),
    );
  const stages = ["All", "Qualified", "Reclaim", "Forming", "Swing", "IPO"];
  const stageMatch = (s: Stock, t: string) =>
    t === "All" ||
    s.state === t ||
    s.reason === t ||
    (t === "Swing" && !!s.swing?.length) ||
    (t === "IPO" && !!s.ipo);
  const base = pool.filter((s) => stageMatch(s, stage));
  const counts = new Map<string, number>();
  for (const s of base)
    for (const label of new Set(labels(s)))
      if (label) counts.set(label, (counts.get(label) || 0) + 1);
  const rows = base.filter((s) => !pattern || labels(s).includes(pattern));
  if ((page === 8 || tag === "Recent IPOs") && sort === "rank_score")
    rows.sort((a, b) => (b.listed || "").localeCompare(a.listed || ""));
  const [limit, showMore] = useState(80);
  useEffect(() => showMore(80), [query, sector, pattern, cap, sort, tag, page]);
  const active = rows.find((x) => x.symbol === symbol) || rows[0];
  const index = active ? rows.indexOf(active) : 0;
  const size = Math.max(1, layout) * 2,
    first = Math.floor(index / size) * size;
  useEffect(() => {
    if (![0, 1, 3, 6, 8].includes(page) || (page === 3 && manage)) return;
    function keys(e: KeyboardEvent) {
      if (
        !rows.length ||
        e.altKey ||
        e.metaKey ||
        e.ctrlKey ||
        e.shiftKey ||
        (e.target as HTMLElement)?.closest(
          "input,textarea,select,[contenteditable=true],.plot",
        )
      )
        return;
      const step = page !== 0 && layout ? layout : 1;
      const delta = (
        {
          ArrowDown: step,
          ArrowUp: -step,
          ArrowLeft: -1,
          ArrowRight: 1,
        } as Record<string, number>
      )[e.key];
      if (!delta) return;
      e.preventDefault();
      const next = Math.max(0, Math.min(rows.length - 1, index + delta));
      pick(rows[next].symbol);
      showMore((n) => Math.max(n, next + 1));
      requestAnimationFrame(() =>
        document
          .querySelector(
            ".workspace aside .selected,.gridcard.active,.table tr.active",
          )
          ?.scrollIntoView({ block: "nearest" }),
      );
    }
    window.addEventListener("keydown", keys);
    return () => window.removeEventListener("keydown", keys);
  });
  const rising = m.rows.filter((x) => (x.change ?? 0) > 0).length,
    falling = m.rows.filter((x) => (x.change ?? 0) < 0).length;
  function reset() {
    setAge(365);
    setRules(empty);
    filterBy(null);
    qualify("All");
    focusList(null);
    pick("");
    setIndustry("");
    search("");
    group("");
    setup("");
    min(0);
    scan("All");
  }
  function open(s: Stock, advancedMode = false) {
    if (page !== 0) {
      reset();
      focusList(rows);
    }
    terminal(advancedMode);
    pick(s.symbol);
    nav(0);
    window.scrollTo(0, 0);
  }
  function pin(s: Stock) {
    return (
      <button
        aria-label={"Watch " + s.symbol}
        aria-pressed={stars.includes(s.symbol)}
        onClick={() => star(s.symbol)}
      >
        <Star size={16} fill={stars.includes(s.symbol) ? "#ffbd52" : "none"} />
      </button>
    );
  }
  return (
    <>
      <header>
        <strong>
          <ArrowUpRight /> North Flow <small>2.0</small>
        </strong>
        <nav>
          {tabs.map((t, i) => {
            const Icon = icons[i];
            return (
              <button
                key={t}
                className={page === i ? "on" : ""}
                onClick={() => {
                  if (page !== i || deskList) {
                    reset();
                    inspect(false);
                    rank("rank_score");
                  }
                  setIndustry("");
                  seed("");
                  terminal(false);
                  nav(i);
                }}
              >
                <Icon size={16} />
                {t}
              </button>
            );
          })}
        </nav>
        <a href={classic} target="_blank" rel="noopener">
          Classic <ExternalLink size={14} />
        </a>
      </header>
      {page < 9 && (
        <div className="ticker">
          {m.indices.map((i) => (
            <div key={i.index_name}>
              {i.index_name} <b>{fmt(i.close)}</b> <Move v={i.change} />
              {i.date !== m.day && " " + i.date}
            </div>
          ))}
        </div>
      )}
      <main>
        {page < 9 && (
          <div className="title">
            <h1>{tabs[page]}</h1>
            <span>
              {replay ? "Replay" : revision ? "Daily feed" : "Backup snapshot"}{" "}
              - NSE close · {m.day}
            </span>
            <select
              aria-label="Market session"
              value={replay || ""}
              onChange={(e) =>
                location.assign(
                  e.target.value ? "/?session=" + e.target.value : "/",
                )
              }
            >
              <option value="">Latest session</option>
              {Object.keys(sessions)
                .sort()
                .reverse()
                .map((d) => (
                  <option key={d}>{d}</option>
                ))}
            </select>
            <div className="breadth">
              <Activity size={16} />
              <span className="green">↑ {rising}</span>
              <span className="red">↓ {falling}</span>
            </div>
          </div>
        )}
        {status === "Update available" && (
          <button onClick={() => location.reload()}>
            New session available · Refresh
          </button>
        )}
        {err && <p>{err}</p>}
        {page === 3 && (
          <div className="tools">
            <button
              className={!manage ? "on" : ""}
              onClick={() => editor(false)}
            >
              Starred
            </button>
            <button className={manage ? "on" : ""} onClick={() => editor(true)}>
              Lists & alerts
            </button>
            <small>
              Stars update your first list. Alerts compare the published close
              when opened.
            </small>
          </div>
        )}
        {industry && page < 2 && (
          <button onClick={() => setIndustry("")}>{industry} ×</button>
        )}{" "}
        {page === 10 && Learning ? (
          <Suspense fallback={<p>Loading learning history…</p>}>
            <Learning />
          </Suspense>
        ) : page === 9 && Lab ? (
          <Suspense fallback={<p>Loading research…</p>}>
            <Lab />
          </Suspense>
        ) : page === 7 ? (
          <>
            <div className="moodstats">
              <div>
                <TrendingUp />
                Advancing<strong>{rising.toLocaleString()}</strong>
                <progress value={rising} max={rising + falling || 1} />
              </div>
              <div>
                <TrendingDown />
                Declining<strong>{falling.toLocaleString()}</strong>
                <progress value={falling} max={rising + falling || 1} />
              </div>
              <button
                onClick={() => {
                  reset();
                  scan("Breakouts");
                  nav(1);
                }}
              >
                <Radio />
                20D breakouts
                <strong>{m.rows.filter((s) => s.breakout).length}</strong>
                <small>Explore charts →</small>
              </button>
              <button
                onClick={() => {
                  reset();
                  setAge(365);
                  nav(8);
                }}
              >
                <Sparkles />
                New listings · ≤ 5 bars
                <strong>
                  {
                    m.rows.filter((s) => s.ipo && (s.sessions ?? 99) <= 5)
                      .length
                  }
                </strong>
                <small>Browse recent IPOs →</small>
              </button>
            </div>
            <Mood
              alerts={() => {
                reset();
                editor(true);
                nav(3);
              }}
            />
          </>
        ) : page === 5 ? (
          <Intra initial={intra} />
        ) : page === 4 ? (
          <Research
            day={m.day}
            stock={(name) => {
              reset();
              pick(name);
              nav(0);
              window.scrollTo(0, 0);
            }}
            industry={(name) => {
              reset();
              setIndustry(name);
              nav(1);
              window.scrollTo(0, 0);
            }}
          />
        ) : page === 3 && manage && replay ? (
          <a href="/">Return to latest session for closing alerts</a>
        ) : page === 3 && manage ? (
          <iframe
            title="Lists and alerts"
            src={asset("lists.html")}
            style={{ width: "100%", height: 760, border: 0 }}
          />
        ) : page === 2 ? (
          <div className="sectors">
            {sectors.map((n) => {
              const members = m.rows.filter((s) => s.macro_sector === n),
                valid = members.filter((s) => s.change != null);
              const up = valid.filter((s) => s.change! > 0).length;
              return (
                <button
                  key={n}
                  onClick={() => {
                    group(n);
                    nav(1);
                  }}
                >
                  <b>
                    <SectorIcon name={n} /> {n}
                  </b>
                  <Move
                    v={
                      valid.length
                        ? valid.reduce((v, x) => v + x.change!, 0) /
                          valid.length
                        : null
                    }
                  />
                  <progress value={up} max={valid.length || 1} />
                  <small>
                    {up} rising · {valid.length} priced · {members.length}{" "}
                    stocks
                  </small>
                </button>
              );
            })}
          </div>
        ) : (
          <>
            {page === 6 && (
              <>
                <div className="tools">
                  {(
                    ["Daily", "Weekly", "Monthly", "Long term"] as Horizon[]
                  ).map((h) => (
                    <button
                      key={h}
                      className={h === horizon ? "on" : ""}
                      onClick={() => {
                        choose(h);
                        rank("rank_score");
                      }}
                    >
                      {h}
                    </button>
                  ))}
                  <button
                    className={audit ? "on" : ""}
                    onClick={() => {
                      reset();
                      inspect(!audit);
                    }}
                  >
                    {audit ? "Show setup candidates" : "Check any stock"}
                  </button>
                </div>
                <small>
                  {m.rows.some((s) => s[horizon] != null)
                    ? "Ranked by horizon"
                    : "Archive · original scores only"}{" "}
                  · Qualified uses the liquidity gate. Swing and IPO
                  observations are shown separately.
                </small>
              </>
            )}
            {page === 8 && (
              <div className="tools">
                {[7, 30, 90, 365].map((n) => (
                  <button
                    key={n}
                    className={age === n ? "on" : ""}
                    onClick={() => {
                      setAge(n);
                      pick("");
                    }}
                  >
                    Last {n} days
                  </button>
                ))}
                <small>
                  NSE listing dates include transfers · Newest first · Listing
                  range uses actual post-listing bars
                </small>
              </div>
            )}
            {page === 1 && (
              <>
                <Builder day={m.day} apply={apply} />
                <Rules scan={rules} set={setRules} />
              </>
            )}
            {page === 0 && deskList && (
              <button onClick={reset}>
                Filtered list · {deskList.length} ×
              </button>
            )}
            <div className={"filters " + (more ? "expanded" : "")}>
              <label>
                <Search size={16} />
                <input
                  aria-label="Search"
                  placeholder="Symbol, company or industry"
                  value={query}
                  onChange={(e) => {
                    focusList(null);
                    search(e.target.value);
                  }}
                />
              </label>
              <button className="mobile" onClick={() => expand(!more)}>
                {more ? "Hide" : "Filters"}{" "}
                {[sector, pattern, cap].filter(Boolean).length || ""}
              </button>
              <select
                aria-label="Sector"
                value={sector}
                onChange={(e) => group(e.target.value)}
              >
                <option value="">All sectors</option>
                {sectors.map((n) => (
                  <option key={n}>{n}</option>
                ))}
              </select>
              <select
                aria-label="Setup"
                value={pattern}
                onChange={(e) => setup(e.target.value)}
              >
                <option value="">All patterns</option>
                {patterns.map((n) => (
                  <option key={n}>{n}</option>
                ))}
              </select>
              <select
                aria-label="Market cap"
                value={cap}
                onChange={(e) => min(+e.target.value)}
              >
                {[0, 500, 1000, 5000, 10000, 50000, 100000].map((n) => (
                  <option key={n} value={n}>
                    {n ? "≥ ₹" + fmt(n) + " Cr" : "All market caps"}
                  </option>
                ))}
              </select>
              <button onClick={reset}>Reset</button>
            </div>
            <div className="tools">
              {["All", "Setups", "Breakouts", "Volume 2×", "Recent IPOs"].map(
                (t) => (
                  <button
                    key={t}
                    className={tag === t ? "on" : ""}
                    onClick={() => {
                      scan(t);
                      setup("");
                      qualify("All");
                      pick("");
                      focusList(null);
                    }}
                  >
                    {t}
                  </button>
                ),
              )}
              <select
                aria-label="Sort"
                value={sort}
                onChange={(e) => rank(e.target.value as typeof sort)}
              >
                <option value="rank_score">Setup score</option>
                <option value="change">1D return</option>
                <option value="month">20D return</option>
                <option value="volume_ratio">Volume ratio</option>
              </select>
              <small>{rows.length} matches</small>
              <button
                disabled={!rows.length}
                onClick={() => {
                  const fields = Object.keys(rows[0]) as (keyof Stock)[];
                  const cell = (v: unknown) => {
                    let x = String(v ?? "");
                    if (typeof v === "string" && /^[=+@-]/.test(x)) x = "'" + x;
                    return '"' + x.replaceAll('"', '""') + '"';
                  };
                  const csv = [
                    fields.join(","),
                    ...rows.map((r) => fields.map((k) => cell(r[k])).join(",")),
                  ].join("\r\n");
                  const a = document.createElement("a");
                  a.href = URL.createObjectURL(
                    new Blob([csv], { type: "text/csv" }),
                  );
                  a.download = "northflow-" + m.day + ".csv";
                  a.click();
                  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
                }}
              >
                Export CSV
              </button>
            </div>
            {(page === 1 || page === 6 || page === 8) && (
              <>
                <div className="tools">
                  {stages.map((t) => (
                    <button
                      key={t}
                      className={stage === t ? "on" : ""}
                      onClick={() => {
                        qualify(t);
                        setup("");
                        pick("");
                      }}
                    >
                      {t} · {pool.filter((s) => stageMatch(s, t)).length}
                    </button>
                  ))}
                </div>
                <div className="chips">
                  <button
                    className={!pattern ? "on" : ""}
                    onClick={() => {
                      setup("");
                      pick("");
                    }}
                  >
                    All patterns · {base.length}
                  </button>
                  {[
                    ...new Set([
                      ...(page === 8
                        ? []
                        : [
                            "Base-to-Boost",
                            "Coil Release",
                            "Daily / Hidden divergence",
                          ]),
                      ...counts.keys(),
                      ...(pattern ? [pattern] : []),
                    ]),
                  ].map((p) => (
                    <button
                      key={p}
                      className={pattern === p ? "on" : ""}
                      onClick={() => {
                        setup(pattern === p ? "" : p);
                        pick("");
                      }}
                    >
                      {p} <b>{counts.get(p) || 0}</b>
                    </button>
                  ))}
                </div>
              </>
            )}
            {page !== 0 && (
              <div className="tools">
                {[2, 3, 0].map((n) => (
                  <button
                    key={n}
                    className={layout === n ? "on" : ""}
                    onClick={() => view(n)}
                  >
                    {n ? <LayoutGrid size={15} /> : <Table2 size={15} />}
                    {n ? n + " columns" : "Table"}
                  </button>
                ))}
                <small>{rows.length} matches · ← → adjacent · ↑ ↓ row</small>
              </div>
            )}
            {cap > 0 && (
              <small>
                Market cap available for {m.caps} of {m.rows.length}. Unknown
                values excluded.
              </small>
            )}
            {tag === "Recent IPOs" && (
              <small>
                Last 365 calendar days by NSE listing date, including transfers.
              </small>
            )}
            {page === 0 && (
              <Tomorrow
                data={m.tomorrow}
                rows={rows}
                day={m.day}
                open={open}
                pin={pin}
              />
            )}
            {!active ? (
              <p>
                {page === 3 && !stars.length
                  ? "Select the star beside a stock to save it in this browser."
                  : "No matches. Try resetting your filters."}
              </p>
            ) : page === 0 ? (
              <>
                <div className="tools">
                  <button
                    className={!advanced ? "on" : ""}
                    onClick={() => terminal(false)}
                  >
                    Quick chart
                  </button>
                  <button
                    className={advanced ? "on" : ""}
                    onClick={() => terminal(true)}
                  >
                    Advanced terminal
                  </button>
                </div>
                <div className="tools">
                  <button
                    onClick={() => {
                      seed(active.symbol);
                      nav(5);
                    }}
                  >
                    Intraday · {active.symbol}
                  </button>
                  <small>
                    {index + 1} / {rows.length} · ↑ ↓ or ← → to change stock{" "}
                    {active.listed && " · Listed " + active.listed}{" "}
                    {active.sessions && " · " + active.sessions + " bars"}{" "}
                    {active.ipo}
                  </small>
                </div>
                {advanced ? (
                  <Suspense fallback={<p>Loading studies…</p>}>
                    <Advanced rows={rows} day={m.day} symbol={active.symbol} />
                  </Suspense>
                ) : (
                  <div className="workspace">
                    <section>
                      <div className="quote">
                        <div>
                          <strong>
                            <Mark key={active.symbol} symbol={active.symbol} />{" "}
                            {active.symbol} {pin(active)}
                          </strong>
                          <small>
                            {active.company_name} · {active.industry}
                          </small>
                        </div>
                        <div>
                          <b>₹{fmt(active.close)}</b>
                          <Move v={active.change} />
                        </div>
                      </div>
                      <Chart day={m.day} file={active.file} />
                      <div className="metrics">
                        {[
                          ["RSI 14", fmt(active.rsi14)],
                          [
                            "Relative volume",
                            active.volume_ratio == null
                              ? "—"
                              : fmt(active.volume_ratio) + "×",
                          ],
                          ["Delivery %", fmt(active.delivery)],
                          ["Market cap · Cr", fmt(active.cap)],
                        ].map(([l, v]) => (
                          <div key={l}>
                            <small>{l}</small>
                            {v}
                          </div>
                        ))}
                      </div>
                      <p>
                        {active.pattern || "No pattern recorded"} ·{" "}
                        {active.state || active.reason || "Unrated"}
                      </p>
                    </section>
                    <aside>
                      <div className="listhead">
                        SYMBOL <span>1D CHANGE</span>
                      </div>
                      {rows.slice(0, limit).map((s) => (
                        <button
                          key={s.symbol}
                          className={
                            active.symbol === s.symbol ? "selected" : ""
                          }
                          onClick={() => pick(s.symbol)}
                        >
                          <div>
                            <b>
                              <Mark symbol={s.symbol} /> {s.symbol}
                            </b>
                            <small>{s.company_name}</small>
                          </div>
                          <div>
                            {fmt(s.close)}
                            <Move v={s.change} />
                          </div>
                        </button>
                      ))}
                      {rows.length > limit && (
                        <button onClick={() => showMore(limit + 100)}>
                          Show more
                        </button>
                      )}
                    </aside>
                  </div>
                )}
              </>
            ) : layout ? (
              <>
                <Controls value={settings} set={configure} />
                <div className="tools">
                  <button
                    disabled={!first}
                    onClick={() => pick(rows[first - size].symbol)}
                  >
                    ← Previous
                  </button>
                  {first + 1}–{Math.min(first + size, rows.length)} of{" "}
                  {rows.length}
                  <button
                    disabled={first + size >= rows.length}
                    onClick={() => pick(rows[first + size].symbol)}
                  >
                    Next →
                  </button>
                </div>
                <div className={"chartgrid cols" + layout}>
                  {rows.slice(first, first + size).map((s) => (
                    <article
                      key={s.symbol}
                      className={"gridcard " + (s === active ? "active" : "")}
                      onClick={() => pick(s.symbol)}
                    >
                      <div className="quote">
                        <button title={s.company_name} onClick={() => open(s)}>
                          <Mark symbol={s.symbol} />
                          <b>{s.symbol}</b>
                        </button>
                        <span>
                          ₹{fmt(s.close)} <Move v={s.change} />
                        </span>
                        {pin(s)}
                      </div>
                      <small>
                        {s.company_name} · {s.industry}{" "}
                        {s.listed && " · Listed " + s.listed}{" "}
                        {s.sessions != null && " · " + s.sessions + " bars"}{" "}
                        {s.close == null && " · Historical only"}
                      </small>
                      {s.file ? (
                        <Chart settings={settings} file={s.file} day={m.day} />
                      ) : (
                        <p>No chart available</p>
                      )}
                      <div className="tools">
                        <span>
                          {labels(s).join(" · ") || s.reason || "Unrated"}{" "}
                          {s.state}
                        </span>
                        <button onClick={() => open(s, true)}>
                          <Maximize2 size={14} />
                          Advanced
                        </button>
                        <button
                          onClick={() => {
                            seed(s.symbol);
                            nav(5);
                          }}
                        >
                          Intra
                        </button>
                      </div>
                    </article>
                  ))}
                </div>
              </>
            ) : (
              <section className="table">
                <table>
                  <thead>
                    <tr>
                      {[
                        "",
                        "Stock",
                        "Close ₹",
                        "1D",
                        "20D",
                        "RSI 14",
                        "Vol ×",
                        "Cap ₹ Cr",
                        "Setup",
                        "Score",
                        ...(page === 6
                          ? [
                              "Stage",
                              "Reason",
                              "Industry",
                              "Avg ₹ Cr",
                              "Avg shares",
                              "Efficiency",
                              "Breadth",
                              "Leadership",
                            ]
                          : []),
                      ].map((t) => (
                        <th key={t}>{t}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {rows.slice(0, limit).map((s) => (
                      <tr
                        className={s === active ? "active" : ""}
                        key={s.symbol}
                      >
                        <td>{pin(s)}</td>
                        <td>
                          <button onClick={() => open(s)}>
                            <Mark symbol={s.symbol} />
                            {s.symbol}
                          </button>
                        </td>
                        <td>{fmt(s.close)}</td>
                        <td>
                          <Move v={s.change} />
                        </td>
                        <td>
                          <Move v={s.month} />
                        </td>
                        <td>{fmt(s.rsi14)}</td>
                        <td>{fmt(s.volume_ratio)}</td>
                        <td>{fmt(s.cap)}</td>
                        <td>{labels(s).join(" + ") || "—"}</td>
                        <td>{fmt(s.rank_score)}</td>
                        {page === 6 && (
                          <>
                            <td>{s.state}</td>
                            <td>{s.reason}</td>
                            <td>{s.industry}</td>
                            {[
                              s.avg_cr,
                              s.shares,
                              s.efficiency,
                              s.breadth,
                              s.leadership_score,
                            ].map((n, i) => (
                              <td key={i}>{fmt(n)}</td>
                            ))}
                          </>
                        )}
                      </tr>
                    ))}
                  </tbody>
                </table>
                {rows.length > limit && (
                  <button onClick={() => showMore(limit + 100)}>
                    Show more
                  </button>
                )}
              </section>
            )}
          </>
        )}
        <footer>
          Preview · {status} · End-of-day snapshot ·{" "}
          <a href={classic}>Open Classic for all tools and alerts</a> ·{" "}
          <a href="https://www.tradingview.com/">
            TradingView Lightweight Charts™
          </a>
        </footer>
      </main>
    </>
  );
}
const root = createRoot(document.getElementById("root")!);
market()
  .then((m) => root.render(<App market={m} />))
  .catch(() =>
    root.render(
      <p>
        Snapshot unavailable. <a href="/">Latest session</a>{" "}
        <a href={classic}>Open Classic</a>
      </p>,
    ),
  );
