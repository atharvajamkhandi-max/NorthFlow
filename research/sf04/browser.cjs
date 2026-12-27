// Run locally against a built, isolated sf04 preview. No outbound requests.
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
      let folder = folderRoot;
      if (parts[0] === "data") {
        folder = process.env.SNAPSHOT;
        parts.shift();
      }
      const p = path.join(folder, ...parts);
      return fs.existsSync(p) && fs.statSync(p).isFile()
        ? r.fulfill({ path: p })
        : r.fulfill({ status: 404 });
    });

    let folderRoot = process.env.BASELINE;
    const shot = (name) =>
      page.screenshot({ path: path.join(process.env.SHOTS, name + ".png") });
    const click = (name) =>
      page
        .getByRole("button", { name, exact: true })
        .first()
        .click({ timeout: 5000 });
    page.setDefaultTimeout(7000);
    await page.goto("http://localhost/");
    await click("Research");
    await page.locator("main").waitFor();
    await shot("before");
    folderRoot = process.env.SF04_PREVIEW;
    await page.goto("http://localhost/?preview=1");
    assert(
      !(await page.evaluate(() =>
        performance
          .getEntriesByType("resource")
          .some((e) => e.name.includes("terminal-")),
      )),
    );
    await click("Pattern lab");
    await page.locator(".ranks button").first().waitFor();
    assert.equal(await page.locator(".ranks button").count(), 16);
    await shot("radar");
    await page.getByLabel("Rank metric").selectOption("3");
    await page.getByLabel("Comparison sector").selectOption({ index: 2 });
    await page.getByLabel("Filter sectors").fill("zzz");
    assert.equal(await page.locator(".ranks button").count(), 0);
    await page.getByLabel("Filter sectors").fill("");
    await click("Pattern explorer");
    await page.locator(".cases button").nth(1).click();
    assert(await page.locator(".lock").isVisible());
    await page.getByLabel("Horizon").selectOption("10");
    await click("Reveal outcomes");
    assert.equal(await page.locator(".hist i").count(), 24);
    await shot("explorer");
    await page.locator(".cases button").nth(2).click();
    assert(await page.locator(".lock").isVisible());
    await click("Stock intelligence");
    await page.locator(".plot canvas").first().waitFor();
    await page.waitForFunction(
      () =>
        !document
          .querySelector(".sf4 .legend")
          ?.textContent.includes("Loading"),
    );
    await shot("stock");
    await click("Strategy lab");
    await page.getByLabel("Strategy").selectOption("shadow");
    assert((await page.locator(".sf4 tbody tr").count()) >= 8);
    await shot("lab");
    await page.setViewportSize({ width: 390, height: 844 });
    for (const name of [
      "Strategy lab",
      "Pattern explorer",
      "Sector radar",
      "Stock intelligence",
    ]) {
      await click(name);
      const width = await page.evaluate(() => [
        document.documentElement.scrollWidth,
        innerWidth,
        document.querySelector(".sf4").scrollWidth,
      ]);
      console.log(name, width);
      if (name === "Sector radar") await shot("mobile");
      assert(width[0] <= width[1] + 1);
    }
    await click("Research");
    assert(!(await page.locator(".sf4").count()));
    assert.deepEqual(errors, []);
    console.log("Browser checks passed");
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
