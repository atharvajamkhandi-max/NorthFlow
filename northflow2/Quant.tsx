import { useState, useEffect } from "react";
import {
  ArrowUpRight,
  Layers,
  History,
  Compass,
  TrendingUp,
  ChevronRight,
  Activity,
} from "lucide-react";
import { asset } from "./snapshot";
import { Chart } from "./Chart";
import type { Stock } from "./main";
import reference from "../research/nf_quant/results/reference.json";
import "./quant.css";

type Queue = keyof typeof reference;
type Pick = {
  current: number | null;
  setup: string;
  seq: number;
  window?: number;
  key: string;
  symbol: string;
  model: Queue;
  day: string;
  first: string;
  previous: string | null;
  state: string;
  age: number;
  mentions: number;
  rank: number;
  momentum: number;
  price: number;
  start: number;
  sector: string;
  volume: number;
  impulse: number;
  pullback: number;
  sectorRank: number;
  momentumRank: number;
  published?: boolean;
  outcome?: {
    touches?: Record<string, number | null>;
    broken?: boolean;
    peak: number;
    reason?: string;
    high: number;
    low: number;
    end: number;
    touch: number | null;
    age: number;
  };
};
type Sector = {
  n: number;
  rank: number;
  was: number;
  breadth: number;
  change: number;
  phase: string;
  leader: string;
  move: number;
};
type Feed = {
  mode?: "analysis";
  analysis?: { priced:number; total:number; eligible:number; candidates:number; breadth:number };
  model: string;
  day: string;
  created: string;
  health: {
    distinct: number;
    slots: number;
    repeats: number;
    sectors: Record<string, number>;
  };
  breadth: number;
  ipoCount: number;
  source: string;
  seq: number;
  total: number;
  eligible: number;
  candidates: number;
  sectors: Record<string, Sector>;
  picks: Pick[];
  history: Pick[];
  reasons: Record<string, number>;
  monitoring: Record<
    Queue,
    {
      n: number;
      avg: number | null;
      hits: (number | null)[];
      windows: number;
      missing: number;
      median: number | null;
      hit7: number | null;
      unique: number;
      byRank: (number | null)[];
    }
  >;
  drift: { breadth: number; median: number; candidates: number } | null;
};
type Props = {
  day: string;
  rows: Stock[];
  selected?: string;
  open: (s: Stock) => void;
  sector: (name: string) => void;
};
const labels = { continuation: "Momentum", discovery: "New discovery" };
const pc = (x: number) => (x > 0 ? "+" : "") + (100 * x).toFixed(1) + "%";
const amount = (x: number) =>
  "₹" + x.toLocaleString("en-IN", { maximumFractionDigits: 2 });
const cache = new Map<string, Promise<Feed>>();
function load(day: string) {
  const url = asset("q2.json");
  const key = day + url;
  if (!cache.has(key))
    cache.set(
      key,
      fetch(url, { cache: "no-store" })
        .then(async (r) => {
          if (!r.ok) throw Error();
          const f = await r.json();
          if (
            f.day !== day ||
            f.model !== "NF-Q2" ||
            !f.health ||
            !Array.isArray(f.history) ||
            !Array.isArray(f.picks) ||
            !f.sectors ||
            !f.monitoring
          )
            throw Error();
          return f as Feed;
        })
        .catch((e) => {
          cache.delete(key);
          throw e;
        }),
    );
  return cache.get(key)!;
}
function Detail({
  item: p,
  feed: f,
  sector,
}: {
  item: Pick;
  feed: Feed;
  sector: Props["sector"];
}) {
  const group = f.sectors[p.sector];
  const repeat = (p.window ?? p.seq) < p.seq;
  const stat = reference[p.model][repeat ? "repeat" : "first"];
  const yes = ["Prior impulse " + pc(p.impulse)],
    no: string[] = [];
  (p.momentum > 0 ? yes : no).push("15-session move " + pc(p.momentum));
  (p.volume >= 1 ? yes : no).push(
    "Volume " + p.volume.toFixed(2) + "× previous average",
  );
  if (group)
    (group.breadth > 0.5 ? yes : no).push(
      Math.round(group.breadth * 100) + "% above 20-day average",
    );
  else no.push("Too few eligible sector peers");
  if (p.pullback < -0.05) no.push(pc(p.pullback) + " from recent high");
  return (
    <>
      <div className="quantCaption">
        {p.setup || "Continuation"} · {p.state} · rank {p.rank} in{" "}
        {labels[p.model]}
      </div>
      <button className="qsector" onClick={() => sector(p.sector)}>
        {p.sector} · #{p.sectorRank} among qualifying peers{" "}
        <ChevronRight size={14} />
      </button>
      <p>
        First seen {p.first} · {p.mentions} appearance
        {p.mentions !== 1 ? "s" : ""} · {p.age} sessions since first pick{" "}
        {p.previous &&
          " · Last seen " +
            p.previous +
            " · " +
            pc(p.price / p.start - 1) +
            " since first close"}
      </p>
      <div className="qline">
        <b>Supporting</b>
        {yes.join(" · ")}
      </div>
      <div className="qline caution">
        <b>Watch</b>
        {no.join(" · ") ||
          "No conflicting checks flagged. Highs may reverse before the close."}
      </div>
      {f.day > "2026-10-30" && (
        <section className="qevidence">
          <div className="spread">
            <strong>Next 20 sessions</strong>
            <small>
              {stat.complete.toLocaleString()} comparable{" "}
              {repeat ? "repeat" : "first-in-window"} observations
            </small>
          </div>
          <div className="qvalues">
            {[
              ["Median high", stat.median],
              ["Mean high", stat.mean],
              ["+7% reached", stat.hit7],
              ["Mean low", stat.adverse],
            ].map(([k, v]) => (
              <div key={k}>
                <small>{k}</small>
                <b>{v}%</b>
              </div>
            ))}
          </div>
          <p>
            {stat.hit5}% touched +5% · {stat.hit10}% touched +10% · {stat.time7}{" "}
            sessions to +7% among hits · {stat.hold7}% closed at least 7%
            higher.
          </p>
          <small>
            2022–26 historical observations in the dated research universe. The
            current screen uses broader coverage. Highs are price touches, not
            forecasts.
          </small>
        </section>
      )}
    </>
  );
}
export default function Quant({ day, rows, selected, open, sector }: Props) {
  const [f, set] = useState<Feed>(),
    [failed, fail] = useState(false),
    [tab, view] = useState("Momentum"),
    [choice, pick] = useState(""),
    [phase, filter] = useState("All"),
    [limit, more] = useState(20);
  useEffect(() => {
    let live = true;
    set(undefined);
    fail(false);
    load(day)
      .then((a) => {
        if (live) set(a);
      })
      .catch(() => {
        if (live) fail(true);
      });
    return () => {
      live = false;
    };
  }, [day]);
  if (failed)
    return (
      <p role="status">
        No verified opportunity snapshot for {day}. Charts and existing scans
        remain available.
      </p>
    );
  if (!f) return <p role="status">Checking the session…</p>;
  if (f.mode === "analysis") {
    if (selected) return null;
    if (!f.analysis || f.picks.length || f.history.length)
      return <p role="alert">Analysis coverage unavailable.</p>;
    const a = f.analysis;
    return <section className="quant">
      <h2>Market coverage · {day}</h2>
      <p>Analysis only · {a.priced.toLocaleString()} priced of {a.total.toLocaleString()} stocks.
        {" "}{a.eligible.toLocaleString()} pass the history and liquidity checks.
        {" "}{a.candidates.toLocaleString()} meet the shared momentum criteria.</p>
      <p>Issuer history and corporate actions are unverified. Momentum, New Discovery and Combined Opportunities
        are withheld. No recommendations or adjusted outcomes are recorded.</p>
      <h3>Sector participation · {Object.keys(f.sectors).length} groups</h3>
      <p>Ranked by average 20-session change. Breadth measures eligible stocks above their 20-session mean. At least five stocks per group.</p>
      <div style={{display:"grid",gridTemplateColumns:"repeat(auto-fit,minmax(min(100%, 245px),1fr))",gap:8}}>
        {Object.entries(f.sectors).sort(([,a],[,b])=>a.rank-b.rank).map(([key,s])=>
          <button key={key} onClick={()=>sector(key)} style={{display:"grid",gap:6,textAlign:"left",padding:12,whiteSpace:"normal"}}>
            <b>#{s.rank} · {key}</b>
            <span>{pc(s.move)} · {s.n} stocks · {(s.breadth*100).toFixed(0)}% breadth</span>
            <progress value={s.breadth} max={1} style={{width:"100%",accentColor:"var(--accent)"}}/>
          </button>)}
      </div>
    </section>;
  }
  const name = (s: string) => rows.find((r) => r.symbol === s);
  const old =
    new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Kolkata" }).format(
      new Date(),
    ) !== day;
  const stamp = (
    <div className="qstamp">
      <b>
        {f.model} · {old ? "Historical snapshot · " : ""}
        {f.source}
      </b>{" "}
      NSE close {day} · calculated {new Date(f.created).toLocaleString()} ·
      Experimental
    </div>
  );
  if (selected) {
    const entries = f.picks.filter((p) => p.symbol === selected);
    return (
      <section className="quant qpanel">
        {stamp}
        {entries.length ? (
          entries.map((p) => (
            <details key={p.key} open={p === entries[0]}>
              <summary>
                {labels[p.model]} · #{p.rank}
              </summary>
              <Detail item={p} feed={f} sector={sector} />
            </details>
          ))
        ) : (
          <small>
            Outside both top-five lists for this close. Existing stock ratings
            belong to v3.2.
          </small>
        )}
      </section>
    );
  }
  const queue = tab === "Momentum" ? "continuation" : "discovery";
  const combined = tab === "Combined";
  const ranks = (s: string) =>
    f.picks
      .filter((p) => p.symbol === s)
      .map((p) => labels[p.model] + " #" + p.rank)
      .join(" · ");
  const picks = combined
    ? f.picks.filter(
        (p, i) => f.picks.findIndex((a) => a.symbol === p.symbol) === i,
      )
    : f.picks.filter((p) => p.model === queue);
  const current = picks.find((p) => p.symbol === choice) || picks[0];
  const active = current && name(current.symbol);
  const sectors = Object.entries(f.sectors);
  return (
    <section className="quant">
      {stamp}
      <div className="qtabs">
        {[TrendingUp, Compass, Layers, History, Activity].map((Icon, i) => {
          const t = [
            "Momentum",
            "New discovery",
            "Sector radar",
            "Tracking",
            "Combined",
          ][i];
          return (
            <button
              key={t}
              onClick={() => {
                view(t);
                pick("");
                filter("All");
              }}
              className={tab === t ? "on" : ""}
            >
              <Icon size={16} />
              {t}
            </button>
          );
        })}
      </div>
      {tab === "Tracking" ? (
        <>
          <p>
            {f.health.distinct} distinct stocks · {f.health.repeats} repeat
            slots of {f.health.slots} · Largest sector{" "}
            {Math.max(0, ...Object.values(f.health.sectors))} slots ·{" "}
            {(f.breadth * 100).toFixed(1)}% above SMA 20
          </p>
          <div className="qsplit">
            {(["continuation", "discovery"] as Queue[]).map((k) => {
              const a = f.monitoring[k];
              return (
                <div key={k} className="qpanel">
                  <strong>{labels[k]}</strong>
                  <p>
                    {a.n} matured · {a.unique} distinct stocks · {a.missing}{" "}
                    incomplete
                  </p>
                  {a.n ? (
                    <p>
                      {a.windows} stock windows · Mean high {a.avg?.toFixed(2)}%
                      · Median {a.median?.toFixed(2)}% · +5/7/10/15/20% reached{" "}
                      {a.hits.join("% / ")}% · Historical +7%{" "}
                      {k === "continuation" ? "58.29" : "50.61"}% (different
                      universe) · Frequency by rank{" "}
                      {a.byRank
                        .map((v) => (v == null ? "—" : v + "%"))
                        .join(" / ")}
                    </p>
                  ) : (
                    <small>
                      Monitoring starts after 20 subsequent sessions.
                    </small>
                  )}
                </div>
              );
            })}
          </div>
          {f.drift && (
            <p>
              Against prior snapshots · {pc(f.drift.breadth)} participation
              change · {pc(f.drift.median)} median momentum change ·{" "}
              {f.drift.candidates.toFixed(1)} change in candidate count.
            </p>
          )}
          <h3>Recommendation history</h3>
          <p>
            Last 60 recorded sessions · First seen in this queue · High and low
            over up to 20 sessions on the original price basis. Latest shows the
            unadjusted close.
          </p>
          {[...f.picks, ...f.history].slice(0, limit).map((p) => {
            const z = p.outcome,
              s = name(p.symbol);
            return (
              <button
                className="qtrack"
                key={p.key}
                disabled={!s}
                onClick={() => s && open(s)}
              >
                <span>
                  {p.day} ·{" "}
                  {p.published === false
                    ? "Reconstructed · "
                    : p.published
                      ? "Published · "
                      : ""}
                  {labels[p.model]} #{p.rank}
                </span>
                <b>
                  {p.symbol} · {amount(p.price)}
                  <small>
                    {" "}
                    Latest {p.current == null ? "—" : amount(p.current)}
                  </small>
                </b>
                <span>
                  {p.state} · since {p.first} · {p.age} sessions · Seen{" "}
                  {p.mentions}× {p.previous && " · prior " + p.previous}
                </span>
                <span>
                  {!z
                    ? "Awaiting next session"
                    : z.broken
                      ? "Incomplete path · " + z.reason
                      : z.age +
                        "/20 · " +
                        amount(z.peak) +
                        " · " +
                        z.high.toFixed(2) +
                        "% high · " +
                        z.low.toFixed(2) +
                        "% low · " +
                        z.end.toFixed(2) +
                        "% close" +
                        (z.touches
                          ? Object.entries(z.touches)
                              .filter(([, n]) => n != null)
                              .map(
                                ([threshold, n]) =>
                                  " · +" + threshold + "% in " + n,
                              )
                              .join("")
                          : z.touch
                            ? " · +7% in " + z.touch
                            : "")}
                </span>
              </button>
            );
          })}
          {f.history.length + f.picks.length > limit && (
            <button onClick={() => more(limit + 30)}>More history</button>
          )}
        </>
      ) : tab === "Sector radar" ? (
        <>
          <div className="qtabs">
            {[
              "All",
              "Leading",
              "New leader",
              "Emerging",
              "Weakening",
              "Lost leadership",
              "Stable",
            ].map((t) => (
              <button
                key={t}
                className={phase === t ? "on" : ""}
                onClick={() => filter(t)}
              >
                {t} ·{" "}
                {sectors.filter(([, a]) => t === "All" || a.phase === t).length}
              </button>
            ))}
          </div>
          <p>
            Ranked by average 20-session move · Participation above the 20-day
            average · Changes over three sessions for today's eligible members.
            Select a group for its full directory.
          </p>
          <div className="qradar">
            {sectors
              .filter(([, a]) => phase === "All" || a.phase === phase)
              .map(([s, a]) => (
                <button key={s} onClick={() => sector(s)} className="qpanel">
                  <span className="spread">
                    <b>
                      #{a.rank} {s}
                    </b>
                    <ArrowUpRight size={15} />
                  </span>
                  <span>
                    {a.phase} · previously #{a.was} · {pc(a.move)}
                  </span>
                  <span className="qbar">
                    <i style={{ width: a.breadth * 100 + "%" }} />
                  </span>
                  <small>
                    {(a.breadth * 100).toFixed(0)}% participating ·{" "}
                    {(a.change * 100).toFixed(1)} pp change
                  </small>
                  <small>
                    {a.n} eligible · 15-session leader {a.leader}
                    {[
                      ...new Set(
                        f.picks
                          .filter((p) => p.sector === s)
                          .map((p) => p.symbol),
                      ),
                    ].map((x) => (
                      <span key={x}>
                        {x} · {ranks(x)}
                      </span>
                    ))}
                  </small>
                </button>
              ))}
          </div>
        </>
      ) : (
        <>
          <div className="qsplit">
            <div className="qpanel">
              <div className="spread">
                <strong>{tab}</strong>
                <small>{f.candidates} candidates</small>
              </div>
              <p>
                {combined
                  ? f.health.distinct +
                    " stocks from " +
                    f.health.slots +
                    " slots. Momentum first, then additional discoveries. Both ranks indicate overlap, with no confidence bonus."
                  : queue === "continuation"
                    ? "Top 15-session price moves within qualifying pullbacks. Strong names may repeat."
                    : "Prioritizes stocks absent from this list in the previous 20 sessions. Remaining slots can repeat."}
              </p>
              {f.seq < 20 && (
                <small>
                  {f.seq} prior sessions recorded · Lists may overlap while
                  history builds.
                </small>
              )}
              {picks.map((p) => (
                <button
                  key={p.key}
                  className={"qrow " + (p === current ? "on" : "")}
                  onClick={() => {
                    pick(p.symbol);
                    if (matchMedia("(max-width:900px)").matches)
                      requestAnimationFrame(() =>
                        document
                          .querySelector(".quant .qsplit > :nth-child(2)")
                          ?.scrollIntoView({ block: "start" }),
                      );
                  }}
                >
                  <span className="qnumber">
                    {combined
                      ? (p.model === "continuation" ? "M" : "D") + p.rank
                      : p.rank}
                  </span>
                  <span>
                    <b>{p.symbol}</b>
                    <small>{combined ? ranks(p.symbol) : p.state}</small>
                  </span>
                  <span>
                    <b>{amount(p.price)}</b>
                    <small>{pc(p.momentum)} · 15D</small>
                  </span>
                </button>
              ))}
              {!picks.length && <p>No qualifying stocks this session.</p>}
              <details>
                <summary>
                  Coverage · {f.eligible} of {f.total} eligible
                </summary>
                <p>
                  {f.ipoCount} IPO flags across all securities, including
                  ineligible names.
                </p>
                {Object.entries(f.reasons).map(([k, n]) => (
                  <p className="spread" key={k}>
                    {k}
                    <b>{n}</b>
                  </p>
                ))}
                <small>
                  EQ shares · ₹10 minimum · ₹1 crore average turnover · 24
                  complete observations · sector available. A continuity check
                  can miss corporate actions.
                </small>
              </details>
              <details>
                <summary>
                  <Activity size={14} /> How the screen works
                </summary>
                <p>
                  At least 5% over 20 sessions ending three sessions ago, now
                  within 15% of the 23-session high. Sorted by 15-session
                  change. Rank measures order, not confidence.
                </p>
              </details>
            </div>
            {current && active && (
              <div className="qpanel">
                <div className="spread">
                  <strong>{active.symbol}</strong>
                  <button onClick={() => open(active)}>
                    Stock desk <ArrowUpRight size={15} />
                  </button>
                </div>
                <small>{active.company_name}</small>
                <Detail item={current} feed={f} sector={sector} />
                {combined &&
                  f.picks
                    .filter((p) => p.symbol === current.symbol && p !== current)
                    .map((p) => (
                      <details key={p.key}>
                        <summary>
                          Also {labels[p.model]} #{p.rank} · {p.state}
                        </summary>
                        <Detail item={p} feed={f} sector={sector} />
                      </details>
                    ))}
                <details>
                  <summary>View chart & studies</summary>
                  <Chart key={active.symbol} day={day} file={active.file} />
                </details>
              </div>
            )}
          </div>
        </>
      )}
    </section>
  );
}
