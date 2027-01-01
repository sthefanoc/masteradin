import { chromium } from "playwright";
import puppeteer from "puppeteer-core";
import lighthouse from "lighthouse";
import axe from "axe-core";
import { chmodSync, rmSync } from "node:fs";
import { createServer } from "node:net";
import { createInterface } from "node:readline";

const socket = "/run/render/browser.sock";
rmSync(socket, { force: true });
const args = [
	"--disable-background-networking",
	"--disable-extensions",
	"--host-resolver-rules=MAP * ~NOTFOUND",
];
const mobile = { width: 390, height: 844 };
const desktop = { width: 1280, height: 800 };
const allowed = (req) =>
	!req.isNavigationRequest() &&
	req.method() === "GET" &&
	["script", "image", "stylesheet", "font", "fetch", "xhr"].includes(
		req.resourceType(),
	);

function response(data) {
	const headers = {
		"Content-Type": data.type,
		"X-Content-Type-Options": "nosniff",
	};
	if (data.csp) headers["Content-Security-Policy"] = data.csp;
	return { status: 200, headers, body: Buffer.from(data.body, "base64") };
}

// Use a separate JavaScript world. Page scripts cannot replace axe or DOM methods.
async function inspect(page) {
	const session = await page.context().newCDPSession(page);
	const { frameTree } = await session.send("Page.getFrameTree");
	const { executionContextId } = await session.send(
		"Page.createIsolatedWorld",
		{
			frameId: frameTree.frame.id,
			worldName: "observations",
		},
	);
	const evaluate = async (expression) => {
		const { result, exceptionDetails } = await session.send(
			"Runtime.evaluate",
			{
				expression,
				contextId: executionContextId,
				awaitPromise: true,
				returnByValue: true,
			},
		);
		if (exceptionDetails) throw Error("observation");
		return result.value;
	};
	const observation = await evaluate(`({
    text: document.body.innerText.slice(0,32768),
    clipped: document.body.innerText.length > 32768,
    overflow: document.documentElement.scrollWidth > document.documentElement.clientWidth + 1,
    controls: Boolean(document.querySelector('a[href],button,input,textarea,select,[tabindex]'))
  })`);
	await page.keyboard.press("Tab");
	observation.focus = await evaluate(
		"!!document.activeElement && ![document.body, document.documentElement].includes(document.activeElement)",
	);
	observation.axe = await evaluate(
		axe.source +
			`;
    axe.run(document, {iframes:false, resultTypes:["violations"]}).then(r => ({
      violations: r.violations.map(v=>v.id).slice(0,32), incomplete:r.incomplete.length
    }))`,
	).catch(() => null);
	return { ...observation, observedAt: new Date().toISOString() };
}

// Lighthouse has no broker channel. Replay the approved mobile assets over CDP
// pipes, never start a debugging TCP listener or continue a network request.
async function measure(root, assets, client, diagnostic) {
	const browser = await puppeteer.launch({
		executablePath: "/test/lab-browser",
		headless: "shell",
		pipe: true,
		args,
		timeout: 5000,
	});
	const close = () => browser.close().catch(() => {});
	client.once("close", close);
	try {
		if (client.destroyed) return null;
		diagnostic.stage = "interception";
		const page = await browser.newPage();
		await page.setBypassServiceWorker(true);
		await page.setRequestInterception(true);
		await page.bringToFront();
		let omitted = 0;
		let attempts = 0;
		let first = true;
		page.on("request", (req) => {
			let data;
			if (++attempts <= 100) {
				if (
					first &&
					req.url() === root.url &&
					req.isNavigationRequest() &&
					req.method() === "GET"
				) {
					first = false;
					data = root;
				} else if (allowed(req)) data = assets.get(req.url());
			}
			if (!data || data.denied) {
				omitted++;
				req.abort().catch(() => {});
			} else {
				const value = response(data);
				// Block workers and sockets in addition to container-level isolation.
				const key = "Content-Security-Policy";
				value.headers[key] = [
					value.headers[key],
					"worker-src 'none'; connect-src http: https:; frame-src 'none'; object-src 'none'",
				]
					.filter(Boolean)
					.join(", ");
				req.respond(value).catch(() => {});
			}
		});
		diagnostic.stage = "navigation";
		const run = await lighthouse(
			root.url,
			{
				logLevel: "silent",
				output: "json",
				formFactor: "mobile",
				screenEmulation: {
					...mobile,
					mobile: true,
					deviceScaleFactor: 1,
					disabled: false,
				},
				throttlingMethod: "provided",
				emulatedUserAgent: "Masteradin/1.0",
				onlyAudits: [
					"first-contentful-paint",
					"largest-contentful-paint",
					"cumulative-layout-shift",
				],
				maxWaitForLoad: 6000,
				maxWaitForFcp: 0,
			},
			undefined,
			page,
		);
		if (first || !run) return null;
		if (run.lhr.runtimeError) {
			diagnostic.stage =
				run.lhr.runtimeError.code === "NO_FCP" ? "no_paint" : "runtime";
			return null;
		}
		diagnostic.stage = "destination";
		if (run.lhr.finalDisplayedUrl !== root.url) return null;
		diagnostic.stage = "metrics";
		const metric = (id) => run.lhr.audits[id]?.numericValue ?? null;
		return {
			observedAt: run.lhr.fetchTime,
			version: run.lhr.lighthouseVersion,
			omitted,
			fcpMs: metric("first-contentful-paint"),
			lcpMs: metric("largest-contentful-paint"),
			cls: metric("cumulative-layout-shift"),
		};
	} finally {
		client.off("close", close);
		await close();
	}
}

async function render(client) {
	const lines = createInterface({ input: client })[Symbol.asyncIterator]();
	const read = async () => JSON.parse((await lines.next()).value);
	const write = (data) => client.write(JSON.stringify(data) + "\n");
	const root = await read();
	const browser = await chromium.launch({ chromiumSandbox: true, args });
	client.once("close", () => browser.close().catch(() => {}));
	const assets = new Map();
	const devices = [];
	let attempts = 0;
	let omitted = 0;
	let queue = Promise.resolve();
	let mobileAssets;
	try {
		for (const [device, viewport] of Object.entries({ mobile, desktop })) {
			if (client.destroyed) return;
			const context = await browser.newContext({
				acceptDownloads: false,
				serviceWorkers: "block",
				userAgent: "Masteradin/1.0",
				viewport,
				isMobile: device === "mobile",
			});
			try {
				await context.routeWebSocket("**/*", (ws) => ws.close());
				const page = await context.newPage();
				let first = true;
				await context.route("**/*", (route) => {
					// Serialize requests so a reply can never be consumed by another route.
					queue = queue
						.then(async () => {
							const req = route.request();
							let data;
							if (++attempts > 100) {
								omitted++;
								return route.abort();
							}
							if (
								first &&
								req.url() === root.url &&
								req.isNavigationRequest() &&
								req.method() === "GET"
							) {
								first = false;
								data = root;
							} else {
								const url =
									allowed(req) && req.url().length <= 2048 ? req.url() : null;
								if (!assets.has(url)) {
									write({ resource: url });
									assets.set(url, await read());
								}
								data = assets.get(url);
							}
							if (data.denied) {
								omitted++;
								return route.abort();
							}
							await route.fulfill(response(data));
						})
						.catch(() => route.abort().catch(() => {}));
					return queue;
				});
				await page.goto(root.url, { waitUntil: "load", timeout: 6000 });
				await queue;
				if (first || page.url() !== root.url) throw Error("navigation");
				devices.push({ device, ...viewport, ...(await inspect(page)) });
			} catch {
				// The other device and HTML checks remain useful.
			} finally {
				await context.close();
				await queue;
				if (device === "mobile") mobileAssets = new Map(assets);
			}
		}
	} finally {
		await browser.close();
	}
	if (client.destroyed) return;
	const diagnostic = { stage: "launch" };
	const lab = await measure(root, mobileAssets, client, diagnostic).catch(
		() => null,
	);
	write({
		result: {
			text: devices[0]?.text || "",
			devices,
			lab,
			labStage: diagnostic.stage,
			omitted,
			truncated: attempts > 100,
		},
	});
}

createServer((client) => {
	client.on("error", () => client.destroy());
	client.setTimeout(20000, () => client.destroy());
	render(client)
		.catch(() => {})
		.finally(() => client.end());
}).listen(socket, () => chmodSync(socket, 0o666));
