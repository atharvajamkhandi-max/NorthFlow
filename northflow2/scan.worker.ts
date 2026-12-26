import { passes } from "./signals";
import type { Bar } from "./studies";

self.onmessage = async ({ data: { urls, spec, day } }) => {
  try {
    const matches: string[] = [];
    for (const url of urls) {
      {
        const res = await fetch(url);
        if (!res.ok || !res.body) throw Error();
        const block: Record<string, Bar[]> = await new Response(
          res.body.pipeThrough(new DecompressionStream("gzip")),
        ).json();
        for (const [symbol, bars] of Object.entries(block))
          if (passes(bars, spec, day)) matches.push(symbol);
      }
    }
    self.postMessage({ matches });
  } catch {
    self.postMessage({
      error:
        "This session has no complete scan pack. Use numeric filters or retry with the latest session.",
    });
  }
};
