import assert from "node:assert/strict";
import { chromium } from "playwright";

const browser = await chromium.launch();
try {
  const page = await browser.newPage();
  for (const [width, locale, expected] of [
    [320, "en", "Audits are not available yet."],
    [1280, "pt-BR", "Auditorias ainda não disponíveis."],
  ]) {
    await page.setViewportSize({ width, height: 800 });
    await page.goto("http://web:3000/" + locale);
    assert.equal(await page.locator("html").getAttribute("lang"), locale);
    assert.equal(await page.locator("p").innerText(), expected);
    await page.keyboard.press("Tab");
    assert.equal(await page.locator("a:focus").count(), 1);
  }
  assert.equal((await page.request.get("http://web:3000/api/ready")).status(), 200);
} finally {
  await browser.close();
}
