import { passes } from "./signals";
import type { Bar } from "./studies";

// Cache only compressed history for the current snapshot. Decode one shard at a time.
let key = "";
let packs: Blob[] = [];
async function download(url: string) {
  const res = await fetch(url, { signal: AbortSignal.timeout(90000) });
  if (!res.ok) throw Error();
  return res.blob();
}

self.onmessage = async ({ data: { urls, spec, day } }) => {
  try {
    const id = JSON.stringify([day, urls]);
    if (key !== id) {
      packs = await Promise.all(urls.map(download));
      key = id;
    }
    const matches: string[] = [];
    for (const pack of packs) {
      const block: Record<string, Bar[]> = await new Response(
        pack.stream().pipeThrough(new DecompressionStream("gzip")),
      ).json();
      for (const [symbol, bars] of Object.entries(block))
        if (passes(bars, spec, day)) matches.push(symbol);
    }
    self.postMessage({ matches });
  } catch {
    key = "";
    packs = [];
    self.postMessage({
      error:
        "Scan data unavailable or download timed out. Retry or use numeric filters.",
    });
  }
};
