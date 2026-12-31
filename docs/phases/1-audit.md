# Phase 1 · A useful anonymous audit

Deliver a report a site owner can act on without an account, model or paid API. Follow the [architecture](../architecture.md), [product rules](../design.md) and [release sheet](../testing.md). Complete tasks in order.

## MA-101 · Bootstrap a reproducible application

Create the workspace, pinned toolchains, web, API, isolated worker, Postgres, Redis, migrations and local fixture origin. Implement liveness and readiness endpoints. Include sample configuration without secrets. Add real commands from [setup](../setup.md) and extend the existing check job. Seed an English and pt-BR fixture with product, shipping, FAQ and contact links.

**Accept** when a fresh checkout starts with documented commands, applies migrations twice safely, serves both locales and reports unavailable storage as unready. Run CI against empty storage.

## MA-102 · Build the public crawl boundary

Implement a shared fetch policy before exposing submission. Validate schemes, DNS, endpoints, redirects and subresources per architecture. Fetch robots first with an identified Masteradin user agent, honor exclusions and backoff. Crawl the submitted URL, then prioritize same-origin product/service, pricing, FAQ and contact/policy links by stable order. Remove fragments, deduplicate canonicalized URLs, ignore forms, calendars and downloads. Stop at depth two and five HTML pages. Record inclusion, exclusions and truncation.

**Accept** with deterministic fixture tests for redirect loops, denied destinations, robots disallow, robots outage, 429, oversized decompression, JS resource requests, duplicate links and queue cancellation. Prove denied requests never reach the destination. Browser network isolation is a release blocker.

## MA-103 · Submit and track anonymous jobs

Add validation, anonymous access token, quotas, idempotent submission, worker lease, retry budget, expiration and progress polling. Persist page status and sanitized evidence. Fall back to partial reports when individual pages fail. Offer a fresh scan within quota. Purge expired evidence and orphaned jobs.

**Accept** when duplicate submissions do not double charge, a worker crash recovers once, private reports cannot be enumerated, expiration deletes data and a blocked root cannot produce a green report.

## MA-104 · Implement deterministic checks

Build the versioned rule registry. Parse final HTTP status, redirects, title, description, headings, canonical, robots meta, X-Robots-Tag, snippet controls, internal links, image alternatives and language. Evaluate robots rules separately for Googlebot, Bingbot, OAI-SearchBot and GPTBot. Parse JSON-LD graphs, validate relevant types and compare product price, currency and availability to visible content when comparable. Distinguish invalid syntax from missing optional fields.

Run isolated Chromium on the root page at mobile and desktop sizes. Compare initial and rendered text, check viewport, overflow and keyboard focus. Run axe and local Lighthouse with fixed settings. Report lab metrics and scope separately from field data. On browser failure keep HTML results.

**Accept** with pass, failure, unknown and irrelevant fixtures for each rule family. Verify valid training opt-outs have no penalty, unsupported markup stays unknown and lab observations identify their device and timestamp.

## MA-105 · Deliver the report and repair loop

Build the landing page, URL form, accessible progress, error recovery, fixture example, page selector, grouped findings, crawler table, methodology, language switch and top three repairs. Include affected URL, excerpt, effort, recommended change and retest. Keep private report routes out of indexing. Show which pages had browser checks.

**Accept** via keyboard and mobile tests in both locales from submission to a report. Change a fixture, rerun and show the repaired rule passing. Verify malicious excerpt text stays inert.

## MA-106 · Prepare the first release

Run the full integration suite and a bounded concurrency test. Add structured counters, purge checks, service health alerts, an emergency submission switch and deployment notes. Inventory the old consultancy URLs with owner-approved data. Map genuine equivalents, retire obsolete services, verify canonical and sitemap output, preserve the old site backup. Prepare DNS and rollback instructions for the owner.

**Exit** on staging with two successful full fixture audits, a blocked crawl, a partial report, a verified repair and a restored backup. Capture timing, peak resource use and queue drain. No unresolved isolation or privacy failures.

## Owner production test

Use an authorized live Portuguese business site and an English product page. Compare one title, canonical, robots decision and visible price against the source. Inspect mobile results on a phone. Change one owner-controlled test page and rerun. Confirm a disallowed test path stays untouched in origin logs. Verify old consultancy URLs and the kill switch. On failure disable submissions, drain jobs and restore the prior web/API/worker versions or previous site. **Stop for owner verdict.**
