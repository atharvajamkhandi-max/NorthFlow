import assert from "node:assert/strict";
import test from "node:test";
import worker from "./worker.js";

const id = "a".repeat(40);
const day = "2026-12-30";
const latest = {day, stocks: 1, rows: [{}]};
const backup = {...latest, day: "2026-12-29"};
globalThis.location = { search: "" };

test("blocked direct requests recover through the Worker with pinned chart assets", async () => {
  const api = await import("./snapshot.ts?fallback");
  globalThis.fetch = async url => {
    if (url === "/data/status.json") return Response.json(backup);
    if (url === "/feed/sessions.json") return Response.json({[day]: id});
    if (url === "/feed/" + id + "/market.json") return Response.json(latest);
    throw Error("blocked");
  };
  assert.equal((await api.market()).day, day);
  assert.equal(api.asset("32-2026-12-30.json"), "/feed/" + id + "/32.json");
  await assert.rejects(api.market(() => false));
  assert.equal(api.revision, id);
});

test("invalid feed uses backup and never substitutes a replay", async () => {
  globalThis.fetch = async url => {
    if (url.startsWith("/data/")) return Response.json(backup);
    if (url.endsWith("sessions.json")) return Response.json({[day]: id});
    return Response.json({...latest, rows: []});
  };
  const api = await import("./snapshot.ts?invalid");
  assert.equal((await api.market()).day, backup.day);
  assert.equal(api.revision, "");
  location.search = "?session=" + day;
  await assert.rejects((await import("./snapshot.ts?replay")).market());
});

test("proxy restricts origin and file paths", async () => {
  globalThis.fetch = async url => {
    assert.equal(url, "https://raw.githubusercontent.com/atharvajamkhandi-max/NorthFlow/" + id + "/market.json");
    return Response.json(latest);
  };
  const request = path => worker.fetch(new Request("https://example.org/feed/" + path), {});
  assert.equal((await request("main/market.json")).status, 404);
  assert.equal((await request(id + "/lists.html")).status, 404);
  assert.equal((await (await request(id + "/market.json")).json()).day, day);
});
