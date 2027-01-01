(() => {
  const key = "northflow.chart.focus.v1";
  function indicators(rows, n, rsi = false) {
    let avg = rows[0].close,
      u = 0,
      d = 0;
    return rows
      .map(({ close, time }, i) => {
        if (!rsi) {
          avg += ((close - avg) * 2) / (n + 1);
          return i < n - 1 ? null : { time, value: avg };
        }
        if (!i) return null;
        const delta = close - rows[i - 1].close,
          k = 1 / Math.min(i, n);
        u += (Math.max(delta, 0) - u) * k;
        d += (Math.max(-delta, 0) - d) * k;
        return i < n ? null : { time, value: u + d ? (100 * u) / (u + d) : 50 };
      })
      .filter(Boolean);
  }
  function group(rows, tf) {
    if (tf === "Daily") return rows;
    const groups = new Map();
    for (const b of rows) {
      const t = new Date(b.time);
      t.setUTCDate(t.getUTCDate() - ((t.getUTCDay() + 6) % 7));
      const id =
        tf === "Monthly" ? b.time.slice(0, 7) : t.toISOString().slice(0, 10);
      const old = groups.get(id);
      groups.set(
        id,
        old
          ? {
              ...b,
              open: old.open,
              high: Math.max(old.high, b.high),
              low: Math.min(old.low, b.low),
              volume: old.volume + b.volume,
            }
          : b,
      );
    }
    return [...groups.values()];
  }
  const css = `
 :host{color-scheme:dark;font:13px system-ui;color:#dae0e9}
 *{box-sizing:border-box}
 dialog{background:#000;border:1px solid #34363b;color:#dde2ec;padding:0;width:92vw;height:84dvh;max-width:none;max-height:none;border-radius:12px;margin:auto}
 dialog.full,dialog:fullscreen{width:100vw;height:100dvh;border-radius:0}
 dialog::backdrop{background:#000b}
 .shell{height:100%;display:flex;flex-direction:column}
 header,form,footer,.info{display:flex;align-items:center;gap:6px;flex-wrap:wrap;padding:6px 10px;border-bottom:1px solid #25262a}
 button,input,select{font:inherit;color:inherit;background:#090a0b;border:1px solid #303238;border-radius:6px;padding:6px 9px;cursor:pointer}
 input{cursor:text;width:145px} input[type=number]{width:68px}
 button:hover,button.active{color:#72efc8;background:#10201c;border-color:#275345}
 strong{font-size:15px;margin-right:6px} .space{flex:1}
 form{background:#0b0c0e}form[hidden],aside[hidden]{display:none}
 .info{font:12px ui-monospace,monospace;min-height:30px;gap:12px}
 .body{display:flex;flex:1;min-height:0} .plot{flex:1;min-width:0;position:relative}
 aside{width:clamp(195px,18vw,300px);border-left:1px solid #27282c;display:flex;flex-direction:column}
 aside input{width:100%;border:0;border-radius:0;padding:12px}
 .list{overflow:auto;flex:1}
 .list button{width:100%;border:0;border-bottom:1px solid #1c1d21;border-radius:0;text-align:left;display:flex;justify-content:space-between;padding:10px;gap:5px;font-variant-numeric:tabular-nums}
 footer{border-top:1px solid #25262a;border-bottom:none}a,small{color:#a9b3bf}
 output{color:#ffc775} .status{position:absolute;top:30%;text-align:center;width:100%;color:#b6bac1}
 @media(max-width:720px),(max-height:520px){dialog{width:100vw;height:100dvh;border-radius:0}aside{position:absolute;right:0;top:70px;bottom:40px;background:#080808;z-index:5}button,select{padding:4px 6px}.info{gap:5px;font-size:11px}header,footer,form{padding:4px}.hint{display:none}.shell{overflow:auto}.body{min-height:180px}}
 `;
  let current;
  function open(lw, items, symbol, load, options = {}) {
    current?.();
    const storageKey = key + (options.intra ? ".intra" : "");
    const host = document.createElement("div");
    document.body.append(host);
    const shadow = host.attachShadow({ mode: "open" });
    shadow.innerHTML = `<style>${css}</style><dialog aria-label="Stock chart"><div class="shell">
  <header><strong></strong><button title="Previous stock (↑)">↑</button><button title="Next stock (↓)">↓</button>
  <select aria-label="Timeframe"><option>Daily</option><option>Weekly</option><option>Monthly</option></select>
  <button>Indicators</button><div class="space"></div><button>List</button><button>Expand</button><button aria-label="Close chart">✕</button></header>
  <form hidden><label>EMA <input placeholder="9,15,50,200" title="Comma-separated periods"></label>
  <label>RSI <input type="number" min="0" step="1" required></label>
  <label>RSI SMA <input type="number" min="0" step="1" required></label>
  <button>Apply</button><small>Blank EMA or 0 RSI / SMA hides it</small><output></output></form>
  <div class="info"></div><div class="body"><div class="plot"></div><aside><input type=search placeholder="Find in list" aria-label="Find in list"><div class="list"></div></aside></div>
  <footer><button>1M</button><button>3M</button><button>6M</button><button>1Y</button><button>All</button><div class="space"></div><small class="hint"></small><a href="https://www.tradingview.com/" target="_blank" rel="noopener">TradingView™</a></footer></div></dialog>`;
    const $ = (s) => shadow.querySelector(s),
      dlg = $("dialog"),
      plot = $(".plot"),
      form = $("form"),
      tf = $("select"),
      side = $("aside"),
      list = $(".list");
    const [prev, next, edit, toggle, expand, close] =
      shadow.querySelectorAll("header button");
    const [ema, rsi, smooth] = form.querySelectorAll("input");
    let prefs = {
      ema: options.ema ?? "9,15,50",
      rsi: options.rsi ?? 14,
      smooth: 14,
    };
    try {
      prefs = {
        ...prefs,
        ...JSON.parse(localStorage.getItem(storageKey) || "{}"),
      };
    } catch {}
    ema.value = prefs.ema;
    rsi.value = prefs.rsi;
    smooth.value = prefs.smooth;
    if (options.fixed)
      tf.replaceChildren(new Option(options.fixed, options.fixed));
    tf.disabled = !!options.fixed;
    if (!options.fixed) tf.value = options.tf || "Daily";
    let chart,
      request,
      rows = [],
      pos = Math.max(
        0,
        items.findIndex((i) => i.symbol === symbol),
      ),
      range = 2;
    const mobile = () => innerWidth < 721 || innerHeight < 521;
    side.hidden = mobile() || items.length < 2;
    prev.disabled = next.disabled = toggle.disabled = items.length < 2;
    function destroy() {
      request?.abort();
      chart?.remove();
      chart = null;
    }
    const scroll = document.documentElement.style.overflow;
    document.documentElement.style.overflow = "hidden";
    function quit() {
      if (document.fullscreenElement === host) document.exitFullscreen().catch(()=>{});
      destroy();
      dlg.close();
      host.remove();
      document.documentElement.style.overflow = scroll;
      current = null;
    }
    current = quit;
    close.onclick = quit;
    dlg.oncancel = (e) => {
      e.preventDefault();
      quit();
    };
    edit.onclick = () => {
      form.hidden = !form.hidden;
      edit.classList.toggle("active", !form.hidden);
    };
    toggle.onclick = () => {
      side.hidden = !side.hidden;
      highlight();
    };
    expand.onclick = async () => {
      if (
        document.fullscreenElement === host ||
        shadow.fullscreenElement === dlg
      ) {
        await document.exitFullscreen();
        return;
      }
      if (
        !dlg.classList.contains("full") &&
        host.requestFullscreen &&
        document.fullscreenEnabled
      ) {
        try {
          await host.requestFullscreen();
          // Move the dialog above the fullscreen host in the browser top layer.
          if (!host.isConnected) return;
          dlg.close();
          dlg.showModal();
          dlg.classList.add("full");
          expand.textContent = "Restore";
          return;
        } catch {}
      }
      expand.textContent = dlg.classList.toggle("full") ? "Restore" : "Expand";
    };
    host.onfullscreenchange = () => {
      if (!document.fullscreenElement) {
        dlg.classList.remove("full");
        expand.textContent = "Expand";
      }
    };
    function highlight() {
      list.querySelector(".active")?.classList.remove("active");
      const node = list.querySelector('[data-index="' + pos + '"]');
      node?.classList.add("active");
      node?.scrollIntoView({ block: "nearest" });
    }
    function renderList() {
      const frag = document.createDocumentFragment(),
        q = $("aside input").value.trim().toUpperCase();
      items.forEach((item, i) => {
        if (!item.symbol.toUpperCase().includes(q)) return;
        const btn = document.createElement("button"),
          val = document.createElement("span");
        btn.textContent = item.symbol;
        btn.dataset.index = i;
        if (Number.isFinite(item.change)) {
          val.textContent =
            (item.change > 0 ? "+" : "") + item.change.toFixed(2) + "%";
          val.style.color = item.change >= 0 ? "#21cea3" : "#ff6474";
        } else if (Number.isFinite(item.close))
          val.textContent = item.close.toFixed(2);
        btn.append(val);
        btn.onclick = () => {
          if (mobile()) side.hidden = true;
          select(i);
        };
        frag.append(btn);
      });
      list.replaceChildren(frag);
      highlight();
    }
    $("aside input").oninput = renderList;
    function step(dir) {
      select((pos + dir + items.length) % items.length);
    }
    prev.onclick = () => step(-1);
    next.onclick = () => step(1);
    dlg.onkeydown = (e) => {
      e.stopPropagation();
      if (e.target.matches("input,select")) return;
      if (["ArrowUp", "ArrowDown"].includes(e.key)) {
        e.preventDefault();
        step(e.key === "ArrowUp" ? -1 : 1);
      }
    };
    function message(text) {
      plot.replaceChildren();
      const el = document.createElement("span");
      el.className = "status";
      el.textContent = text;
      plot.append(el);
    }
    async function select(i) {
      destroy();
      pos = i;
      rows = [];
      highlight();
      const item = items[i];
      $("strong").textContent = item.symbol + " · NSE";
      $(".info").textContent = "";
      $(".hint").textContent = "";
      message("Loading history…");
      const ac = (request = new AbortController());
      try {
        const data = await load(item, ac.signal);
        if (ac.signal.aborted) return;
        rows = data.map((b) =>
          Array.isArray(b)
            ? {
                time: b[0],
                open: b[1],
                high: b[2],
                low: b[3],
                close: b[4],
                volume: b[5],
              }
            : { ...b, time: b.time ?? b.date },
        );
        if (!rows.length) throw Error();
        draw();
      } catch {
        if (!ac.signal.aborted) {
          chart?.remove();
          chart = null;
          message("No chart history for this stock");
        }
      }
    }
    const ranges = [...shadow.querySelectorAll("footer button")];
    function zoom(i) {
      range = i;
      ranges.forEach((b, j) => b.classList.toggle("active", i === j));
      if (!chart || !rows.length) return;
      const bars = options.fixed ? rows : group(rows, tf.value);
      const n = bars.length;
      const periods =
        tf.value === "Weekly"
          ? [5, 13, 26, 52]
          : tf.value === "Monthly"
            ? [1, 3, 6, 12]
            : [22, 65, 130, 252];
      chart
        .timeScale()
        .setVisibleLogicalRange({
          from: Math.max(0, n - (periods[i] ?? n)),
          to: n + 3,
        });
    }
    if (options.intra) {
      range = 4;
      ranges
        .slice(0, 4)
        .forEach((b, i) => (b.textContent = [22, 65, 130, 252][i] + " bars"));
    }
    ranges.forEach((b, i) => (b.onclick = () => zoom(i)));
    tf.onchange = () => draw();
    form.onsubmit = (e) => {
      e.preventDefault();
      const ns = [
        ...new Set(
          ema.value
            .split(/[, /]+/)
            .filter(Boolean)
            .map(Number),
        ),
      ];
      if (ns.some((n) => !Number.isSafeInteger(n) || n < 1) || ns.length > 10) {
        $("output").textContent = "Enter up to 10 positive whole periods";
        return;
      }
      $("output").textContent = "";
      prefs = { ema: ns.join(","), rsi: +rsi.value, smooth: +smooth.value };
      try {
        localStorage.setItem(storageKey, JSON.stringify(prefs));
      } catch {}
      draw();
    };
    function draw() {
      if (!rows.length) return;
      chart?.remove();
      plot.replaceChildren();
      const bars = options.fixed ? rows : group(rows, tf.value);
      const up = "#16c59a",
        down = "#ff485c",
        grid = { color: "#191b20" };
      chart = lw.createChart(plot, {
        autoSize: true,
        layout: {
          background: { type: "solid", color: "#050506" },
          textColor: "#aab2bf",
          fontSize: 11,
          panes: { separatorColor: "#303238", enableResize: true },
        },
        grid: { vertLines: grid, horzLines: grid },
        crosshair: { mode: lw.CrosshairMode.Normal },
        rightPriceScale: { minimumWidth: 66 },
        timeScale: {
          timeVisible: !!options.intra,
          secondsVisible: false,
          rightOffset: 4,
        },
      });
      if (options.intra)
        chart
          .addSeries(lw.LineSeries, { color: up, lineWidth: 2 })
          .setData(bars.map((b) => ({ time: b.time, value: b.close })));
      else
        chart
          .addSeries(lw.CandlestickSeries, {
            upColor: up,
            downColor: down,
            wickUpColor: up,
            wickDownColor: down,
            borderVisible: false,
          })
          .setData(bars);
      const volume = bars
        .filter((b) => Number.isFinite(b.volume))
        .map((b) => ({
          time: b.time,
          value: b.volume,
          color: (b.close >= b.open ? up : down) + "92",
        }));
      if (volume.length)
        chart
          .addSeries(
            lw.HistogramSeries,
            {
              priceFormat: { type: "volume" },
              priceLineVisible: false,
              lastValueVisible: false,
            },
            1,
          )
          .setData(volume);
      const studies = [],
        missing = [];
      function line(name, points, color, pane = 0) {
        if (!points.length) {
          missing.push(name);
          return;
        }
        const s = chart.addSeries(
          lw.LineSeries,
          {
            color,
            lineWidth: 1,
            lastValueVisible: false,
            priceLineVisible: false,
          },
          pane,
        );
        s.setData(points);
        studies.push({
          name,
          color,
          values: new Map(points.map((p) => [p.time, p.value])),
        });
        return s;
      }
      const colors = [
        "#9866ff",
        "#ff852d",
        "#d3c7f5",
        "#46c8ff",
        "#f0d469",
        "#ff75b7",
        "#6cecb8",
        "#beaf83",
        "#e5ffe5",
        "#5991fd",
      ];
      prefs.ema
        .split(",")
        .filter(Boolean)
        .forEach((n, i) => line("EMA " + n, indicators(bars, +n), colors[i]));
      const panel = volume.length ? 2 : 1;
      if (prefs.rsi) {
        const points = indicators(bars, prefs.rsi, true);
        const s = line("RSI " + prefs.rsi, points, "#b489ff", panel);
        if (s) {
          s.priceScale().applyOptions({
            scaleMargins: { top: 0.02, bottom: 0.02 },
          });
          s.applyOptions({
            autoscaleInfoProvider: () => ({
              priceRange: { minValue: 0, maxValue: 100 },
            }),
          });
          for (const price of [20, 40, 60, 80])
            s.createPriceLine({
              price,
              color: "#514961",
              lineWidth: 1,
              lineStyle: 2,
              axisLabelVisible: false,
            });
          const n = prefs.smooth;
          if (n) {
            let sum = 0;
            line(
              "SMA " + n,
              points
                .map(({ time, value }, i) => {
                  sum += value - (points[i - n]?.value ?? 0);
                  return { time, value: sum / n };
                })
                .slice(n - 1),
              "#25bcf6",
              panel,
            );
          }
        }
      }
      chart
        .panes()
        .forEach((p, i) =>
          p.setStretchFactor(i === 0 ? 6 : i === panel ? 2.5 : 1.4),
        );
      $(".hint").textContent = missing.length
        ? "More bars needed · " + missing.join(", ")
        : bars.length + " bars · ↑ ↓ change stock";
      const lookup = new Map(bars.map((b) => [b.time, b]));
      function legend(time) {
        const b = lookup.get(time) ?? bars.at(-1),
          info = $(".info");
        if (options.intra) info.textContent = b.label + "   Close " + b.close;
        else
          info.textContent =
            b.time +
            "   O " +
            b.open +
            "   H " +
            b.high +
            "   L " +
            b.low +
            "   C " +
            b.close +
            "   Vol " +
            (b.volume?.toLocaleString("en-IN") ?? "—");
        for (const { name, color, values } of studies) {
          const s = document.createElement("span");
          s.style.color = color;
          s.textContent = name + " " + (values.get(b.time)?.toFixed(2) ?? "—");
          info.append(s);
        }
      }
      legend();
      chart.subscribeCrosshairMove((e) => legend(e.time));
      zoom(range);
    }
    dlg.showModal();
    renderList();
    select(pos);
  }
  function attach(target, symbol, items, load, options) {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = "⛶  Chart & studies";
    button.style.cssText =
      "position:absolute;right:70px;top:4px;z-index:6;border:1px solid #454549;border-radius:5px;background:#080808e6;color:#f3f3f3;font:11px system-ui;padding:4px 7px;cursor:pointer";
    target.style.position = "relative";
    target.append(button);
    button.onclick = (e) => {
      e.stopPropagation();
      open(window.LightweightCharts, items, symbol, load, options);
    };
  }
  window.NorthFlowFocus = { open, attach };
})();
