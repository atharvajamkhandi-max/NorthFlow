const repo =
  "https://raw.githubusercontent.com/atharvajamkhandi-max/NorthFlow/";
export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (request.method !== "GET") return new Response(null, { status: 405 });
    const m = url.pathname.match(/^\/intra\/([A-Z0-9%&_-]{1,40})\/(15|60)$/);
    if (m) {
      const result = await fetch(
        "https://query1.finance.yahoo.com/v8/finance/chart/" +
          m[1] +
          ".NS?range=1mo&interval=" +
          m[2] +
          "m",
        { cf: { cacheTtl: 300, cacheEverything: true } },
      );
      return new Response(result.body, {
        status: result.status,
        headers: { "Content-Type": "application/json" },
      });
    }
    if (/^\/lists\/[a-f0-9]{40}$/.test(url.pathname)) {
      const res = await fetch(repo + url.pathname.slice(7) + "/lists.html");
      if (!res.ok)
        return new Response("Watchlist unavailable. Please reload.", {
          status: 503,
        });
      return new Response(res.body, {
        headers: {
          "content-type": "text/html;charset=utf-8",
          "Content-Security-Policy":
            "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src https: data:; frame-ancestors 'self'",
        },
      });
    }
    // Same-origin fallback for clients unable to reach GitHub directly.
    const feed = url.pathname.match(/^\/feed\/([a-f0-9]{40})\/([a-zA-Z0-9_-]+\.(?:json|bin|csv|pdf))$/);
    if (feed || url.pathname === "/feed/sessions.json") {
      const path = feed ? feed[1] + "/" + feed[2] : "nf2-data/sessions.json";
      const upstream = await fetch(repo + path, { signal: AbortSignal.timeout(14000) });
      if (!upstream.ok) return new Response("Snapshot unavailable", { status: 503 });
      return new Response(upstream.body, { headers: {
        "Content-Type": path.endsWith(".json") ? "application/json" : "application/octet-stream",
        "Cache-Control": feed ? "public, max-age=86400" : "no-store",
        "X-Content-Type-Options": "nosniff",
      }});
    }
    if (url.pathname === "/api/status") {
      let data;
      try {
        const r = await fetch(repo + "nf2-data/status.json");
        if (r.ok) data = await r.json();
      } catch {}
      const local = await (
        await env.ASSETS.fetch(new URL("/data/status.json", url))
      ).json();
      if (data?.day < local.day) data = null;
      const source = data ? "Daily feed" : "Bundled backup";
      data ??= local;
      return Response.json(
        { ...data, source, region: request.cf?.colo || "local" },
        { headers: { "Cache-Control": "no-store" } },
      );
    }
    return new Response("Not found", { status: 404 });
  },
};
