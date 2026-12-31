const base =
  "https://raw.githubusercontent.com/atharvajamkhandi-max/NorthFlow/";
export let sessions: Record<string, string> = {};
export const replay = import.meta.env.MODE === "quant" ? null : new URLSearchParams(location.search).get("session");
export let revision = "";
export function asset(name: string) {
  if (!revision) return "/data/" + name;
  if (name === "lists.html") return "/lists/" + revision;
  return (
    base +
    revision +
    "/" +
    name.replace(/^(\d+)-\d{4}-\d\d-\d\d\.json$/, "$1.json")
  );
}
export async function currentSessions() {
  if (import.meta.env.MODE === "quant" && !replay) return {};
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
  for (const branch of new Set([ref, "nf2-data"])) {
    try {
      const r = await fetch(base + branch + "/sessions.json", {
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
export async function market() {
  if (import.meta.env.MODE === "quant" && !replay) {
    const response = await fetch("/data/market.json", {cache:"no-store"});
    if (!response.ok) throw Error("Missing private snapshot");
    return response.json();
  }
  try {
    const [published, local] = await Promise.all([
      currentSessions(),
      fetch("/data/status.json", { cache: "no-store" })
        .then((r) => r.json())
        .catch(() => null),
    ]);
    sessions = published;
    const day = Object.keys(sessions).sort().pop()!;
    if (!replay && local?.day > day)
      return (await fetch("/data/market.json")).json();
    const id = sessions[replay || day];
    if (!/^[a-f0-9]{40}$/.test(id)) throw Error();
    const response = await fetch(base + id + "/market.json", {
      signal: AbortSignal.timeout(12000),
    });
    const data = await response.json();
    if (
      !response.ok ||
      data.rows.length !== data.stocks ||
      data.day !== (replay || day)
    )
      throw Error();
    if (local?.day === data.day && (data.schema ?? 1) < local.schema)
      return (await fetch("/data/market.json")).json();
    revision = id;
    return data;
  } catch {
    if (replay) throw Error();
    return (await fetch("/data/market.json")).json();
  }
}
