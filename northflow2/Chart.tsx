import { aggregate, rsi } from "./studies";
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
export function Chart({ file, day }: { file: string | null; day: string }) {
  const ref = useRef<HTMLDivElement>(null);
  const [range, zoom] = useState(65),
    [ema, show] = useState(true),
    [error, fail] = useState("");
  const [tf, frame] = useState("Daily"),
    [end, until] = useState(""),
    [osc, toggle] = useState(false),
    [pair, periods] = useState("20/50");
  const [legend, set] = useState("");
  useEffect(() => {
    const ac = new AbortController();
    set("");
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
        vol.setData(
          series.map(({ time, open, close }, i) => ({
            time,
            value: rows[i][5] || 0,
            color: (close >= open ? up : down) + "69",
          })),
        );
        if (osc) {
          const values = rsi(
            rows.map((r) => r[4]),
            14,
          );
          const line = chart.addSeries(
            LineSeries,
            { color: "#bc99ff", lineWidth: 2, priceLineVisible: false },
            1,
          );
          line.setData(
            series.flatMap(({ time }, i) =>
              Number.isFinite(values[i]) ? [{ time, value: values[i] }] : [],
            ),
          );
          for (const price of [40, 60, 80])
            line.createPriceLine({
              price,
              color: "#505050",
              lineWidth: 1,
              axisLabelVisible: false,
            });
          chart.panes()[1].setHeight(110);
        }
        if (ema)
          for (const n of pair.split("/").map(Number)) {
            let v = series[0].close;
            chart
              .addSeries(LineSeries, {
                color: n === +pair.split("/")[0] ? "#23caff" : "#ffab42",
                lineWidth: 1,
                priceLineVisible: false,
                lastValueVisible: false,
                crosshairMarkerVisible: false,
              })
              .setData(
                series.map(({ time, close }) => ({
                  time,
                  value: (v += (2 * (close - v)) / (n + 1)),
                })),
              );
          }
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
          from: Math.max(0, rows.length - range),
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
  }, [range, ema, file, day, tf, end, osc, pair]);
  return (
    <>
      <div className="tools">
        <select
          aria-label="Interval"
          value={tf}
          onChange={(e) => frame(e.target.value)}
        >
          {["Daily", "Weekly", "Monthly"].map((x) => (
            <option key={x}>{x}</option>
          ))}
        </select>
        <button className={osc ? "on" : ""} onClick={() => toggle(!osc)}>
          RSI 14
        </button>
        <select
          aria-label="EMA periods"
          value={pair}
          onChange={(e) => periods(e.target.value)}
        >
          {["20/50", "9/21", "9/15", "21/50", "50/200"].map((x) => (
            <option key={x}>{x}</option>
          ))}
        </select>
        <label>
          Chart through{" "}
          <input
            type="date"
            value={end}
            max={day}
            onChange={(e) => until(e.target.value)}
          />
        </label>
        {end && <button onClick={() => until("")}>Latest</button>}
      </div>
      {end && (
        <small>
          Chart replay only. Market metrics retain the selected session.
        </small>
      )}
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
        <button onClick={() => show(!ema)} aria-pressed={ema}>
          {ema ? "✓ " : ""}
          EMA {pair}
        </button>
      </div>
      <div className="legend">{error || legend || "Loading history…"}</div>
      <div ref={ref} className="plot" />
    </>
  );
}
