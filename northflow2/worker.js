export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname === "/api/status" && request.method === "GET") {
      const status = await env.ASSETS.fetch(new URL("/data/status.json", url));
      if (!status.ok)
        return new Response("Snapshot unavailable", { status: 503 });
      return Response.json(
        { ...(await status.json()), region: request.cf?.colo || "local" },
        { headers: { "Cache-Control": "no-store" } },
      );
    }
    return new Response("Not found", { status: 404 });
  },
};
