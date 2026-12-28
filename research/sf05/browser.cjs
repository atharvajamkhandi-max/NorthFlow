const { chromium } = require("playwright-core"),
  assert = require("node:assert/strict"),
  path = require("node:path");
(async () => {
  const b = await chromium.launch({
    executablePath: process.env.CHROMIUM_PATH,
  });
  try {
    const p = await b.newPage({ viewport: { width: 1440, height: 950 } }),
      errors = [],
      loads = [];
    p.setDefaultTimeout(12000);
    p.on("pageerror", (e) => errors.push(e.message));
    p.on("request", (r) => loads.push(r.url()));
    const button = (name) => p.getByRole("button", { name, exact: true }),
      see = (text) => p.getByText(text, { exact: true }).first().waitFor();
    const shot = async (name) => {
      await p.evaluate(() => window.scrollTo(0, 0));
      await p.screenshot({
        path: path.join(__dirname, "screens", name + ".png"),
      });
      assert.ok(
        await p.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth + 1,
        ),
        "overflow " + name,
      );
    };
    await p.goto("http://127.0.0.1:4175");
    await button("Learning lab").waitFor();
    assert(!loads.some((x) => x.includes("summary-")));
    await button("Learning lab").click();
    await see("Historical Learning Lab");
    await shot("learning");
    await p.getByLabel("Learning method").selectOption("decay");
    await p.getByLabel("Group results").selectOption("sector");
    await p.getByLabel("Research universe").selectOption("broad");
    await see("Capital over time");
    await button("Market replay").click();
    await button("Reveal outcomes").click();
    await button("Hide outcomes").waitFor();
    await button("Later session").click();
    await button("Reveal outcomes").waitFor();
    await p.getByLabel("Research universe").selectOption("sector");
    await button("Reveal outcomes").waitFor();
    await p.getByLabel("Outcome horizon").selectOption("3");
    await button("Reveal outcomes").click();
    await shot("replay");
    await button("Research rankings").click();
    await see("Health");
    await shot("rankings");
    await button("Walk-forward results").click();
    await p.setViewportSize({ width: 390, height: 844 });
    await shot("mobile");
    await button("Pattern lab").click();
    await p.locator(".sf4:not(.learn)").waitFor();
    await button("Learning lab").click();
    await see("Historical Learning Lab");
    assert.deepEqual(errors, []);
    console.log(
      "Passed lazy loads, policies, groups, replay reveal/reset, rankings, desktop/mobile and SF04 navigation",
    );
  } finally {
    await b.close();
  }
})();
