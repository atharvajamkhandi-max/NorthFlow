import { useState, useRef, useEffect } from "react";
import {
  Play,
  Save,
  Download,
  Upload,
  Plus,
  Copy,
  X,
  SlidersHorizontal,
} from "lucide-react";
import { asset } from "./snapshot";
import {
  type Plan,
  type Term,
  condition,
  term,
  valid,
  periods,
  measures,
  ops,
  macd,
} from "./signals";
const storage = "nf2.advanced.v1";
function saved(): Record<string, Plan> {
  try {
    return JSON.parse(localStorage.getItem(storage) || "{}");
  } catch {
    return {};
  }
}
const start: Plan = {
  name: "Trend & momentum",
  join: "ALL",
  groups: [
    {
      mode: "ALL",
      rules: [
        condition(),
        { a: term("RSI", 14), op: ">", b: term("Number"), factor: 1 },
      ],
    },
  ],
};
export function Builder({
  day,
  apply,
  children,
  onClear,
}: {
  children?: React.ReactNode;
  onClear: () => void;
  day: string;
  apply: (hits: Set<string> | null, plan?: Plan) => void;
}) {
  const [plan, set] = useState(start),
    [message, say] = useState(""),
    [busy, wait] = useState(false);
  const worker = useRef<Worker | null>(null),
    upload = useRef<HTMLInputElement>(null);
  useEffect(() => () => worker.current?.terminate(), []);
  function edit(fn: () => void) {
    fn();
    set(structuredClone(plan));
    say("Edited · run to apply");
    apply(null);
  }
  function load(v: Plan) {
    try {
      if (!valid(v)) throw Error();
      set(structuredClone(v));
      say("Loaded · run to apply");
      apply(null);
    } catch {
      say("Invalid scan file");
    }
  }
  function run() {
    if (!valid(plan)) {
      say(
        "Check periods (1–500), offsets (0–250), MACD fast < slow and matching crossover timeframes.",
      );
      return;
    }
    wait(true);
    say("Scanning completed sessions…");
    const w = (worker.current ??= new Worker(
      new URL("./scan.worker.ts", import.meta.url),
      { type: "module" },
    ));
    w.onmessage = ({ data }) => {
      wait(false);
      say(
        data.error ||
          "Applied · " + data.matches.length + " before other filters",
      );
      apply(
        data.error ? null : new Set(data.matches),
        data.error ? undefined : plan,
      );
    };
    w.onerror = () => {
      wait(false);
      say("Scan failed. Retry or reduce the number of conditions.");
      w.terminate();
      worker.current = null;
    };
    w.postMessage({
      spec: plan,
      day,
      urls: [0, 1, 2, 3].map(
        (i) => new URL(asset("candles-" + i + ".bin"), location.href).href,
      ),
    });
  }
  function choice(
    label: string,
    v: string,
    opts: string[],
    fn: (s: string) => void,
  ) {
    return (
      <select
        aria-label={label}
        value={v}
        onChange={(e) => edit(() => fn(e.target.value))}
      >
        {opts.map((x) => (
          <option key={x}>{x}</option>
        ))}
      </select>
    );
  }
  function number(label: string, v: number, fn: (n: number) => void) {
    return (
      <input
        title={label}
        aria-label={label}
        type="number"
        step="any"
        value={Number.isFinite(v) ? v : ""}
        onChange={(e) => edit(() => fn(e.target.valueAsNumber))}
      />
    );
  }
  function operand(a: Term, right = false) {
    return (
      <>
        {a.field !== "Number" &&
          choice("Timeframe", a.tf, periods, (v) => (a.tf = v))}
        {choice(
          "Measure",
          a.field,
          right ? measures : measures.slice(0, -1),
          (v) => {
            a.field = v;
            if (macd(a)) a.n = 12;
            if (v === "RSI") a.n = 14;
          },
        )}
        {a.field === "Number" ? (
          number("Threshold", a.value, (v) => (a.value = v))
        ) : (
          <>
            {measures.indexOf(a.field) >= 5 &&
              number("Period", a.n, (v) => (a.n = v))}
            {macd(a) && (
              <>
                {number("Slow", a.slow, (v) => (a.slow = v))}
                {number("Signal", a.signal, (v) => (a.signal = v))}
              </>
            )}
            {number("Bars ago · 0 is latest", a.lag, (v) => (a.lag = v))}
            <small>ago</small>
          </>
        )}
      </>
    );
  }
  return (
    <details className="builder">
      <summary>
        <SlidersHorizontal size={15} /> Custom scan {message.startsWith("Applied") ? "· Active" : "· multiple timeframes"}
      </summary>
      <fieldset disabled={busy}>
        <div className="tools">
          <input
            aria-label="Scan name"
            maxLength={90}
            value={plan.name}
            onChange={(e) => set({ ...plan, name: e.target.value })}
          />
          <select
            aria-label="Saved scans"
            value=""
            onChange={(e) => load(saved()[e.target.value])}
          >
            <option value="" disabled>
              Saved scans
            </option>
            {Object.keys(saved()).map((k) => (
              <option key={k}>{k}</option>
            ))}
          </select>
          <button
            onClick={() => {
              try {
                if (!valid(plan) || !plan.name.trim()) throw Error();
                localStorage.setItem(
                  storage,
                  JSON.stringify({ ...saved(), [plan.name]: plan }),
                );
                say("Saved in this browser");
              } catch {
                say("Check name, rules and browser storage");
              }
            }}
          >
            <Save size={14} /> Save
          </button>
          <button
            onClick={() => {
              if (!valid(plan)) return say("Check rules first");
              const a = document.createElement("a");
              a.href = URL.createObjectURL(
                new Blob([JSON.stringify(plan)], { type: "application/json" }),
              );
              a.download = "northflow-rules.json";
              a.click();
              setTimeout(() => URL.revokeObjectURL(a.href), 1000);
            }}
          >
            <Download size={14} /> Share rules
          </button>
          <input
            ref={upload}
            hidden
            type="file"
            accept=".json"
            onChange={async (e) => {
              const f = e.target.files?.[0];
              e.target.value = "";
              if (f && f.size < 64000)
                try {
                  return load(JSON.parse(await f.text()));
                } catch {}
              say("Invalid scan file");
            }}
          />
          <button onClick={() => upload.current?.click()}>
            <Upload size={14} /> Import
          </button>
        </div>
        <div className="tools">
          Match{" "}
          {choice(
            "Group logic",
            plan.join,
            ["ALL", "ANY"],
            (v) => (plan.join = v),
          )}{" "}
          groups{" "}
          <small>
            0 ago = latest bar · × scales the right side · weekly/monthly
            include the session to date
          </small>
        </div>
        {plan.groups.map((g, i) => (
          <div key={i} className="rulegroup">
            <div className="tools">
              Group {i + 1} ·{" "}
              {choice(
                "Rule logic",
                g.mode,
                ["ALL", "ANY"],
                (v) => (g.mode = v),
              )}{" "}
              conditions
              {plan.groups.length > 1 && (
                <button onClick={() => edit(() => plan.groups.splice(i, 1))}>
                  Remove group
                </button>
              )}
            </div>
            {g.rules.map((r, j) => (
              <div className="tools" key={j}>
                {operand(r.a)}
                {choice("Comparison", r.op, ops, (v) => (r.op = v))}
                {operand(r.b, true)} ×{" "}
                {number("Multiplier", r.factor, (v) => (r.factor = v))}
                <button
                  title="Duplicate rule"
                  disabled={g.rules.length >= 12}
                  onClick={() => edit(() => g.rules.push(structuredClone(r)))}
                >
                  <Copy size={14} />
                </button>
                <button
                  title="Remove rule"
                  disabled={g.rules.length === 1}
                  onClick={() => edit(() => g.rules.splice(j, 1))}
                >
                  <X size={14} />
                </button>
              </div>
            ))}
            <button
              disabled={g.rules.length >= 12}
              onClick={() => edit(() => g.rules.push(condition()))}
            >
              <Plus size={14} />
              Condition
            </button>
          </div>
        ))}
        {children}
        <div className="tools">
          <button className="run" onClick={run}>
            <Play size={14} /> Run scan
          </button>
          <button
            disabled={plan.groups.length >= 8}
            onClick={() =>
              edit(() =>
                plan.groups.push({ mode: "ALL", rules: [condition()] }),
              )
            }
          >
            ＋ Group
          </button>
          <button
            onClick={() => {
              onClear();
              say("Rules off");
            }}
          >
            Clear scan
          </button>
          <small>{message}</small>
        </div>
      </fieldset>
    </details>
  );
}
