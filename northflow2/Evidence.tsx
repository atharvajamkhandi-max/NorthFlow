import { useState, useEffect } from "react";
import type { Sector } from "./SectorViews";
import { asset } from "./snapshot";
import { explain } from "./opportunity";

export default function Evidence({
  file,
  day,
  sector,
}: {
  file: string;
  day: string;
  sector?: Sector;
}) {
  const [value, set] = useState<ReturnType<typeof explain>>();
  useEffect(() => {
    const request = new AbortController();
    fetch(asset(file + ".json"), { signal: request.signal })
      .then((r) => r.json())
      .then((data) => {
        if (!request.signal.aborted) set(explain(data, day, sector));
      })
      .catch(() => {
        if (!request.signal.aborted) set({ setup: "Evidence unavailable" });
      });
    return () => request.abort();
  }, [file, day, sector]);
  if (!value) return null;
  if (!("group" in value)) return <small>Research only · {value.setup}</small>;
  const g = value.group;
  return (
    <details className="panel" open>
      <summary>Research only · {value.setup}</summary>
      {value.support?.length ? (
        <p>Supporting factors · {value.support.join(" · ")}</p>
      ) : null}
      {value.caution?.length ? (
        <p>Checks · {value.caution.join(" · ")}</p>
      ) : null}
      {g && (
        <>
          <strong>
            Next 20 sessions · {g.n.toLocaleString()} historical cases
          </strong>
          <p>
            {value.cohort} · {g.names} stocks · {g.unresolved} incomplete cases
            excluded
          </p>
          <p>
            Median high move {g.median.toFixed(1)}% · middle half{" "}
            {g.lower.toFixed(1)}% to {g.upper.toFixed(1)}% · median low move{" "}
            {g.adverse.toFixed(1)}%
          </p>
          <p>
            {g.hit5.toFixed(1)}% reached +5% · {g.hit7.toFixed(1)}% reached +7%
            · median {g.time7} sessions among +7% hits
          </p>
          <small>
            First signals per 20-session window in a liquid historical subset
            through {value.cutoff}. These frequencies describe past
            observations. Today's chart may have gaps or corporate actions and
            uses a broader universe.
          </small>
        </>
      )}
    </details>
  );
}
