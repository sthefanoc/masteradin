# Crawl boundary

## Local proof

Run `make bootstrap` and `make check`. The Compose broker uses [the fixture transport](../tests/fixtures/broker.py). Only `http://fixture.example` maps to the fixed isolated origin. The synthetic roots are `/en/` and `/pt-BR/`. The fixture transport cannot open a connection to an input-selected address. No public site is contacted during the crawl tests. Never point a public submission service at the fixture transport.

The broker accepts internal POST requests on `/crawl` for direct probes. The [job worker](jobs.md) requests one event at a time using `/steps/{id}` so recovery can reuse an in-flight result. For a synthetic sample after `make up`, print only the event types and aggregate counts.

```sh
docker compose exec -T worker python - <<'PY'
import httpx, json
job = {"url":"http://fixture.example/en/", "maxPages":5}
with httpx.stream("POST", "http://broker:8000/crawl", json=job, timeout=125, trust_env=False) as stream:
    stream.raise_for_status()
    for line in stream.iter_lines():
        event = json.loads(line)
        print("page" if "page" in event else event.get("skip", event.get("counts")))
PY
```

The private NDJSON stream carries one page or skip per attempted target, then a done event with counts. A page includes the requested and final URLs, depth, status, redirect codes, observation time, HTML, robots policy text, X-Robots-Tag and optional root render. Extract sanitized evidence and discard the page immediately. Never log or forward the raw stream to the web app. Treat an interrupted stream without a done event as incomplete. A root skip yields a blocked or failed audit. Repeated links and excluded resources are scope information.

For a direct probe, close the stream on cancellation or deadline. For a job, the broker pauses before fetching another page until the worker acknowledges the previous result. The worker cancels its in-flight task on lease loss and closes the broker cursor after completion, deadline or deletion. Uvicorn and Starlette cancel the streaming producer on disconnect. The producer owns the origin gate and browser socket. Cancelled waits do not start new requests. An in-flight request may already have reached the origin. Check cancellation again before persisting each result.

## Policy and scope

- One broker process owns per-host locks, one-second page spacing and Retry-After backoff. Keep a single replica. Restart loses in-memory backoff. Coordinate durable limits before scaling.
- Resolve every public hop again and reject the whole address set on any non-public result. Connect by validated numeric address with the original Host and TLS server name. No automatic retries. Only the root can upgrade on the same host to HTTPS. Other origins require resubmission.
- [RFC 9309](https://www.rfc-editor.org/rfc/rfc9309) informs group selection, wildcard matching and path precedence. Fetch policy before content and after an upgrade. Only a real 404 counts as absent. Deny on robots redirects, outages, ambiguous syntax, invalid UTF-8 or unsupported media. Evaluate the Masteradin group independently of other crawler declarations.
- Sample up to five page attempts including failures, with at most three redirects each. Limit discovery to depth two and 256 links per page. Sort by purpose, depth and URL. Ignore forms, download links and calendar patterns. No query strings, authenticated paths or non-default ports. Only identity or gzip encoding and UTF-8 HTML extraction are supported.
- Allow ten seconds per page chain, 2 MiB decoded per response and 120 seconds per session. The root render uses the fetched HTML, GET-only same-origin assets, a 100-request and 15 MiB decoded budget and a 20-second timeout. Unsupported assets and blocked requests reduce scope. Browser failure preserves HTML results.

## Browser isolation

The renderer is a non-root, read-only, capability-free container with only loopback networking and a private Unix socket. It has no application or storage credentials. Each request launches a new sandboxed Chromium process and disposable context. No route passes through directly. The broker validates each resource, follows approved redirects and returns only permitted content. The renderer cannot resolve external names or reach the worker, storage, fixture or host over the network. The test in [crawl_probe.py](../tests/integration/crawl_probe.py) verifies that an allowed script executes, forbidden requests produce no origin hits and a POST is denied.

Mobile and desktop contexts share the approved asset cache and the request and byte budgets. A local [Lighthouse replay](methodology.md) has no broker channel and takes only already approved mobile assets. The Unix socket carries bounded observations. Keep the separate trusted UI smoke browser away from audited content.

The [seccomp profile](../infra/renderer-seccomp.json) derives from [Playwright v1.66.1](https://github.com/microsoft/playwright/blob/v1.66.1/utils/docker/seccomp_profile.json), [Apache 2.0](../infra/playwright.LICENSE). It permits the Chromium namespace sandbox to call chroot inside its own user namespace with all outer capabilities dropped. The host must support unprivileged user namespaces. Do not disable sandboxing to fix a failed launch. [Playwright's Docker guidance](https://playwright.dev/docs/docker) covers this development image. Review and harden the browser image separately before live use.

## Owner-managed public transport

The [public overlay](../infra/public-broker.yaml) requires Compose 2.24.4 or later. Validate its shape without starting it.

```sh
docker compose -f compose.yaml -f infra/public-broker.yaml config --quiet
```

This replaces the fixture adapter with the public transport, disconnects the broker from fixtures and adds an outbound network. The overlay alone cannot enforce host firewall rules. Before using it, isolate the host, deny private, metadata and local destinations in IPv4 and IPv6, restrict broker outbound traffic to the designated resolver and public TCP 80/443, and independently verify every boundary. Do not attach other audit services to public egress. Keep submission disabled until owner validation. Use authorized public content only. Never run the fixture checks with this overlay. To roll back, disable submission, drain workers and recreate the stack with only compose.yaml.
