import { useState } from "react";
import * as charts from "lightweight-charts";
import { rsi } from "./studies";
type Candle = { t: string; c: number; h: number; l: number };
function parse(text: string) {
  const [header, ...lines] = text.trim().replaceAll('"', "").split(/\r?\n/);
  const keys = header.trim().split(",");
  const groups: Record<string, Candle[]> = {};
  for (const line of lines) {
    const fields = line.split(","),
      get = (k: string) => fields[keys.indexOf(k)];
    const t = get("bar_end")?.replace("T", " "),
      c = +get("close"),
      m = get("minutes"),
      s = get("symbol");
    if (
      !s ||
      !["15", "60"].includes(m) ||
      !Number.isFinite(c) ||
      c <= 0 ||
      !t ||
      !Number.isFinite(Date.parse(t.replace(" ", "T") + "+05:30")) ||
      Date.parse(t.replace(" ", "T") + "+05:30") > Date.now()
    )
      continue;
    (groups[s + " " + m] ??= []).push({
      t,
      c,
      h: +get("high") || c,
      l: +get("low") || c,
    });
  }
  return groups;
}
function analyze(b: Candle[], lo: number, hi: number) {
  const c = b.map((x) => x.c),
    a = rsi(c, 9),
    prior = a.slice(-21, -1),
    v = a.at(-1)!,
    prev = a.at(-2)!;
  const buying =
    Math.max(...prior) >= 70 &&
    prior.filter((x) => x >= 40).length >= 12 &&
    Math.max(...c.slice(-21, -1)) > c.at(-21)! * 1.03;
  const labels = [];
  if (buying && v >= lo && v <= hi)
    labels.push(prev > hi ? "Arriving" : "Holding");
  if (
    buying &&
    v > hi &&
    v <= Math.min(60, hi + 10) &&
    v > prev &&
    a.slice(-3, -1).some((x) => x >= lo && x <= hi)
  )
    labels.push("Recovering");
  if (buying && v >= 40 && v <= 45 && prev > 45) labels.push("Fresh 40–45");
  const pivots = a
    .map((x, i) => i)
    .filter(
      (i) =>
        i >= a.length - 35 &&
        i < a.length - 2 &&
        a[i] < a[i - 1] &&
        a[i] === Math.min(...a.slice(i - 2, i + 3)),
    );
  const [x, y] = pivots.slice(-2);
  if (y >= a.length - 8 && c[y] > c[x] && a[y] < a[x])
    labels.push("Hidden bullish");
  if (v <= 45) {
    const mark = c.at(-1)!;
    for (let i = Math.max(2, b.length - 41); i < b.length - 1; i++) {
      const floor = b[i - 2].h;
      if (
        floor < b[i].l &&
        mark >= floor &&
        mark <= b[i].l &&
        b.slice(i + 1, -1).every((z) => z.l > floor)
      ) {
        labels.push("Bullish FVG");
        break;
      }
    }
  }
  return { v, prev, labels, buying };
}
export function Intra({ initial = "" }: { initial?: string }) {
  const [data, set] = useState<Record<string, Candle[]>>({}),
    [msg, say] = useState(""),
    [tf, frame] = useState("Both"),
    [lo, min] = useState(38),
    [hi, max] = useState(48),
    [end, date] = useState(""),
    [mode, filter] = useState("Matches"),
    [symbols, input] = useState(initial);
  function load(text: string, title: string) {
    const d = parse(text);
    set(d);
    date("");
    say(Object.keys(d).length ? title : "No valid completed bars found.");
  }
  async function recent() {
    say("Loading…");
    set({});
    date("");
    let csv = "symbol,bar_end,minutes,close,high,low\n",
      missing = 0;
    for (const s of new Set(
      symbols.toUpperCase().split(/[, ]+/).filter(Boolean),
    ))
      for (const m of tf === "Both" ? [15, 60] : [+tf]) {
        try {
          const resp = await fetch("/intra/" + encodeURIComponent(s) + "/" + m);
          if (resp.status === 429) {
            set(parse(csv));
            say(
              "Provider rate limit. Scan incomplete. Retry later or load a CSV.",
            );
            return;
          }
          if (!resp.ok) throw Error();
          const q = (await resp.json()).chart.result[0],
            bars = q.indicators.quote[0];
          q.timestamp.forEach((u: number, i: number) => {
            const t = new Date((u + 19800) * 1000),
              finish = new Date(t);
            finish.setUTCHours(15, 30, 0, 0);
            if (t < finish)
              csv +=
                [
                  s,
                  new Date(Math.min(+finish, +t + m * 60000))
                    .toISOString()
                    .slice(0, 19),
                  m,
                  bars.close[i],
                  bars.high[i],
                  bars.low[i],
                ].join(",") + "\n";
          });
        } catch {
          missing++;
        }
      }
    load(csv, "Recent requests · " + missing + " unavailable");
  }
  function inspect(k:string){
    const minutes=k.split(' ').at(-1)!;
    const list=Object.entries(data).filter(([name])=>name.endsWith(' '+minutes)).map(([name,values])=>({symbol:name.slice(0,-minutes.length-1),values}));
    window.NorthFlowFocus.open(charts,list,k.slice(0,-minutes.length-1),async item=>{
      const bars=item.values.filter(b=>!end||b.t.slice(0,10)<=end).map(b=>({
        label:b.t+' IST',close:b.c,time:Date.parse(b.t.replace(' ','T')+'Z')/1000
      })).sort((a,b)=>a.time-b.time);
      return new Set(bars.map(b=>b.time)).size===bars.length?bars:[];
    },{fixed:minutes+' min · IST',rsi:9,intra:true})
  }
  const rows = Object.entries(data).flatMap(([k, values]) => {
    if (tf !== "Both" && !k.endsWith(" " + tf)) return [];
    const b = values
      .filter((z) => !end || z.t.slice(0, 10) <= end)
      .sort((a, b) => a.t.localeCompare(b.t));
    if (b.length < 44 || new Set(b.map((z) => z.t)).size !== b.length)
      return [];
    return [{ k, ...analyze(b, lo, hi), last: b.at(-1)! }];
  });
  return (
    <section>
      <h2>Intraday · RSI 9</h2>
      <p>
        Completed NSE bars in IST. Check the last bar date before using a
        result.
      </p>
      <div className="tools">
        <select
          aria-label="Minutes"
          value={tf}
          onChange={(e) => frame(e.target.value)}
        >
          <option>Both</option>
          <option value="15">15 min</option>
          <option value="60">1 hour</option>
        </select>
        <input
          placeholder="NSE symbols, comma separated"
          value={symbols}
          onChange={(e) => input(e.target.value)}
        />
        <button
          disabled={!symbols.trim() || msg === "Loading…"}
          onClick={recent}
        >
          Load recent
        </button>
      </div>
      <div className="tools">
        <button
          onClick={async () =>
            load(
              await (await fetch("/examples.csv")).text(),
              "Archived examples",
            )
          }
        >
          Archived examples
        </button>
        <input
          type="file"
          accept=".csv"
          onChange={async (e) => {
            const f = e.target.files?.[0];
            if (f) load(await f.text(), "Local CSV");
          }}
        />
      </div>
      <small>
        CSV · symbol, bar_end, minutes, close, high, low · 44+ unique bars per
        series. Local files stay in this browser.
      </small>
      <div className="tools">
        <label>
          Through{" "}
          <input
            type="date"
            value={end}
            onChange={(e) => date(e.target.value)}
          />
        </label>
        Zone
        <input
          style={{ width: 65 }}
          type="number"
          value={lo}
          onChange={(e) => min(+e.target.value)}
        />
        <input
          style={{ width: 65 }}
          type="number"
          value={hi}
          onChange={(e) => max(+e.target.value)}
        />
        <select
          aria-label="Intraday setup"
          value={mode}
          onChange={(e) => filter(e.target.value)}
        >
          {[
            "Matches",
            "All series",
            "Arriving",
            "Holding",
            "Recovering",
            "Fresh 40–45",
            "Hidden bullish",
            "Bullish FVG",
          ].map((x) => (
            <option key={x}>{x}</option>
          ))}
        </select>
      </div>
      <p>
        {msg} · {rows.length} series analysed
      </p>
      <div className="chartgrid cols3">
        {Object.entries(data).map(([k, values]) => {
          if (tf !== "Both" && !k.endsWith(" " + tf)) return null;
          const b = values
            .filter((x) => !end || x.t.slice(0, 10) <= end)
            .sort((a, b) => a.t.localeCompare(b.t));
          if (
            !b.length ||
            b.length >= 44 ||
            new Set(b.map((x) => x.t)).size !== b.length
          )
            return null;
          const c = b.map((x) => x.c),
            min = Math.min(...c),
            span = Math.max(...c) - min || 1;
          return (
            <article className="gridcard" key={k}>
              <b>
                <button onClick={()=>inspect(k)}>{k} min · ₹{c.at(-1)} ⛶</button>
              </b>
              <svg width="100%" viewBox="0 0 260 70">
                <polyline
                  stroke="#41d8aa"
                  strokeWidth="2"
                  fill="none"
                  points={c
                    .map((y, i) =>
                      [
                        4 + (252 * i) / Math.max(1, c.length - 1),
                        64 - (58 * (y - min)) / span,
                      ].join(","),
                    )
                    .join(" ")}
                />
                <circle
                  cx={c.length > 1 ? 256 : 4}
                  cy={64 - (58 * (c.at(-1)! - min)) / span}
                  r="3"
                  fill="#41d8aa"
                />
              </svg>
              <small>
                {b.at(-1)!.t} · {b.length}/44 bars · Awaiting setup history
              </small>
            </article>
          );
        })}
      </div>
      <div className="table">
        <table>
          <thead>
            <tr>
              {[
                "Stock · min",
                "Bar end",
                "Close",
                "Previous RSI",
                "RSI 9",
                "Prior buying",
                "Setup",
              ].map((x) => (
                <th key={x}>{x}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows
              .filter(
                (r) =>
                  mode === "All series" ||
                  (mode === "Matches"
                    ? r.labels.length
                    : r.labels.includes(mode)),
              )
              .map((r) => (
                <tr key={r.k}>
                  {[
                    r.k,
                    r.last.t,
                    r.last.c.toFixed(2),
                    r.prev.toFixed(2),
                    r.v.toFixed(2),
                    r.buying ? "Yes" : "No",
                    r.labels.join(", ") || "—",
                  ].map((v, i) => (
                    <td key={i}>{i===0?<button onClick={()=>inspect(r.k)}>{v} ⛶</button>:v}</td>
                  ))}
                </tr>
              ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
