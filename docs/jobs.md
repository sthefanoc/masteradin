# Anonymous job lifecycle

## Local use

Run [setup](setup.md). Compose selects fixture mode, which permits only the origin `http://fixture.example`. The broker maps this synthetic origin to the separate test network. Use `/en/` or `/pt-BR/` for a five-page sample and `/blocked.js` to test a robots denial. `make smoke` exercises a full sample through the web proxy. The public transport overlay defaults to disabled submission. Keep it disabled until the owner has approved the environment and verified the [egress boundary](crawler.md).

The web proxy supplies the TCP peer and drops inbound forwarding headers. The API must stay private and accept user traffic only through this proxy. A TLS terminator or NAT can combine visitors under one peer. Before production, verify the real network path and configure a trusted ingress that preserves the intended client identity. Never trust an arbitrary user-supplied IP header. The API stores only keyed digests of the anonymous session, idempotency key, IPv4 /24 or IPv6 /64 bucket and origin in its quota machinery.

## Calling the API

The TypeScript client in [audits.ts](../apps/web/lib/audits.ts) uses same-origin requests and an HttpOnly, Secure, SameSite Strict host cookie. Keep the cookie in the browser. Establish it before the first submission so that concurrent retries share a session. Direct submission also issues a cookie when absent. The API checks the configured Origin on all mutations. Do not place the cookie, URL or evidence in analytics or client storage.

```ts
import { establish, submit, status, report, cancel } from "./lib/audits";

await establish();
const key = crypto.randomUUID();
const input = { url: "http://fixture.example/en/", locale: "en", maxPages: 5 } as const;
const job = await submit(input, key);
let delay = 1000;
for (;;) {
  const progress = await status(job.id);
  if (progress.nextPollMs === null) break;
  await new Promise(resolve => setTimeout(resolve, Math.max(delay, progress.nextPollMs!)));
  delay = Math.min(5000, Math.ceil(delay * 1.5));
}
const result = await report(job.id);
// Render evidence as text. Inspect result.progress.state before showing findings.
await cancel(job.id);
```

A retry uses the same key and canonical input until deletion or expiry. Reusing a key with different input returns 409. A fresh scan uses a new key and consumes quota. The API enforces three per session and network bucket and ten per origin over a rolling hour. A 429 includes Retry-After seconds. Deleting a report leaves the anonymous quota charges in place until the hour ends.

Submission returns 202 with an ID and status path. Status includes the number of processed attempts, limit, skip counts and next polling delay. An unfinished report returns 409. A root exclusion returns a failed result with a reason such as `robots_denied`. A skipped child or interrupted sample with useful pages yields a partial result. A completed sample indicates collection only. The report currently stores observed HTTP status, URL and bounded title evidence. Deterministic checks and the interactive UI come in MA-104 and MA-105.

DELETE cancels and immediately removes the audit, pages, evidence, outbox and any queued ID. Unknown, unauthorized, deleted and expired IDs all return 404. An already issued network request may finish. Fenced writes prevent a late result from restoring deleted data.

## Recovery and retention

Apply `002_audits.sql` with `make migrate` before starting the new readers and worker. Submission takes transaction-scoped locks in a stable order and records charges, the audit and its outbox row together. The dispatcher periodically republishes unclaimed UUIDs into a Redis sorted set. A transactional claim removes the outbox record and assigns an eight-second lease. The worker renews it during broker calls. A missing worker gets one replacement within the original deadline. A second loss finalizes the report as failed or partial.

A single broker holds the crawl cursor in memory. Only one event can await acknowledgement per job. The worker commits the page and advances the database cursor together. A replacement asking for the same position reuses the outstanding event. Asking for the next position allows the generator to advance. No raw HTML enters Redis or PostgreSQL. The broker drops abandoned cursors after 25 seconds waiting for acknowledgement or at the original budget. Lost broker state after attempted dispatch fails closed, including the narrow crash window before the first broker request. Never load balance these in-memory cursors across brokers.

The supervisor handles queue repair, expired leases, deadlines and evidence purge. An outage may delay physical cleanup until storage and the supervisor recover. Read authorization checks expiry independently. Protect database backups under the same privacy policy. For rollback, disable new submissions, drain or cancel jobs, stop the new worker, and restore the prior application images while retaining the additive schema. Verify no reports remain past expiry before stopping the purger.

## Contract checks

Run `make check` after changes. To regenerate the client after a schema change, rebuild the API and capture its generated output.

```sh
docker compose build api
docker compose run --rm --no-deps api python -m scripts.client > apps/web/lib/audits.ts
```

The generator supports the object, array, enum and nullable fields used by these contracts. Expand it with new schema shapes before changing the wire format. Preserve older report readers.
