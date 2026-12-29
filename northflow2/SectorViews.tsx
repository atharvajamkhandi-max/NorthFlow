import { useEffect, useRef, useState } from "react";
import { ArrowRight, Search, X } from "lucide-react";
import { SectorIcon } from "./Display";
import type { Stock } from "./main";

export type History = Record<string, Record<string, number>>;
export function rankSectors(rows: Stock[], day: string, history: History = {}) {
  const groups = new Map<string, Stock[]>();
  for (const s of rows) {
    if (!s.macro_sector) continue;
    const a = groups.get(s.macro_sector) ?? [];
    a.push(s);
    groups.set(s.macro_sector, a);
  }
  const days = Object.keys(history)
    .filter((d) => d <= day)
    .sort()
    .slice(-10);
  return Array.from(groups, ([name, stocks]) => {
    const key = name.trim().toUpperCase(),
      priced = stocks.filter((s) => s.change != null);
    const up = priced.filter((s) => s.change! > 0).length;
    const change = priced.length
      ? priced.reduce((v, s) => v + s.change!, 0) / priced.length
      : null;
    const points = days.map((date) => ({
      date,
      score: history[date][key] ?? null,
    }));
    const score = history[day]?.[key] ?? null;
    return {
      name,
      change,
      up,
      priced: priced.length,
      count: stocks.length,
      points,
      score,
    };
  })
    .sort(
      (a, b) =>
        (b.score ?? -Infinity) - (a.score ?? -Infinity) ||
        a.name.localeCompare(b.name),
    )
    .map((s, i) => ({ ...s, rank: s.score == null ? null : i + 1 }));
}
export type Sector = ReturnType<typeof rankSectors>[number];
const delta = (n: number | null) =>
  n == null ? "—" : (n > 0 ? "+" : "") + n.toFixed(2) + "%";
const value = (n: number | null) => (n == null ? "—" : n.toFixed(1));
function HistoryChart({ sector: s }: { sector: Sector }) {
  const [active, pick] = useState(s.points.length - 1);
  if (!s.points.some((v) => v.score != null))
    return <p>No recorded sector scores for this snapshot.</p>;
  const a = s.points,
    x = (i: number) => 18 + (i * 320) / Math.max(1, a.length - 1);
  const y = (score: number) => 139 - 1.2 * score;
  const path = a
    .map((v, i) =>
      v.score == null
        ? ""
        : (a[i - 1]?.score != null ? "L" : "M") + x(i) + " " + y(v.score),
    )
    .join(" ");
  return (
    <div className="strengthPlot">
      <div className="spread">
        <b>Strength · {a.length} sessions</b>
        <span>
          {a[active].date} · {value(a[active].score)}
        </span>
      </div>
      <svg
        viewBox="0 0 374 164"
        aria-label="Sector strength out of 100"
        role="img"
      >
        {[0, 25, 50, 75, 100].map((t) => (
          <g key={t}>
            <path
              d={"M18 " + y(t) + "H338"}
              stroke="#303639"
              strokeDasharray="3 4"
            />
            <text x="349" y={y(t) + 3}>
              {t}
            </text>
          </g>
        ))}
        <path
          d={path}
          fill="none"
          stroke="#58deae"
          strokeWidth="2.5"
          strokeLinejoin="round"
        />
        {a.map((v, i) => (
          <g key={v.date} onMouseEnter={() => pick(i)} onClick={() => pick(i)}>
            {active === i && (
              <path d={"M" + x(i) + " 15v126"} stroke="#a9c6be" opacity=".55" />
            )}
            {v.score != null && (
              <circle
                cx={x(i)}
                cy={y(v.score)}
                r={active === i ? 5 : 3.5}
                fill="#60ebc0"
              >
                <title>
                  {v.date} · {value(v.score)}
                </title>
              </circle>
            )}
            <rect x={x(i) - 16} width="32" height="146" fill="transparent" />
            <text x={x(i)} textAnchor="middle" y="156">
              {v.date.slice(-2)}
            </text>
          </g>
        ))}
      </svg>
      <details>
        <summary>Session scores</summary>
        {a.map((v) => (
          <div key={v.date} className="spread">
            <span>{v.date}</span>
            <b>{value(v.score)}</b>
          </div>
        ))}
      </details>
    </div>
  );
}
function Panel({
  s,
  close,
  inspect,
}: {
  s: Sector;
  close: () => void;
  inspect: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = ref.current!;
    d.showModal();
    return () => d.close();
  }, []);
  return (
    <dialog
      className="sectorPanel"
      ref={ref}
      aria-label="Sector details"
      onCancel={close}
      onClick={(e) => {
        if (
          e.target === ref.current &&
          e.clientX < ref.current.getBoundingClientRect().left
        )
          close();
      }}
    >
      <div className="spread">
        <span className="kicker">NORTH FLOW　/　SECTOR</span>
        <button aria-label="Close sector" onClick={close}>
          <X size={18} />
        </button>
      </div>
      <h2>
        <SectorIcon name={s.name} /> {s.name}
      </h2>
      <div className="sectorFacts">
        {[
          ["Rank", s.rank ? "#" + s.rank : "—"],
          ["v3.2 strength", value(s.score)],
          ["Stocks", s.count],
          ["Mean 1D", delta(s.change)],
        ].map(([label, n]) => (
          <div key={label}>
            <small>{label}</small>
            <b>{n}</b>
          </div>
        ))}
      </div>
      <HistoryChart sector={s} />
      <p>
        {s.up} rising among {s.priced} priced stocks. Scores use the v3.2 sector
        model and the snapshot’s classification. Missing scores are left blank.
      </p>
      <button className="inspectAction" onClick={inspect}>
        Inspect sector <ArrowRight size={16} />
      </button>
    </dialog>
  );
}
export function Directory({
  items,
  selected,
  select,
  inspect,
}: {
  items: Sector[];
  selected: string;
  select: (s: string) => void;
  inspect: (s: string) => void;
}) {
  const [query, set] = useState("");
  const s = items.find((v) => v.name === selected);
  const matches = items.filter((v) =>
    v.name.toLowerCase().includes(query.trim().toLowerCase()),
  );
  return (
    <>
      <div className="sectorHead spread">
        <label>
          <Search size={15} />
          <input
            aria-label="Find sector"
            value={query}
            placeholder="Find a sector"
            onChange={(e) => set(e.target.value)}
          />
        </label>
        <small>
          {items.some((v) => v.rank)
            ? "Ranked by v3.2 strength · out of 100"
            : "Sector scores unavailable for this session"}
          　·　{matches.length} sectors
        </small>
      </div>
      <div className="sectors">
        {matches.map((v) => (
          <button
            key={v.name}
            className="sectorTile"
            onClick={() => select(v.name)}
          >
            <b>
              <SectorIcon name={v.name} />
              {v.name}
            </b>
            <span
              className={
                "dayMove " +
                (v.change == null ? "" : v.change < 0 ? "red" : "green")
              }
            >
              {delta(v.change)}
            </span>
            <div className="spread">
              <span>{v.rank ? "#" + v.rank + "　v3.2" : "Unranked"}</span>
              <b>{value(v.score)}</b>
            </div>
            {v.score != null && <progress value={v.score} max={100} />}
            <small>
              {v.up} rising · {v.priced} priced · {v.count} stocks
            </small>
          </button>
        ))}
      </div>
      {!matches.length && <p>No matching sectors.</p>}
      {s && (
        <Panel s={s} close={() => select("")} inspect={() => inspect(s.name)} />
      )}
    </>
  );
}
