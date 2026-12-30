import { useEffect, useState } from "react";
import { Clock3 } from "lucide-react";

type Stamp = {
  day: string;
  built: string;
  model: string;
  deployed?: string;
  calendar: [string, string][];
};

export function Freshness({ day }: { day: string }) {
  const [stamp, setStamp] = useState<Stamp>();
  const [clock, tick] = useState(Date.now());
  useEffect(() => {
    let live = true;
    async function update() {
      for (const url of ["/api/close-status", "/data/freshness.json"]) {
        try {
          const response = await fetch(url, { cache: "no-store" });
          if (!response.ok) continue;
          const data = await response.json();
          if (!data.day || !Array.isArray(data.calendar)) continue;
          if (live) {
            setStamp(data);
            tick(Date.now());
          }
          return;
        } catch {}
      }
      if (live) {
        tick(Date.now());
        setStamp(undefined);
      }
    }
    update();
    const timer = setInterval(update, 300000);
    return () => {
      live = false;
      clearInterval(timer);
    };
  }, [day]);
  const due = stamp?.calendar.filter(([, at]) => Date.parse(at) <= clock).pop();
  const state = !stamp
    ? "Update status unavailable"
    : stamp.day !== day
      ? "New snapshot available · refresh"
      : due
        ? (clock > Date.parse(due[1]) + 4 * 3600000
            ? "Delayed · "
            : "Awaiting close data · ") + due[0]
        : !stamp.deployed
          ? "Private preview"
          : stamp.calendar.length
            ? "Latest completed session"
            : "Calendar needs review";
  const dt = stamp?.deployed || stamp?.built;
  return (
    <div
      role="status"
      className="q3fresh"
      style={{
        display: "flex",
        gap: 8,
        alignItems: "center",
        flexWrap: "wrap",
        fontSize: 12,
        marginBottom: 12,
        color: "var(--muted)",
      }}
    >
      <Clock3 size={14} />
      <strong style={{ color: due || !stamp ? "#efb34a" : "inherit" }}>
        {state}
      </strong>
      <span>
        {stamp?.model || "NF-Q2"} · Processed {day}
      </span>
      {dt && (
        <span>
          · {stamp?.deployed ? "Site version" : "Built"}{" "}
          {new Date(dt).toLocaleString("en-IN", {
            dateStyle: "medium",
            timeStyle: "short",
            timeZone: "Asia/Kolkata",
          })}{" "}
          IST
        </span>
      )}
    </div>
  );
}
