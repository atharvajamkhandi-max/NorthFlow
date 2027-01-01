import * as charts from "lightweight-charts";
import "../dashboard/assets/chart_focus.js";
import { asset } from "./snapshot";
import type { Stock } from "./main";
import type { Settings } from "./Display";

type Focus = {
  open: <T extends { symbol: string }>(
    engine: typeof charts,
    items: T[],
    selected: string,
    load: (s: T, signal: AbortSignal) => Promise<unknown>,
    options?: Partial<Settings> & { intra?: boolean; fixed?: string },
  ) => void;
};
declare global {
  interface Window {
    NorthFlowFocus: Focus;
  }
}

export function explore(
  s: Stock,
  items: Stock[],
  options?: Partial<Settings>,
  through = "",
) {
  const list = items.some((item) => item.symbol === s.symbol)
    ? items
    : [s, ...items];
  window.NorthFlowFocus.open(
    charts,
    list,
    s.symbol,
    async (item, signal) => {
      if (!item.file) return [];
      const response = await fetch(asset(item.file + ".json"), { signal });
      if (!response.ok) throw Error();
      const bars = await response.json();
      return through ? bars.filter((bar: [string]) => bar[0] <= through) : bars;
    },
    options,
  );
}
