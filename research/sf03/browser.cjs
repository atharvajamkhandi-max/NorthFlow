// Run locally against a built, isolated sf03 preview. No outbound requests.
const { chromium } = require("playwright-core");
const fs = require("node:fs");
const path = require("node:path");
const assert = require("node:assert/strict");
(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.CHROMIUM_PATH,
  });
  try {
    const page = await browser.newPage({
      viewport: { width: 1440, height: 900 },
    });
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    await page.route("**/*", (r) => {
      const u = new URL(r.request().url());
      if (u.hostname !== "localhost") return r.abort();
      const parts = u.pathname.split("/").filter(Boolean);
      if (!parts.length) parts.push("index.html");
      let folder = process.env.SF03_PREVIEW;
      if (parts[0] === "data") {
        folder = process.env.SNAPSHOT;
        parts.shift();
      }
      const p = path.join(folder, ...parts);
      return fs.existsSync(p) && fs.statSync(p).isFile()
        ? r.fulfill({ path: p })
        : r.fulfill({ status: 404 });
    });
    await page.goto("http://localhost/");
    await page.getByText("Research", { exact: true }).first().click();
    await page.getByText("SF03 research", { exact: true }).click();
    const frame = page.frameLocator('iframe[title*="SF03"]');
    await frame.locator("#ranks button").first().waitFor();
    const num = await frame.locator("#ranks button").count();
    assert(num >= 10);
    await frame.locator("#ranks button").nth(2).click();
    await frame.locator("#compare").selectOption("1");
    for (const v of ["0", "1", "2", "4", "5", "6", "7", "8"]) {
      await frame.locator("#metric").selectOption(v);
      assert((await frame.locator("#plot path").count()) >= 4);
    }
    await frame.locator("#scope").selectOption({ index: 1 });
    for (const v of ["shadow", "continuation", "reversal"]) {
      await frame.locator('[data-k="' + v + '"]').click();
      assert((await frame.locator("#picks tbody tr").count()) > 1);
    }
    await page.setViewportSize({ width: 390, height: 844 });
    await frame.locator("#window").selectOption("90");
    assert(!/undefined|NaN/.test(await frame.locator("body").innerText()));
    assert.deepEqual(errors, []);
    console.log(num, "sectors, all chart metrics and stock lists passed");
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
