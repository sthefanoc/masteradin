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

// This isolated test container talks HTTP to a private address, so exercise
// the Secure cookie with an explicit in-memory client rather than relaxing it.
const origin = "http://127.0.0.1:3100";
const session = await fetch(base + "/api/v1/session", {
  method: "POST", headers: { origin },
});
assert.equal(session.status, 204);
const cookie = session.headers.get("set-cookie").split(";")[0];
const headers = {
  origin, cookie, "content-type": "application/json",
  "idempotency-key": crypto.randomUUID(),
};
const submission = await fetch(base + "/api/v1/audits", {
  method: "POST", headers,
  body: JSON.stringify({ url: "http://fixture.example/en/", locale: "en", maxPages: 5 }),
});
assert.equal(submission.status, 202);
const statusUrl = base + (await submission.json()).statusUrl;
try {
  const deadline = Date.now() + 125000;
  while (true) {
    const response = await fetch(statusUrl, { headers });
    assert.equal(response.status, 200);
    const progress = await response.json();
    if (!progress.nextPollMs) {
      assert.equal(progress.state, "complete");
      assert.equal(progress.completed, 5);
      break;
    }
    assert.ok(Date.now() < deadline);
    await new Promise(resolve => setTimeout(resolve, progress.nextPollMs));
  }
  const report = await fetch(statusUrl + "/report", { headers });
  assert.equal(report.status, 200);
  assert.match(report.headers.get("cache-control"), /no-store/);
  const data = await report.json();
  assert.equal(data.version, 2);
  assert.equal(data.pages[0].analysis.devices.length, 2);
  assert.equal(data.pages[0].analysis.lab.scope, "isolated_replay");
  assert.ok(data.scores.length > 0);
  assert.equal(data.pages[1].analysis.lab, null);
  const product = data.pages.find(p => p.url.endsWith("/product"));
  assert.equal(product.analysis.findings.find(f => f.rule === "schema.price").status, "fail");
  assert.equal(data.pages[0].evidence[0].excerpt, "Store");
  assert.equal((await fetch(statusUrl + "/report")).status, 404);
} finally {
  assert.equal((await fetch(statusUrl, { method: "DELETE", headers })).status, 204);
  assert.equal((await fetch(statusUrl, { headers })).status, 404);
}
