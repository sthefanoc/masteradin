import assert from "node:assert/strict";
import { lookup } from "node:dns/promises";
import { chromium } from "playwright";

// Use the local Compose address to avoid HTTPS upgrades on single-label hosts.
const { address } = await lookup("web", { family: 4 });
const base = `http://${address}:3000`;
const browser = await chromium.launch();
try {
  const page = await browser.newPage();
  for (const [width, locale, expected] of [
    [320, "en", "Audits are not available yet."],
    [1280, "pt-BR", "Auditorias ainda não disponíveis."],
  ]) {
    await page.setViewportSize({ width, height: 800 });
    await page.goto(`${base}/${locale}`);
    assert.equal(await page.locator("html").getAttribute("lang"), locale);
    assert.equal(await page.locator("p").innerText(), expected);
    await page.keyboard.press("Tab");
    assert.equal(await page.locator("a:focus").count(), 1);
  }
  assert.equal((await page.request.get(`${base}/api/ready`)).status(), 200);
} finally {
  await browser.close();
}
