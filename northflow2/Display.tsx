import { useState } from "react";
import {
  Landmark,
  Factory,
  Cpu,
  HeartPulse,
  Car,
  Building2,
  Bolt,
  Leaf,
  ShoppingBag,
  Gem,
  FlaskConical,
  Radio,
  Layers,
  Truck,
  Pickaxe,
} from "lucide-react";
import { periods } from "./signals";
export function Mark({ symbol }: { symbol: string }) {
  const [failed, set] = useState(false);
  return (
    <span className="mark">
      {failed ? (
        symbol.slice(0, 2)
      ) : (
        <img
          loading="lazy"
          referrerPolicy="no-referrer"
          alt=""
          src={
            "https://images.dhan.co/symbol/" +
            encodeURIComponent(symbol) +
            ".png"
          }
          onError={() => set(true)}
        />
      )}
    </span>
  );
}
export function SectorIcon({ name }: { name: string }) {
  const Icon = [
    [/BANK|FINANC|INSUR/, Landmark],
    [/TECH|IT SERVICES|SOFTWARE|ELECTRON/, Cpu],
    [/PHARM|HEALTH|HOSPITAL/, HeartPulse],
    [/AUTO|TYRE/, Car],
    [/REAL|CEMENT|CONSTRUCT/, Building2],
    [/POWER|ENERGY|GAS|OIL/, Bolt],
    [/AGRI|FOOD|SUGAR/, Leaf],
    [/RETAIL|CONSUM|TEXTILE/, ShoppingBag],
    [/GOLD|JEWELL/, Gem],
    [/CHEMIC/, FlaskConical],
    [/MEDIA|TELECOM/, Radio],
    [/TRANSPORT|LOGISTIC/, Truck],
    [/MINING|METAL|STEEL/, Pickaxe],
    [/INDUSTR|CAPITAL|ENGINEER/, Factory],
  ] as const;
  const Glyph = Icon.find(([re]) => re.test(name.toUpperCase()))?.[1] ?? Layers;
  return <Glyph size={18} color="var(--mint)" />;
}
export const defaults = {
  tf: "Daily",
  ema: "20,50",
  sma: "",
  rsi: 14,
  macd: false,
  fast: 12,
  slow: 26,
  signal: 9,
  volume: true,
};
export type Settings = typeof defaults;
export function Controls({
  value: v, hidePeriods,
  set,
}: {
  value: Settings; hidePeriods?:boolean;
  set: (v: Settings) => void;
}) {
  return (
    <div className="tools study">
      {!hidePeriods && periods.map((tf) => (
        <button
          key={tf}
          className={v.tf === tf ? "on" : ""}
          onClick={() => set({ ...v, tf })}
        >
          {tf}
        </button>
      ))}
      {(["ema", "sma"] as const).map((k) => (
        <label key={k}>
          {k.toUpperCase()}
          <input
            placeholder="9,21,50"
            title="Up to six periods, separated by commas"
            value={v[k]}
            onChange={(e) => set({ ...v, [k]: e.target.value })}
          />
        </label>
      ))}
      <label>
        RSI
        <input
          type="number"
          title="0 turns RSI off"
          min={0}
          max={500}
          value={v.rsi || ""}
          onChange={(e) => set({ ...v, rsi: +e.target.value })}
        />
      </label>
      <button
        className={v.volume ? "on" : ""}
        onClick={() => set({ ...v, volume: !v.volume })}
      >
        Volume
      </button>
      <button
        className={v.macd ? "on" : ""}
        onClick={() => set({ ...v, macd: !v.macd })}
      >
        MACD
      </button>
      {v.macd &&
        (["fast", "slow", "signal"] as const).map((k) => (
          <input
            key={k}
            type="number"
            aria-label={"MACD " + k}
            title={k}
            min={1}
            max={500}
            value={v[k] || ""}
            onChange={(e) => set({ ...v, [k]: +e.target.value })}
          />
        ))}
      <button onClick={() => set(defaults)}>Reset studies</button>
    </div>
  );
}
