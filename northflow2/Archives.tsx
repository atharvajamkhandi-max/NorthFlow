import { useState, useEffect } from "react";
import { asset } from "./snapshot";
type Row = Record<string, any>;
async function unpack(name: string, signal: AbortSignal) {
  const r = await fetch(asset(name + ".bin"), { signal });
  if (!r.ok || !r.body) throw Error();
  const { columns, data } = await new Response(
    r.body.pipeThrough(new DecompressionStream("gzip")),
  ).json();
  return data.map((a: any[]) =>
    Object.fromEntries(columns.map((k: string, i: number) => [k, a[i]])),
  ) as Row[];
}
function csv(rows: Row[]) {
  if (!rows.length) return;
  const fields = Object.keys(rows[0]);
  const esc = (x: any) =>
    '"' +
    (typeof x === "string" && /^[=+@-]/.test(x) ? "'" : "") +
    String(x ?? "").replaceAll('"', '""') +
    '"';
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob(
      [
        [
          fields.map(esc).join(","),
          ...rows.map((r) => fields.map((f) => esc(r[f])).join(",")),
        ].join("\r\n"),
      ],
      { type: "text/csv" },
    ),
  );
  a.download = "north-flow-history.csv";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1500);
}
function Table({ rows }: { rows: Row[] }) {
  const [page, go] = useState(0);
  if (!rows.length) return <p>No matching observations.</p>;
  const fields = Object.keys(rows[0]),
    end = Math.ceil(rows.length / 50) - 1,
    i = Math.min(page, end);
  return (
    <>
      <div className="tools">
        {rows.length.toLocaleString()} records
        <button disabled={!i} onClick={() => go(i - 1)}>
          Previous
        </button>
        {i + 1} / {end + 1}
        <button disabled={i >= end} onClick={() => go(i + 1)}>
          Next
        </button>
        <button onClick={() => csv(rows)}>Export records</button>
      </div>
      <section className="table">
        <table>
          <thead>
            <tr>
              {fields.map((k) => (
                <th key={k}>{k.replaceAll("_", " ")}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.slice(50 * i, 50 * i + 50).map((row, j) => (
              <tr key={j}>
                {fields.map((k) => (
                  <td key={k}>
                    {typeof row[k] === "number"
                      ? +row[k].toFixed(4)
                      : String(row[k] ?? "—")}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </>
  );
}
function options(items: string[]) {
  return items.map((x) => <option key={x}>{x}</option>);
}
function Signals({ rows }: { rows: Row[] }) {
  const [origin, set] = useState("Recorded"),
    [theme, sector] = useState(""),
    [screen, select] = useState(""),
    [n, horizon] = useState("20"),
    [search, find] = useState("");
  const pool = rows.filter((r) => r.source === origin);
  const filtered = pool.filter((r) => !theme || r.theme === theme);
  const groups = new Map<string, Row[]>();
  for (const r of filtered) {
    if (!groups.has(r.screen)) groups.set(r.screen, []);
    groups.get(r.screen)!.push(r);
  }
  const card = Array.from(groups, ([name, group]) => {
    const v = group
      .map((r) => r["peak" + n])
      .filter(Number.isFinite)
      .sort((a, b) => a - b);
    const hit = (x: number) =>
      v.length ? (100 * v.filter((y) => y >= x).length) / v.length : null;
    return {
      screen: name,
      signals: group.length,
      priced: v.length,
      pending: group.filter((r) => r["status" + n] === "Pending").length,
      "5% hit rate": hit(5),
      "7% hit rate": hit(7),
      "median peak %": v.length
        ? (v[Math.floor(v.length / 2)] + v[Math.floor((v.length - 1) / 2)]) / 2
        : null,
    };
  });
  return (
    <>
      <div className="tools">
        <select
          value={origin}
          onChange={(e) => {
            set(e.target.value);
            sector("");
            select("");
          }}
        >
          {options([...new Set(rows.map((r) => r.source))])}
        </select>
        <select
          value={theme}
          onChange={(e) => {
            sector(e.target.value);
            select("");
          }}
        >
          <option value="">All themes</option>
          {options(
            [...new Set(pool.map((r) => r.theme).filter(Boolean))].sort(),
          )}
        </select>
        <select value={n} onChange={(e) => horizon(e.target.value)}>
          <option value="15">15 sessions</option>
          <option value="20">20 sessions</option>
        </select>
        <a href={asset("filter_replay.csv")}>Filter comparison CSV</a>
      </div>
      <p>
        Peak returns use subsequent highs. Replays use current membership and
        overlap. Costs excluded.
      </p>
      <Table rows={card} />
      <div className="tools">
        <select onChange={(e) => select(e.target.value)} value={screen}>
          <option value="">All screens</option>
          {options([...groups.keys()])}
        </select>
        <input
          placeholder="Find symbol"
          value={search}
          onChange={(e) => find(e.target.value)}
        />
      </div>
      <Table
        key={screen + theme + origin + search}
        rows={filtered
          .filter(
            (r) =>
              (!screen || r.screen === screen) &&
              r.symbol.includes(search.toUpperCase()),
          )
          .sort((a, b) => b.date.localeCompare(a.date))}
      />
    </>
  );
}
export function Archives({ day }: { day: string }) {
  const [meta, load] = useState<Row | null>(),
    [view, tab] = useState("Decision history"),
    [kind, type] = useState("STOCK"),
    [query, search] = useState(""),
    [selected, pick] = useState(""),
    [days, period] = useState(0),
    [changes, toggle] = useState(false),
    [state, set] = useState<{ key: string; rows: Row[] | null }>();
  useEffect(() => {
    fetch(asset("archive.json"))
      .then((r) => r.json())
      .then((d) => load(d.day === day ? d : null))
      .catch(() => load(null));
  }, [day]);
  const entities: Row[] = meta?.entities || [],
    choices = entities.filter(
      (r) =>
        r.entity_type === kind &&
        (r.entity_id + " " + r.entity_name)
          .toLowerCase()
          .includes(query.toLowerCase()),
    );
  const item = choices.find((r) => r.entity_id === selected) || choices[0];
  const decision = view === "Decision history",
    key = !meta
      ? ""
      : decision
        ? item
          ? "ledger-" + Math.floor(item.entity_key / 128)
          : ""
        : view === "Predictions"
          ? "predictions"
          : view === "Outcomes"
            ? "matured"
            : "signals";
  useEffect(() => {
    if (!key) return;
    const c = new AbortController();
    unpack(key, c.signal)
      .then((rows) => set({ key, rows }))
      .catch(() => {
        if (!c.signal.aborted) set({ key, rows: null });
      });
    return () => c.abort();
  }, [key]);
  if (!meta)
    return (
      <p>
        {meta === null
          ? "Archive unavailable for this session."
          : "Loading archive…"}
      </p>
    );
  const rows = state?.key === key ? state.rows : undefined;
  const history =
    decision && rows
      ? rows.filter((r) => r.entity_key === item?.entity_key).slice(-days)
      : [];
  return (
    <>
      <div className="tools">
        {["Decision history", "Predictions", "Outcomes", "Signal history"].map(
          (x) => (
            <button
              className={x === view ? "on" : ""}
              key={x}
              onClick={() => {
                tab(x);
                search("");
              }}
            >
              {x}
            </button>
          ),
        )}
      </div>
      {decision ? (
        <>
          <p>
            {meta.total.toLocaleString()} recorded decisions · {meta.first}{" "}
            through {meta.last} · Missing sessions are left blank.
          </p>
          <div className="tools">
            <select
              value={kind}
              onChange={(e) => {
                type(e.target.value);
                search("");
                pick("");
              }}
            >
              {options([...new Set(entities.map((r) => r.entity_type))])}
            </select>
            <input
              placeholder="Symbol or industry"
              value={query}
              onChange={(e) => {
                search(e.target.value);
                pick("");
              }}
            />
            <select
              aria-label="Entity"
              style={{ maxWidth: 260 }}
              value={item?.entity_id ?? ""}
              onChange={(e) => pick(e.target.value)}
            >
              {options(choices.map((r) => r.entity_id))}
            </select>
            <select onChange={(e) => period(+e.target.value)} value={days}>
              <option value="0">All observations</option>
              {[20, 60, 120, 252].map((n) => (
                <option key={n} value={n}>
                  {n} observations
                </option>
              ))}
            </select>
            <button
              className={changes ? "on" : ""}
              onClick={() => toggle(!changes)}
            >
              Rating changes only
            </button>
          </div>
          {item && <h3>{item.entity_name}</h3>}
        </>
      ) : (
        view !== "Signal history" && (
          <>
            <p>
              Forward validation through {meta.forward} · {meta.gate.reason}
            </p>
            <details>
              <summary>Validation scorecard and promotion policy</summary>
              {Object.entries(meta.score).map(([k, v]) => (
                <p key={k}>
                  {k.replaceAll("_", " ")} · {String(v)}
                </p>
              ))}
            </details>
            <input
              placeholder="Find industry or ticker"
              onChange={(e) => search(e.target.value)}
              value={query}
            />
          </>
        )
      )}
      {!key ? (
        <p>No matching entity.</p>
      ) : rows === undefined ? (
        <p>Loading records…</p>
      ) : rows === null ? (
        <p>Records unavailable. Retry after refreshing.</p>
      ) : decision ? (
        <Table
          key={item?.entity_id + days + changes}
          rows={history
            .filter(
              (r, i) =>
                !changes ||
                (i > 0 && history[i - 1].rating_action !== r.rating_action),
            )
            .reverse()}
        />
      ) : view === "Signal history" ? (
        <Signals rows={rows} />
      ) : (
        <Table
          key={view + query}
          rows={rows.filter((r) =>
            (r.industry + " " + r.ticker)
              .toLowerCase()
              .includes(query.toLowerCase()),
          )}
        />
      )}
    </>
  );
}
