// Optional local smoke test against the schema 7 preview. Set NODE_PATH and CHROMIUM_PATH as in SF05.
const { chromium } = require("playwright-core"),
  assert = require("node:assert/strict"),
  path = require("node:path");
(async () => {
  const b = await chromium.launch({
    executablePath: process.env.CHROMIUM_PATH,
  });
  try {
    const p = await b.newPage({ viewport: { width: 1180, height: 860 } }),
      errors = [];
    p.setDefaultTimeout(9500);
    p.on("pageerror", (e) => {
      errors.push(e.message);
      console.log(e.message);
    });
    const click = (name) =>
      p.getByRole("button", { name, exact: true }).first().click();
    const css = (s) => p.locator(s),
      count = async (s, n) => assert.equal(await css(s).count(), n, s);
    const shot = async (name) => {
      if (process.env.VIEW_SCREENSHOTS)
        await p.screenshot({
          path: path.join(process.env.VIEW_SCREENSHOTS, name + ".png"),
        });
      assert(
        await p.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth + 1,
        ),
        name + " overflow",
      );
    };
    const base = "http://127.0.0.1:4175";
    const data = await (await p.request.get(base + "/data/market.json")).json();
    const scores = data.sectorHistory[data.day];
    const top = Object.entries(scores).sort(
      (a, b) => b[1] - a[1] || a[0].localeCompare(b[0]),
    )[0];
    await p.goto(base);
    const mood = p.frameLocator('iframe[title="Market mood"]');
    await mood.locator("#leaders button").first().waitFor();
    assert(
      (await mood.locator("#leaders button").first().innerText()).includes(
        top[0],
      ),
    );
    assert.equal(
      await mood
        .locator("body")
        .evaluate((el) => getComputedStyle(el).backgroundColor),
      "rgb(0, 0, 0)",
    );
    await shot("mood");
    await mood.locator("#leaders button").first().click();
    await css("dialog").waitFor();
    await count(".strengthPlot circle", 10);
    assert((await css("dialog").innerText()).includes(top[1].toFixed(1)));
    await shot("sector");
    await click("Inspect sector");
    await css(".gridcard canvas").first().waitFor();
    await shot("members");
    await click("Stock list");
    await count(".compactList th", 6);
    await count(
      ".compactList tbody tr",
      Math.min(80, data.rows.filter((r) => r.macro_sector === top[0]).length),
    );
    await click("Charts");
    await click("Screener");
    await count(".chips", 0);
    await count(".gridcard", 9);
    await css(".builder").waitFor();
    await count('[aria-label="Setup"]', 0);
    await count(".gridcard .plot", 9);
    await css(".gridcard canvas").first().waitFor();
    await shot("scan");
    await css(".studies summary").click();
    await p.getByLabel("Columns", { exact: true }).selectOption("5");
    await p.getByLabel("Rows", { exact: true }).selectOption("2");
    await css(".studies summary").click();
    await count(".gridcard", 10);
    await css(".gridcard").first().scrollIntoViewIfNeeded();
    await shot("five");
    await click("Next →");
    await p.keyboard.press("ArrowDown");
    assert.equal(
      await css(".gridcard.active").evaluate((el) =>
        Array.from(el.parentNode.children).indexOf(el),
      ),
      5,
    );
    await click("Stock list");
    await count(".compactList th", 6);
    await shot("list");
    await count(".resultBar .dimensions", 0);
    await count(".compactList tbody tr", 80);
    await click("Setups & entries");
    await css('select[aria-label="Pattern"]').selectOption("Hidden Spring");
    await count(".compactList th", 8);
    await click("All metrics");
    await count(".table th", 18);
    await click("Charts");
    await shot("setups");
    await css(".navMore summary").click();
    await click("Recent IPOs");
    await click("Highest RS");
    await click("Stock list");
    await shot("ipos");
    const cells = async (i) =>
      css(".compactList tbody tr td:nth-child(" + i + ")").allTextContents();
    const sorted = async (i) => {
      const vals = (await cells(i))
        .map((s) => Number(s.replaceAll(",", "")))
        .filter(Number.isFinite);
      assert(vals.length > 1 && vals.every((x, k) => !k || x <= vals[k - 1]));
    };
    await sorted(8);
    await click("Best IPOs");
    await sorted(9);
    await p.getByRole("button", { name: /^IPO Launchpad/ }).click();
    await count(
      ".compactList tbody tr",
      Math.min(
        80,
        data.rows.filter((r) => r.ipoBase === "IPO Launchpad").length,
      ),
    );
    await p.setViewportSize({ width: 390, height: 844 });
    await click("Charts");
    await shot("mobileIPO");
    await css(".navMore summary").click();
    await click("Screener");
    await css(".builder").waitFor();
    await shot("mobileScan");
    await p.setViewportSize({ width: 1180, height: 860 });
    await css(".builder>summary").click();
    await click("Run scan");
    await p.getByText(/Applied ·/).waitFor({ timeout: 60000 });
    console.log(await p.getByText(/Applied ·/).innerText());
    await click("Clear scan");
    await click("Sectors");
    await css(".sectorTile").nth(1).click();
    await css("dialog").waitFor();
    await p.keyboard.press("Escape");
    await count("dialog[open]", 0);
    await p.reload();
    await click("Screener");
    await count(".gridcard", 10);
    assert.deepEqual(errors, []);
    console.log("OK");
  } finally {
    await b.close();
  }
})();
