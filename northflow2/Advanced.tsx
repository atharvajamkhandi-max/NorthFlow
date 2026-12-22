/// <reference types="vite/client" />
import { useState, useEffect } from "react";
import { asset } from "./snapshot";
import template from "../dashboard/assets/signal_desk.html?raw";
import js from "../dashboard/assets/signal_desk.js?raw";
import mark from "../dashboard/assets/company_mark.js?raw";
import store from "../dashboard/assets/watch_store.js?raw";
import engine from "../dashboard/assets/lightweight-charts.standalone.production.js?raw";
type Stock = {
  symbol: string;
  file: string | null;
  breakout: number;
  volume_ratio: number | null;
  reason: string | null;
  Daily?: number;
  stock_strength_score?: number | null;
  rs_20d?: number | null;
};
export function Advanced({
  rows,
  day,
  symbol,
}: {
  rows: Stock[];
  day: string;
  symbol: string;
}) {
  const [html, show] = useState(""),
    [group, choose] = useState("Leaders"),
    [start, page] = useState(0);
  const ranked = rows
    .filter((r) => r.file && r.stock_strength_score != null)
    .sort(
      (a, b) =>
        b.stock_strength_score! - a.stock_strength_score! ||
        (b.rs_20d ?? -Infinity) - (a.rs_20d ?? -Infinity) ||
        a.symbol.localeCompare(b.symbol),
    );
  const groups: Record<string, Stock[]> = {
    Leaders: ranked,
    Breakouts: ranked.filter((r) => r.breakout),
    Volume: ranked
      .filter((r) => Number(r.volume_ratio) > 1)
      .sort((a, b) => b.volume_ratio! - a.volume_ratio!),
    Setups: ranked
      .filter((r) => r.reason === "Qualified")
      .sort((a, b) => (b.Daily ?? 0) - (a.Daily ?? 0)),
    Filtered: rows.filter((r) => r.file),
  };
  const pool = groups[group],
    offset = start >= pool.length ? 0 : start;
  const focus = pool.find((r) => r.symbol === symbol);
  const ordered = focus && group === "Leaders" ? [focus, ...pool.filter(r => r !== focus)] : pool;
  const batch = ordered.slice(offset, offset + 12);
  const ids = batch.map((r) => r.symbol).join("|");
  useEffect(() => {
    const c = new AbortController();
    show("");
    if (!ids) return;
    Promise.all(
      batch.map(async (r) => {
        const res = await fetch(asset(r.file + ".json"), { signal: c.signal });
        if (!res.ok) throw Error();
        return [r.symbol, await res.json()];
      }),
    )
      .then((entries) => {
        if (c.signal.aborted) return;
        const payload = {
          bars: Object.fromEntries(entries),
          names: Object.fromEntries(
            batch.map((r) => [r.symbol, { ...r, is_breakout_20d: r.breakout }]),
          ),
          date: day,
          title: "Stock desk",
          mode: "dark",
          inlineHeading: false,
          lists: { [group]: batch.map((r) => r.symbol) },
        };
        show(
          template
            .replace(
              "<!-- CHART_ENGINE -->",
              () => "<script>" + engine + "</script>",
            )
            .replace("/* DESK_SCRIPT */", () => [mark, store, js].join("\n"))
            .replace("/* DESK_DATA */", () =>
              JSON.stringify(payload).replaceAll("<", "\\u003c"),
            ),
        );
      })
      .catch(() => {
        if (!c.signal.aborted) show("error");
      });
    return () => c.abort();
  }, [ids, day, group]);
  return (
    <>
      <div className="tools">
        {Object.keys(groups).map((g) => (
          <button
            className={group === g ? "on" : ""}
            key={g}
            onClick={() => {
              page(0);
              choose(g);
            }}
          >
            {g}
          </button>
        ))}
        <button disabled={!offset} onClick={() => page(offset - 12)}>
          Previous
        </button>
        {pool.length ? offset + 1 : 0}–{Math.min(offset + 12, pool.length)} of{" "}
        {pool.length}
        <button
          disabled={offset + 12 >= pool.length}
          onClick={() => page(offset + 12)}
        >
          Next
        </button>
      </div>
      {!ids ? (
        <p>No ranked stocks. Use Filtered for archived charts.</p>
      ) : !html ? (
        <p>Loading charts…</p>
      ) : html === "error" ? (
        <p>Chart files unavailable.</p>
      ) : (
        <iframe
          title="Advanced chart terminal"
          srcDoc={html}
          style={{ height: 808, width: "100%", border: 0 }}
        />
      )}
    </>
  );
}
