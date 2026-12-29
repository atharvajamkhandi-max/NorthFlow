import history from "../research/nf_oss/results/evidence.json";
import type { Bar } from "./studies";
import type { Sector } from "./SectorViews";

const pct = (n: number) => n.toFixed(1) + "%";
type Context = Pick<Sector, "name" | "rank" | "score" | "up" | "priced">;

export function explain(rows: Bar[], day: string, sector?: Context) {
  const bars = rows.filter((b) => b[0] <= day).slice(-24);
  const unavailable = { setup: "Insufficient continuous price history" };
  if (bars.length !== 24 || bars[23][0] !== day) return unavailable;
  if (
    bars.some(
      ([date, , high, , close, volume], i) =>
        !(high >= close && close > 0 && volume > 0) ||
        (i > 0 &&
          (date <= bars[i - 1][0] ||
            Math.abs(close / bars[i - 1][4] - 1) > 0.25)),
    )
  )
    return unavailable;
  const close = bars[23][4];
  const impulse = bars[20][4] / bars[0][4] - 1;
  const pullback = close / Math.max(...bars.slice(1).map((b) => b[2])) - 1;
  const momentum = close / bars[8][4] - 1;
  const volume =
    (bars[23][5] * 20) / bars.slice(3, 23).reduce((sum, b) => sum + b[5], 0);
  const pattern = impulse >= 0.05 && pullback >= -0.15 && pullback <= 0;
  const support: string[] = [],
    caution: string[] = [];
  (impulse >= 0.05 ? support : caution).push(
    "Prior 20-session move " + pct(100 * impulse),
  );
  (pullback >= -0.15 ? support : caution).push(
    "From 23-session high " + pct(100 * pullback),
  );
  (momentum > 0 ? support : caution).push(
    "15-session move " + pct(100 * momentum),
  );
  (volume >= 1 ? support : caution).push(
    "Volume " + volume.toFixed(2) + "× prior 20-session average",
  );
  if (sector && sector.priced >= 5) {
    const broad = sector.up > sector.priced / 2;
    (broad ? support : caution).push(
      sector.name +
        (broad ? " supportive" : " mixed or weak") +
        " · " +
        sector.up +
        "/" +
        sector.priced +
        " rising" +
        (sector.rank == null
          ? ""
          : " · rank " + sector.rank + " · score " + sector.score?.toFixed(1)),
    );
  } else caution.push("Sector participation unavailable");
  const key = Number(momentum >= 0.1) * 2 + Number(volume >= 1);
  const group = pattern && day > history.last ? history.groups[key] : null;
  return {
    setup: pattern
      ? "Continuation candidate"
      : "Outside the continuation pattern",
    support,
    caution,
    group,
    cutoff: history.last,
    cohort:
      "15-session move " +
      (momentum >= 0.1 ? "≥" : "<") +
      " 10% · volume " +
      (volume >= 1 ? "≥" : "<") +
      " prior average",
  };
}
