import { explore } from "./focus";
import { CapRange, type Bounds } from "./CapRange";
import { type Plan } from "./signals";
import { Controls, defaults, Mark } from "./Display";
import {
  Menu, ChevronDown, LayoutGrid,
  Table2,
  Maximize2,
  TrendingUp,
  TrendingDown,
  Sparkles,
  Radio,
} from "lucide-react";
import type { Tracking } from "./WatchStats";
import {Experimental,type Experiment} from "./Experimental";
import {V48, type Feed48} from "./V48";
import { Tomorrow, type Candidate } from "./Tomorrow";
import { lazy, Suspense } from "react";
const Builder = lazy(() =>
  import("./Builder").then((m) => ({ default: m.Builder })),
);
const Advanced = lazy(() =>
  import("./Advanced").then((m) => ({ default: m.Advanced })),
);
import { currentSessions } from "./snapshot";
import { Mood } from "./Mood";
import { Intra } from "./Intra";
import { sessions, replay, asset, market, revision } from "./snapshot";
import { Directory, rankSectors, type History } from "./SectorViews";
import { Rules, empty, matches } from "./Rules";
import { Research } from "./Research";
import { createRoot } from "react-dom/client";
import { useState, useEffect, useMemo } from "react";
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
import "./discovery.css";
import "./workspace.css";
type Horizon = "Daily" | "Weekly" | "Monthly" | "Long term";
export type Stock = Partial<Record<Horizon, number>> & {
  stock_strength_score: number | null;
  traded_cr?: number | null;
  ipoBase?: string | null;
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
  sectorHistory?: History;
  experimental?: Experiment|null;
  v48?: Feed48|null;
  tracking?: Tracking;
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
  const [inspected, setInspected] = useState(""),
    [panel, setPanel] = useState("");
  const [ipoOrder, setIpoOrder] = useState("Newest"),
    [ipoFilter, setIpoFilter] = useState("");
  const board = useMemo(() => rankSectors(m.rows, m.day, m.sectorHistory), [m]);
  const [grid, resize] = useState(() => {
    try {
      const v = JSON.parse(localStorage.getItem("northflow.grid.v1") || "null");
      if (
        [v.cols, v.rows].every((n) => Number.isInteger(n) && n >= 1 && n <= 6)
      )
        return { cols: Number(v.cols), rows: Number(v.rows) };
    } catch {}
    return { cols: 3, rows: 3 };
  });
  useEffect(() => {
    try {
      localStorage.setItem("northflow.grid.v1", JSON.stringify(grid));
    } catch {}
  }, [grid]);
  const [details, showDetails] = useState(false);
  const [listView, list] = useState(false);
  const layout = listView ? 0 : grid.cols;
  const [compact, setCompact] = useState(
    () => matchMedia("(max-width: 680px)").matches,
  );
  useEffect(() => {
    const q = matchMedia("(max-width: 680px)");
    const update = () => setCompact(q.matches);
    update();
    q.addEventListener("change", update);
    return () => q.removeEventListener("change", update);
  }, []);
  const [settings, configure] = useState(defaults);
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
    [cap, setCap] = useState<Bounds>(null),
    [tag, scan] = useState("All"),
    [sort, rank] = useState<"rank_score" | "change" | "volume_ratio" | "month">(
      "rank_score",
    );
  const [symbol, pick] = useState(""),
    [status, region] = useState(""),
    [err, warn] = useState("");
  useEffect(() => {
    const dismiss = (e: Event) => {
      for (const item of document.querySelectorAll<HTMLDetailsElement>(
        "details.moreOptions[open]",
      )) {
        if (
          !item.contains(e.target as Node) ||
          (e as KeyboardEvent).key === "Escape"
        )
          item.open = false;
      }
    };
    document.addEventListener("pointerdown", dismiss);
    document.addEventListener("keydown", dismiss);
    return () => {
      document.removeEventListener("pointerdown", dismiss);
      document.removeEventListener("keydown", dismiss);
    };
  }, []);
  const [stars, save] = useState<string[]>(saved);
  const [manage, editor] = useState(false),
    [more, expand] = useState(false);
  useEffect(()=>{
    if(!m || page!==3 || !manage)return;
    function receive(e:MessageEvent){
      if(e.origin!==location.origin || e.source!==document.querySelector<HTMLIFrameElement>('iframe[title="Lists and alerts"]')?.contentWindow || e.data?.kind!=='nf-watch-chart'||!Array.isArray(e.data.symbols))return;
      const bySymbol=new Map(m!.rows.map(s=>[s.symbol,s]));
      const s=bySymbol.get(e.data.symbol);
      if(s)explore(s,e.data.symbols.map((id:string)=>bySymbol.get(id)).filter(Boolean));
    }
    window.addEventListener('message',receive);
    return ()=>window.removeEventListener('message',receive);
  },[m,page,manage]);
  useEffect(() => {
    const refresh = () => save(saved());
    window.addEventListener("storage", refresh);
    return () => window.removeEventListener("storage", refresh);
  }, []);
  useEffect(() => {
    if (replay) return;
    let busy = false, disposed = false;
    fetch("/api/status").then(r => r.json()).then(d => {
      if (!disposed) region(d.day > m.day ? "Update available" : d.region);
    }).catch(() => {});
    const check = async () => {
      if (document.hidden || busy || disposed) return;
      busy = true;
      try {
        const dates = await currentSessions();
        const day = Object.keys(dates).sort().pop()!;
        if (disposed || day < m.day || (day === m.day && (dates[day] === revision || !revision))) return;
        region("Update available");
        // Keep edits, custom scans and open workspaces intact.
        if (page !== 7 || manage || custom || document.activeElement?.matches("input,textarea,select,[contenteditable],iframe")) return;
        const next = await market((nextDay, id) =>
          !disposed && !document.hidden && nextDay === day && id === dates[day] &&
          !document.activeElement?.matches("input,textarea,select,[contenteditable],iframe"));
        if (!disposed && revision && next.day >= m.day)
          root.render(<App key={revision} market={next} />);
      } catch { /* Keep the loaded session and retry. */ }
      finally { busy = false; }
    };
    const timer = setInterval(check, 300000);
    document.addEventListener("visibilitychange", check);
    window.addEventListener("online", check);
    return () => {
      disposed = true;
      clearInterval(timer);
      document.removeEventListener("visibilitychange", check);
      window.removeEventListener("online", check);
    };
  }, [m, page, manage, custom]);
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
        (!inspected || s.macro_sector === inspected) &&
        (page !== 1 ||
          (matches(s, rules) && (!custom || custom.has(s.symbol)))) &&
        (!industry || s.industry === industry) &&
        (page !== 3 || stars.includes(s.symbol)) &&
        (!sector || s.macro_sector === sector) &&
        (!cap || (s.cap != null && s.cap > 0 && s.cap >= cap[0] && (cap[1] == null || s.cap <= cap[1]))) &&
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
  const base = page === 6 ? pool.filter((s) => stageMatch(s, stage)) : pool;
  const ipoMatches = (s: Stock, k: string) =>
    !k || s.ipoBase === k || s.ipo === k;

  const counts = new Map<string, number>();
  if (page === 6)
    for (const s of base)
      for (const label of new Set(labels(s)))
        if (label) counts.set(label, (counts.get(label) || 0) + 1);
  const rows = base.filter((s) =>
    page === 8
      ? ipoMatches(s, ipoFilter)
      : !pattern || labels(s).includes(pattern),
  );
  if (page === 8) {
    const key = ipoOrder === "Highest RS" ? "rs_20d" : "stock_strength_score";
    rows.sort(
      (a, b) =>
        (ipoOrder === "Newest"
          ? 0
          : (b[key] ?? -Infinity) - (a[key] ?? -Infinity)) ||
        (b.listed || "").localeCompare(a.listed || "") ||
        a.symbol.localeCompare(b.symbol),
    );
  } else if (tag === "Recent IPOs" && sort === "rank_score")
    rows.sort((a, b) => (b.listed || "").localeCompare(a.listed || ""));
  else if ([1, 2].includes(page) && sort === "rank_score")
    rows.sort((a, b) => a.symbol.localeCompare(b.symbol));
  const [limit, showMore] = useState(80);
  useEffect(
    () => showMore(80),
    [
      query,
      sector,
      pattern,
      cap,
      sort,
      tag,
      page,
      stage,
      horizon,
      age,
      ipoOrder,
      ipoFilter,
      custom,
      rules,
      inspected,
      listView,
    ],
  );
  const hiddenMatch = page===0 && query.trim().length>=3 && !rows.length &&
    m.rows.find(s=>[s.symbol,s.company_name].some(v=>v?.toLowerCase().includes(query.trim().toLowerCase())));
  const active = rows.find((x) => x.symbol === symbol) || rows[0];
  const index = active ? rows.indexOf(active) : 0;
  useEffect(() => {
    if (listView && index >= 80) showMore((n) => Math.max(n, index + 1));
  }, [listView, index]);
  const size = grid.cols * grid.rows,
    first = Math.floor(index / size) * size;
  useEffect(() => {
    if (
      (page === 2 && !inspected) ||
      ![0, 1, 2, 3, 6, 8].includes(page) ||
      (page === 3 && manage)
    )
      return;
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
      const step = page !== 0 && layout && !compact ? layout : 1;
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
    showDetails(false);
    setInspected("");
    setPanel("");
    setIpoOrder("Newest");
    setIpoFilter("");
    rank("rank_score");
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
    setCap(null);
    scan("All");
  }
  function open(s: Stock, advancedMode = false) {
    if (!advancedMode) return explore(s,rows,settings);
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
  const primary = [7,0,1,2,6,3];
  const secondary = [5,8,4];
  function pageButton(i:number){
    const t=tabs[i];
            const Icon = icons[i];
            return (
              <button
                key={t} aria-current={page === i ? "page" : undefined}
                className={page === i ? "on" : ""}
                onClick={(event) => {
                  event.currentTarget.closest("details")?.removeAttribute("open");
                  if (page !== i || deskList || inspected) {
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
  }
  return (
    <>
      <header>
        <strong>
          <ArrowUpRight /> North Flow <small>2.0</small>
        </strong>
        <nav aria-label="Main">{primary.map(pageButton)}</nav>
        <details className="navMore" onBlur={e=>{if(!e.currentTarget.contains(e.relatedTarget)) e.currentTarget.open=false}} onKeyDown={e=>{if(e.key==="Escape"){e.currentTarget.open=false;e.currentTarget.querySelector("summary")?.focus()}}}>
          <summary aria-label="More pages"><Menu size={17}/><span>More</span><ChevronDown size={14}/></summary>
          <div>
            <div className="mobilePages">{primary.map(pageButton)}</div>
            {secondary.map(pageButton)}
            <a href={classic} target="_blank" rel="noopener">Classic <ExternalLink size={14}/></a>
          </div>
        </details>
      </header>
      <div className="ticker">
        {m.indices.map((i) => (
          <div key={i.index_name}>
            {i.index_name} <b>{fmt(i.close)}</b> <Move v={i.change} />
            {i.date !== m.day && " " + i.date}
          </div>
        ))}
      </div>
      <main className={"page-"+page}>
        <div className="title">
          <h1>{tabs[page]}</h1>
          <span>
            {replay ? "Replay" : revision ? "Daily feed" : "Backup snapshot"} -
            NSE close · {m.day}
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
        {page === 7 ? (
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
                  nav(0);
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
              sectors={board}
              inspect={(name) => {
                reset();
                nav(2);
                setPanel(name);
                window.scrollTo(0, 0);
              }}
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
            onLoad={e=>{
              // Older published snapshots predate the symbol buttons.
              const doc=e.currentTarget.contentDocument;
              if(!doc || doc.querySelector("#results td:first-child button"))return;
              const patch=()=>{
                for(const cell of doc.querySelectorAll<HTMLTableCellElement>("#results td:first-child")){
                  if(cell.querySelector('button'))continue;
                  const name=cell.lastChild?.textContent?.trim();
                  if(!name)continue;
                  const button=doc.createElement("button");
                  button.textContent=name;
                  button.onclick=()=>{
                    const bySymbol=new Map(m.rows.map(s=>[s.symbol,s]));
                    const stock=bySymbol.get(name);
                    const group=Array.from(doc.querySelectorAll("#results td:first-child button")).flatMap(b=>bySymbol.get(b.textContent||"")??[]);
                    if(stock)explore(stock,group);
                  };
                  cell.lastChild?.replaceWith(button)
                }
              };
              const results=doc.getElementById("results");
              if(results){patch();new MutationObserver(patch).observe(results,{childList:true})}
            }}
            src={asset("lists.html")}
            style={{ width: "100%", height: 760, border: 0 }}
          />
        ) : page === 2 && !inspected ? (
          <Directory
            items={board}
            selected={panel}
            select={setPanel}
            inspect={(name) => {
              reset();
              setInspected(name);
              window.scrollTo(0, 0);
            }}
          />
        ) : (
          <>
            {page === 2 && (
              <div className="spread">
                <button onClick={reset}>← All sectors</button>
                <b>{inspected}</b>
                <small>{rows.length} constituents</small>
              </div>
            )}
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
              <div className="ipoControls">
                <div className="spread">
                  <div className="switches">
                    {[7, 30, 90, 365].map((n) => (
                      <button
                        key={n}
                        className={age === n ? "on" : ""}
                        onClick={() => {
                          setAge(n);
                          pick("");
                        }}
                      >
                        {n} days
                      </button>
                    ))}
                  </div>
                  <div className="switches">
                    {["Newest", "Highest RS", "Best IPOs"].map((k) => (
                      <button
                        className={ipoOrder === k ? "on" : ""}
                        key={k}
                        onClick={() => {
                          setIpoOrder(k);
                          pick("");
                        }}
                      >
                        {k}
                      </button>
                    ))}
                  </div>
                </div>
                <div className="switches">
                  {[
                    "",
                    "In base",
                    "IPO Launchpad",
                    "Above prior listing high",
                  ].map((k) => (
                    <button
                      key={k}
                      className={ipoFilter === k ? "on" : ""}
                      onClick={() => {
                        setIpoFilter(k);
                        pick("");
                      }}
                    >
                      {k || "All listings"}{" "}
                      <b>{base.filter((s) => ipoMatches(s, k)).length}</b>
                    </button>
                  ))}
                </div>
                <small>
                  {ipoOrder === "Newest"
                    ? "Latest NSE listings first, including transfers"
                    : ipoOrder === "Highest RS"
                      ? "20-session relative strength · highest first"
                      : "v3.2 stock strength · highest first"}{" "}
                  · Missing scores appear last
                </small>
                <details>
                  <summary>IPO base criteria</summary>
                  <p>
                    14–365 days since listing. The previous ten bars span at
                    most 15%. In base means the close remains inside that range.
                    Launchpad requires a close above it with RSI 14 at least 50.
                  </p>
                </details>
              </div>
            )}
            {page === 1 && (
              <Suspense fallback={<p>Opening custom scan…</p>}>
                <Builder day={m.day} apply={apply} onClear={reset}>
                  <Rules scan={rules} set={setRules} />
                </Builder>
              </Suspense>
            )}
            {page === 0 && <Experimental data={m.experimental} day={m.day} stocks={m.rows} open={explore}/>}
            {page === 0 && <V48 data={m.v48} day={m.day} stocks={m.rows} open={explore}/>}
            {page === 0 && deskList && (
              <button onClick={reset}>
                Filtered list · {deskList.length} ×
              </button>
            )}
            {(page === 0 || page === 3) && (
              <>
                {" "}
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
                  <button className="mobile" aria-expanded={more} onClick={() => expand(!more)}>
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
                  <CapRange value={cap} onChange={v => { setCap(v); pick(""); }} />
                  <button onClick={reset}>Reset</button>
                </div>
                <div className="tools quickTags">
                  {[
                    "All",
                    "Setups",
                    "Breakouts",
                    "Volume 2×",
                    "Recent IPOs",
                  ].map((t) => (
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
                  ))}
                </div>
              </>
            )}
            {page === 1 && (
              <div className="scopeLine">
                <label>
                  <Search size={15} />
                  <input
                    aria-label="Search"
                    placeholder="Filter results by symbol, company or industry"
                    value={query}
                    onChange={(e) => {
                      search(e.target.value);
                      pick("");
                    }}
                  />
                </label>
                <select
                  aria-label="Sector"
                  value={sector}
                  onChange={(e) => {
                    group(e.target.value);
                    pick("");
                  }}
                >
                  <option value="">All sectors</option>
                  {sectors.map((n) => (
                    <option key={n}>{n}</option>
                  ))}
                </select>
                <CapRange value={cap} onChange={v => { setCap(v); pick(""); }} />
              </div>
            )}
            {page === 6 && (
              <>
                <div className="stages switches">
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
                      {t}
                      <b>{pool.filter((s) => stageMatch(s, t)).length}</b>
                    </button>
                  ))}
                </div>
                <div className="scopeLine">
                  <label>
                    <Search size={15} />
                    <input
                      aria-label="Search setups"
                      placeholder="Symbol, company or industry"
                      value={query}
                      onChange={(e) => {
                        search(e.target.value);
                        pick("");
                      }}
                    />
                  </label>
                  <select
                    aria-label="Pattern"
                    value={pattern}
                    onChange={(e) => {
                      setup(e.target.value);
                      pick("");
                    }}
                  >
                    <option value="">All patterns · {base.length}</option>
                    {[
                      ...new Set([
                        ...counts.keys(),
                        ...(pattern ? [pattern] : []),
                      ]),
                    ]
                      .sort(
                        (a, b) => (counts.get(b) || 0) - (counts.get(a) || 0),
                      )
                      .map((n) => (
                        <option key={n} value={n}>
                          {n} · {counts.get(n) || 0}
                        </option>
                      ))}
                  </select>
                  <details className="moreOptions" name="filters">
                    <summary>
                      More filters{sector || cap || tag !== "All" ? " •" : ""}
                    </summary>
                    <div>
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
                      <CapRange value={cap} onChange={v => { setCap(v); pick(""); }} />
                      <select
                        aria-label="Extra condition"
                        value={tag}
                        onChange={(e) => scan(e.target.value)}
                      >
                        {["All", "Breakouts", "Volume 2×", "Recent IPOs"].map(
                          (t) => (
                            <option key={t}>{t}</option>
                          ),
                        )}
                      </select>
                    </div>
                  </details>
                  <button onClick={reset}>Reset</button>
                </div>
              </>
            )}
            <div className="resultBar">
              {page !== 0 && (
                <>
                  <div className="switches">
                    <button
                      className={layout ? "on" : ""}
                      onClick={() => list(false)}
                    >
                      <LayoutGrid size={15} /> Charts
                    </button>
                    <button
                      className={!layout ? "on" : ""}
                      onClick={() => list(true)}
                    >
                      <Table2 size={15} /> Stock list
                    </button>
                  </div>
                  {layout > 0 && (
                    <>
                      <details className="moreOptions studies" name="filters">
                        <summary>Grid {grid.cols} × {grid.rows} · {settings.tf} · Indicators</summary>
                        <div>
                      <div className="dimensions">
                        {(["cols", "rows"] as const).map((k) => (
                          <label key={k}>
                            {k === "cols" ? "Columns" : "Rows"}
                            <select
                              aria-label={k === "cols" ? "Columns" : "Rows"}
                              value={grid[k]}
                              onChange={(e) => {
                                resize({ ...grid, [k]: +e.target.value });
                                pick("");
                              }}
                            >
                              {[1, 2, 3, 4, 5, 6].map((n) => (
                                <option key={n}>{n}</option>
                              ))}
                            </select>
                          </label>
                        ))}
                      </div>
                          <Controls value={settings} set={configure} />
                        </div>
                      </details>
                    </>
                  )}
                </>
              )}
              {page === 6 && listView && (
                <button
                  className={details ? "on" : ""}
                  aria-pressed={details}
                  onClick={() => showDetails(!details)}
                >
                  All metrics
                </button>
              )}
              {page !== 8 && (
                <select
                  aria-label="Sort"
                  value={sort}
                  onChange={(e) => {
                    rank(e.target.value as typeof sort);
                    pick("");
                  }}
                >
                  <option value="rank_score">
                    {page === 1 || page === 2 ? "Symbol A–Z" : "Setup score"}
                  </option>
                  <option value="change">1D return</option>
                  <option value="month">20D return</option>
                  <option value="volume_ratio">Volume ratio</option>
                </select>
              )}
              <small className="matchCount">
                {rows.length.toLocaleString("en-IN")} matches
              </small>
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
            {cap && (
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
                tracking={m.tracking} data={m.tomorrow}
                rows={rows}
                day={m.day}
                open={explore}
                pin={pin}
              />
            )}
            {hiddenMatch ? (
              <button onClick={()=>{reset();search(query.trim());pick(hiddenMatch.symbol)}}>
                {hiddenMatch.symbol} · {hiddenMatch.company_name} is outside your filters. Clear filters and open →
              </button>
            ) : !active ? (
              <p>
                {page === 3 && !stars.length
                  ? "Select the star beside a stock to save it in this browser."
                  : "No matches. Try resetting your filters."}
              </p>
            ) : page === 0 ? (
              <>
                <div className="tools chartModes">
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
                  <button
                    onClick={() => {
                      seed(active.symbol);
                      nav(5);
                    }}
                  >
                    Intraday · {active.symbol}
                  </button>
                  <small className="deskHint">
                    {index + 1} / {rows.length} <span>· ↑ ↓ or ← → to change stock</span>{" "}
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
                      <Chart focus={(settings,end)=>explore(active,rows,settings,end)} day={m.day} file={active.file} />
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
                <div className="tools paging">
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
                <div
                  className={
                    "chartgrid flexible " + (layout >= 4 ? "dense" : "")
                  }
                  style={{
                    gridTemplateColumns:
                      "repeat(" + (compact ? 1 : layout) + ",minmax(0,1fr))",
                  }}
                >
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
                        {s.company_name}
                        {page !== 1 && page !== 2 && " · " + s.industry}
                        {page === 8 && s.listed && " · Listed " + s.listed}
                        {page === 8 &&
                          s.sessions != null &&
                          " · " + s.sessions + " bars"}
                        {s.close == null && " · Historical only"}
                      </small>
                      {s.file ? (
                        <Chart focus={()=>explore(s,rows,settings)} settings={settings} file={s.file} day={m.day} />
                      ) : (
                        <p>No chart available</p>
                      )}
                      <div className="tools">
                        <span>
                          {page === 8 ? (
                            <>
                              {s.ipoBase || s.ipo} · RS {fmt(s.rs_20d)} ·
                              Strength {fmt(s.stock_strength_score)}
                            </>
                          ) : page === 1 || page === 2 ? (
                            s.industry
                          ) : (
                            <>
                              {labels(s).join(" · ") || s.reason || "Unrated"}{" "}
                              {s.state}
                            </>
                          )}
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
              <section
                className={
                  (page === 6 && details) || page === 3
                    ? "table"
                    : "table compactList"
                }
              >
                <table>
                  {(page === 6 && details) || page === 3 ? (
                    <>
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
                    </>
                  ) : (
                    <>
                      <thead>
                        <tr>
                          {[
                            "Stock",
                            "Close ₹",
                            "1D",
                            "Traded ₹ Cr",
                            "Mkt cap ₹ Cr",
                            "Industry",
                            ...(page === 6 ? ["Setup", "Score"] : []),
                            ...(page === 8
                              ? ["Listed", "20D RS", "Strength", "IPO base"]
                              : []),
                          ].map((t) => (
                            <th key={t}>{t}</th>
                          ))}
                        </tr>
                      </thead>
                      <tbody>
                        {rows.slice(0, limit).map((s) => (
                          <tr
                            key={s.symbol}
                            className={s === active ? "active" : ""}
                            onClick={() => pick(s.symbol)}
                          >
                            <td>
                              <button onClick={() => open(s)}>
                                <Mark symbol={s.symbol} />
                                <span>
                                  {s.symbol}
                                  <small>{s.company_name}</small>
                                </span>
                              </button>
                            </td>
                            <td>{fmt(s.close)}</td>
                            <td>
                              <Move v={s.change} />
                            </td>
                            <td>{fmt(s.traded_cr ?? null)}</td>
                            <td>{fmt(s.cap)}</td>
                            <td>{s.industry}</td>
                            {page === 6 && (
                              <>
                                <td>
                                  <span
                                    className="shortPattern"
                                    title={labels(s).join(" · ")}
                                  >
                                    {pattern || labels(s)[0] || s.reason || "—"}
                                  </span>
                                </td>
                                <td>{fmt(s.rank_score)}</td>
                              </>
                            )}
                            {page === 8 && (
                              <>
                                <td>{s.listed}</td>
                                <td>{fmt(s.rs_20d)}</td>
                                <td>{fmt(s.stock_strength_score)}</td>
                                <td>{s.ipoBase || s.ipo || "—"}</td>
                              </>
                            )}
                          </tr>
                        ))}
                      </tbody>
                    </>
                  )}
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
