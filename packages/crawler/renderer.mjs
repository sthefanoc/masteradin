import { chromium } from "playwright";
import { chmodSync, rmSync } from "node:fs";
import { createServer } from "node:net";
import { createInterface } from "node:readline";

const socket = "/run/render/browser.sock";
rmSync(socket, {force: true});

async function render(client) {
  const lines = createInterface({input: client})[Symbol.asyncIterator]();
  const read = async () => JSON.parse((await lines.next()).value);
  const write = data => client.write(JSON.stringify(data) + "\n");
  const root = await read();
  const browser = await chromium.launch({
    chromiumSandbox: true,
    args: ["--disable-background-networking", "--disable-extensions",
           "--host-resolver-rules=MAP * ~NOTFOUND"],
  });
  client.once("close", () => browser.close().catch(() => {}));
  try {
    if (client.destroyed) return;
    const context = await browser.newContext({
      acceptDownloads: false,
      serviceWorkers: "block",
      userAgent: "Masteradin/1.0",
      viewport: {width: 1280, height: 800},
    });
    await context.routeWebSocket("**/*", ws => ws.close());
    const page = await context.newPage();
    let first = true;
    let attempts = 0;
    let queue = Promise.resolve();
    await context.route("**/*", route => {
      // Serialize requests so a reply can never be consumed by another route.
      queue = queue.then(async () => {
        const req = route.request();
        if (++attempts > 100) return route.abort();
        let data;
        if (first && req.url() === root.url && req.isNavigationRequest()) {
          first = false;
          data = root;
        } else {
          const allowed = !req.isNavigationRequest() && req.method() === "GET" &&
            ["script","image","stylesheet","font","fetch","xhr"].includes(req.resourceType());
          write({resource: allowed ? req.url().slice(0,2049) : null});
          data = await read();
        }
        if (data.denied) return route.abort();
        const headers = {"Content-Type": data.type, "X-Content-Type-Options": "nosniff"};
        if (data.csp) headers["Content-Security-Policy"] = data.csp;
        await route.fulfill({status:200, headers, body:Buffer.from(data.body,"base64")});
      }).catch(() => route.abort().catch(() => {}));
      return queue;
    });
    await page.goto(root.url, {waitUntil:"load", timeout:10000});
    await queue;
    if (first || page.url() !== root.url) throw Error("navigation");
    const text = await page.evaluate(() => document.body.innerText.slice(0,32768));
    write({result:{text, truncated:attempts>100}});
  } finally {
    await browser.close();
  }
}

createServer(client => {
  client.on("error", () => client.destroy());
  client.setTimeout(20000, () => client.destroy());
  render(client).catch(() => {}).finally(() => client.end());
}).listen(socket, () => chmodSync(socket,0o666));
