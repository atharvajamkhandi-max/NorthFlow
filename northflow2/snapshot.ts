const base =
  "https://raw.githubusercontent.com/atharvajamkhandi-max/NorthFlow/";
export let sessions: Record<string, string> = {};
export const replay = new URLSearchParams(location.search).get("session");
export let revision = "";
let viaWorker = false;
export function asset(name: string) {
  if (!revision) return "/data/" + name;
  if (name === "lists.html") return "/lists/" + revision;
  return (
    (viaWorker ? "/feed/" : base) +
    revision +
    "/" +
    name.replace(/^(\d+)-\d{4}-\d\d-\d\d\.json$/, "$1.json")
  );
}
export async function currentSessions() {
  let ref = "nf2-data";
  try {
    const r = await fetch(
      "https://api.github.com/repos/atharvajamkhandi-max/NorthFlow/git/ref/heads/nf2-data",
      { cache: "no-store", signal: AbortSignal.timeout(3500) },
    );
    if (r.ok) {
      const sha = (await r.json()).object.sha;
      if (/^[a-f0-9]{40}$/.test(sha)) ref = sha;
    }
  } catch {}
  for (const branch of new Set([ref, "nf2-data", ""])) {
    try {
      const r = await fetch(branch ? base + branch + "/sessions.json" : "/feed/sessions.json", {
        cache: "no-store",
        signal: AbortSignal.timeout(4500),
      });
      if (r.ok) {
        const d = await r.json();
        if (Object.keys(d).length) return d as Record<string, string>;
      }
    } catch {}
  }
  throw Error();
}
export async function market(accept?: (day: string, id: string) => boolean) {
  try {
    const [published, local] = await Promise.all([
      currentSessions(),
      fetch("/data/status.json", { cache: "no-store" })
        .then((r) => r.json())
        .catch(() => null),
    ]);
    if (!accept) sessions = published;
    const day = Object.keys(published).sort().pop()!;
    if (!replay && !accept && local?.day > day)
      return (await fetch("/data/market.json")).json();
    const id = published[replay || day];
    if (!/^[a-f0-9]{40}$/.test(id)) throw Error();
    for (const source of [base, "/feed/"]) {
      try {
        const response = await fetch(source + id + "/market.json", {
          signal: AbortSignal.timeout(16000),
        });
        if (!response.ok) continue;
        const data = await response.json();
        if (!Array.isArray(data.rows) || !data.rows.length ||
            data.rows.length !== data.stocks || data.day !== (replay || day)) continue;
        if (!accept && local?.day === data.day && (data.schema ?? 1) < local.schema)
          return (await fetch("/data/market.json")).json();
        if (accept && !accept(data.day, id)) throw Error();
        sessions = published;
        viaWorker = source !== base;
        revision = id;
        return data;
      } catch { /* Try the other route before using the backup. */ }
    }
    throw Error();
  } catch {
    if (replay || accept) throw Error();
    return (await fetch("/data/market.json")).json();
  }
}
