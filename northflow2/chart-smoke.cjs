// Run against the local Vite preview with NODE_PATH and CHROMIUM_PATH as in views-smoke.cjs.
const { chromium } = require("playwright-core");
const assert = require("node:assert/strict");
(async () => {
  const b = await chromium.launch({
    executablePath: process.env.CHROMIUM_PATH,
  });
  try {
    const page = await b.newPage({ viewport: { width: 1440, height: 880 } });
    const errors = [];
    page.on("pageerror", (e) => errors.push(e.message));
    const origin = process.env.NORTHFLOW_PREVIEW || "http://127.0.0.1:4175";
    await page.route("**/*", (r) =>
      r
        .request()
        .url()
        .startsWith(origin + "/")
        ? r.continue()
        : r.abort(),
    );
    await page.goto(origin);
    const click = (name) =>
      page.getByRole("button", { name, exact: true }).first().click();
    await click("Stock desk");
    const focus = page.locator(".focusTrigger").first();
    const dialog = page.locator('dialog[aria-label="Stock chart"]');
    await focus.click();
    await dialog.locator("canvas").first().waitFor();
    const first = await dialog.locator("strong").innerText();
    await click("Indicators");
    const inputs = dialog.locator("form input");
    for (const [i, v] of ["9,15,50", "9", "5"].entries())
      await inputs.nth(i).fill(v);
    await dialog.getByText("Apply", { exact: true }).click();
    await dialog.getByText("Expand", { exact: true }).click();
    await page.waitForFunction(()=>!!document.fullscreenElement);
    assert.equal((await dialog.boundingBox()).width, 1440);
    await dialog.getByText("Restore",{exact:true}).click();
    await page.waitForFunction(()=>!document.fullscreenElement);
    await page.evaluate(()=>Object.defineProperty(document,"fullscreenEnabled",{value:false}));
    await dialog.getByText("Expand",{exact:true}).click();
    assert.equal((await dialog.boundingBox()).width,1440);
    await page.keyboard.press("ArrowDown");
    await dialog.locator("canvas").first().waitFor();
    assert.notEqual(await dialog.locator("strong").innerText(), first);
    await page.keyboard.press("Escape");
    assert.equal(await dialog.count(), 0);
    await focus.click();
    await dialog.locator("canvas").first().waitFor();
    assert.match(
      await dialog.locator(".info").innerText(),
      /EMA 9.*EMA 15.*EMA 50.*RSI 9.*SMA 5/s,
    );
    await dialog.locator("select").selectOption("Weekly");
    await page.setViewportSize({ width: 390, height: 760 });
    assert.ok((await dialog.locator(".plot").boundingBox()).width > 340);
    assert.deepEqual(errors, []);
    console.log("Chart focus passed");
  } finally {
    await b.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
