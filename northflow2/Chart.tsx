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
    fetch("/data/" + file + ".json?session=" + day, { signal: ac.signal })
      .then((r) => r.json())
      .then((rows: Bar[]) => {
        if (ac.signal.aborted) return;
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
        if (ema)
          for (const n of [20, 50]) {
            let v = series[0].close;
            chart
              .addSeries(LineSeries, {
                color: n === 20 ? "#23caff" : "#ffab42",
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
        chart
          .timeScale()
          .setVisibleLogicalRange({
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
  }, [range, ema, file, day]);
  return (
    <>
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
          <span style={{ color: "#23caff" }}>EMA 20</span> /{" "}
          <span style={{ color: "#ffab42" }}>50</span>
        </button>
      </div>
      <div className="legend">{error || legend || "Loading history…"}</div>
      <div ref={ref} className="plot" />
    </>
  );
}
