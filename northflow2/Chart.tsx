import { aggregate } from "./studies";
import { series as study, term } from "./signals";
import { type Settings, Controls, defaults } from "./Display";
import { asset } from "./snapshot";
import { useEffect, useRef, useState } from "react";
import {
  createChart,
  CandlestickSeries,
  HistogramSeries,
  LineSeries,
  ColorType,
  type Time,
} from "lightweight-charts";
type Bar = [string, number, number, number, number, number];
export function Chart({
  focus,
  file,
  day,
  settings,
}: {
  focus:(value:Settings,end:string)=>void;
  settings?: Settings;
  file: string | null;
  day: string;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const [range, zoom] = useState(65),
    [error, fail] = useState("");
  const [local, configure] = useState(defaults);
  const config = settings ?? local;
  const { tf } = config;
  const [end, until] = useState("");
  const [notice, hint] = useState("");
  const [legend, set] = useState("");
  useEffect(() => {
    const ac = new AbortController();
    set("");
    hint("");
    fail("");
    const chart = createChart(ref.current!, {
      autoSize: true,
      layout: {
        background: { type: ColorType.Solid, color: "#000" },
        textColor: "#a8afb7",
      },
      grid: {
        vertLines: { color: "#1a1b1d" },
        horzLines: { color: "#1a1b1d" },
      },
      timeScale: { rightOffset: 4, borderColor: "#252525" },
      rightPriceScale: { borderColor: "#252525" },
    });
    const up = "#19c692",
      down = "#ff545f";
    const candles = chart.addSeries(CandlestickSeries, {
      upColor: up,
      downColor: down,
      wickUpColor: up,
      wickDownColor: down,
      borderVisible: false,
    });
    candles
      .priceScale()
      .applyOptions({ scaleMargins: { top: 0.07, bottom: 0.22 } });
    const vol = chart.addSeries(HistogramSeries, {
      priceScaleId: "volume",
      priceFormat: { type: "volume" },
      lastValueVisible: false,
      priceLineVisible: false,
    });
    vol.priceScale().applyOptions({ scaleMargins: { top: 0.83, bottom: 0 } });
    fetch(asset(file + ".json"), { signal: ac.signal })
      .then((r) => r.json())
      .then((rows: Bar[]) => {
        if (ac.signal.aborted) return;
        rows = aggregate(
          rows.filter((r) => !end || r[0] <= end),
          tf,
        );
        if (!rows.length) throw Error();
        const series = rows.map(([t, open, high, low, close]) => ({
          time: t as Time,
          open,
          high,
          low,
          close,
        }));
        candles.setData(series);
        if (config.volume)
          vol.setData(
            series.map(({ time, open, close }, i) => ({
              time,
              value: rows[i][5] || 0,
              color: (close >= open ? up : down) + "69",
            })),
          );
        const missing: string[] = [];
        const add = (field: string, n: number, color: string, pane = 0) => {
          const t = {
            ...term(field, n),
            slow: config.slow,
            signal: config.signal,
          };
          if (!Number.isInteger(n) || n < 1 || n > 500) {
            missing.push(field + " invalid period");
            return;
          }
          const values = study(rows, t);
          const points = series.flatMap(({ time }, i) =>
            Number.isFinite(values[i]) ? [{ time, value: values[i] }] : [],
          );
          if (!points.length) {
            missing.push(field + " " + n);
            return;
          }
          chart
            .addSeries(
              LineSeries,
              {
                color,
                lineWidth: 1,
                lastValueVisible: false,
                priceLineVisible: false,
              },
              pane,
            )
            .setData(points);
        };
        for (const [field, periods, colors] of [
          ["EMA", config.ema, ["#52aafa", "#f5b255", "#c193ff"]],
          ["SMA", config.sma, ["#f77fa4", "#64d6cc", "#e2eb85"]],
        ] as const) {
          [
            ...new Set(
              periods
                .split(/[, /]+/)
                .filter(Boolean)
                .map(Number),
            ),
          ]
            .slice(0, 6)
            .forEach((n, i) => add(field, n, colors[i % 3]));
        }
        if (config.rsi) add("RSI", config.rsi, "#bd98ff", 1);
        if (config.macd) {
          const pane = chart.panes().length;
          if (
            config.fast < config.slow &&
            [config.fast, config.slow, config.signal].every(
              (v) => Number.isInteger(v) && v >= 1 && v <= 500,
            )
          ) {
            add("MACD", config.fast, "#49c7ef", pane);
            add("Signal", config.fast, "#f1a24c", pane);
          } else missing.push("MACD invalid periods");
        }
        if (missing.length) hint("Unavailable · " + missing.join(", "));
        const describe = (r: Bar) =>
          set(
            r[0] +
              "   O " +
              r[1] +
              "   H " +
              r[2] +
              "   L " +
              r[3] +
              "   C " +
              r[4] +
              "   Vol " +
              (r[5] || 0).toLocaleString("en-IN"),
          );
        describe(rows.at(-1)!);
        chart.subscribeCrosshairMove((e) =>
          describe(rows.find((r) => r[0] === e.time) ?? rows.at(-1)!),
        );
        chart.timeScale().setVisibleLogicalRange({
          from: Math.min(rows.length - 12, Math.max(0, rows.length - range)),
          to: rows.length + 3,
        });
      })
      .catch(() => {
        if (!ac.signal.aborted) fail("Chart unavailable for this session");
      });
    return () => {
      ac.abort();
      chart.remove();
    };
  }, [range, file, day, config, end]);
  return (
    <>
      <button className="focusTrigger" onClick={e=>{e.stopPropagation();focus(config,end)}}>⛶ Chart &amp; studies</button>
      {!settings && (
        <>
          <div className="chartOptions">
          <div className="tools periods">
            {["Daily","Weekly","Monthly"].map(tf=><button key={tf} className={local.tf===tf?"on":""} onClick={()=>configure({...local,tf})}>{tf}</button>)}
          </div>
          <div className="tools">
            {["1M", "3M", "6M", "1Y", "All"].map((label, i) => {
              const n = [22, 65, 130, 252, 99999][i];
              return (
                <button
                  key={label}
                  className={range === n ? "on" : ""}
                  onClick={() => zoom(n)}
                >
                  {label}
                </button>
              );
            })}
          </div>
          <details className="studyDrawer">
            <summary>Studies &amp; replay {end && " · "+end}</summary>
            <Controls value={local} set={configure} hidePeriods />
            <div className="tools">
              <label>Chart through<input type="date" value={end} max={day} onChange={e=>until(e.target.value)}/></label>
              {end && <button onClick={()=>until("")}>Latest</button>}
            </div>
          </details>
          {end && <small>Chart replay only. Metrics retain the selected session.</small>}
          </div>
        </>
      )}
      {notice && <small>{notice}</small>}
      <div className="legend">{error || legend || "Loading history…"}</div>
      <div ref={ref} className="plot" />
    </>
  );
}
