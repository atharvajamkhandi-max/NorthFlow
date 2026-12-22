const base =
  "https://raw.githubusercontent.com/atharvajamkhandi-max/NorthFlow/";
export let sessions: Record<string, string> = {};
export const replay = new URLSearchParams(location.search).get("session");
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
export async function market() {
  try {
    const latest = await fetch(base + "nf2-data/latest", {
      cache: "no-store",
      signal: AbortSignal.timeout(4500),
    });
    let id = (await latest.text()).trim();
    try {
      const r = await fetch(base + "nf2-data/sessions.json", {
        signal: AbortSignal.timeout(3500),
      });
      if (r.ok) sessions = await r.json();
    } catch {}
    if (replay) id = sessions[replay] || "";
    if (!/^[a-f0-9]{40}$/.test(id)) throw Error();
    const response = await fetch(base + id + "/market.json", {
      signal: AbortSignal.timeout(12000),
    });
    const data = await response.json();
    if (
      !response.ok ||
      data.rows.length !== data.stocks ||
      !data.day ||
      (replay && data.day !== replay)
    )
      throw Error();
    revision = id;
    return data;
  } catch {
    if (replay) throw Error();
    return (await fetch("/data/market.json")).json();
  }
}
