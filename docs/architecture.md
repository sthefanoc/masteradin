# System boundaries and contracts

Proposed baseline for Phase 1. Pin compatible versions in MA-101. Keep one repository with separate web, API and worker processes. Deployment provider is owner-selected. No production resource is provisioned by this plan.

| Location | Responsibility |
|---|---|
| apps/web | Next.js and TypeScript, accessible localized UI, same-origin API proxy |
| apps/api | FastAPI, Pydantic contracts, authorization, quotas, durable job creation |
| apps/worker | Python queue consumer, extraction and analysis, no public inbound routes |
| packages/crawler | Isolated fetch broker and sandboxed Chromium runner |
| packages/audit_engine | Pure HTML, JSON-LD, policy and performance rules |
| packages/content_analysis | Evidence selection, validated provider adapters from Phase 2 |
| packages/scoring | Versioned aggregation and stable finding identity |
| infra | Compose, migrations, deployment templates and runbooks |

## Request lifecycle

1. POST /api/v1/audits accepts JSON such as `{"url":"https://example.org/","locale":"pt-BR","maxPages":5}` and an Idempotency-Key scoped to the session. Reject malformed input (422), policy exclusions (403) and quota excess (429 with Retry-After). Bound pages to 1–5. Return 202 with opaque audit ID and status URL. Issue an independent random anonymous session secret in a secure HttpOnly SameSite cookie. Validate Origin on mutations. Never put secrets in URLs or local storage.
2. Write audit and outbox atomically in PostgreSQL. Redis transports IDs only. Claim a lease with heartbeat and idempotent page writes. Move queued → running → complete, partial, failed or cancelled. Expired leases permit one retry within the original budget. A root exclusion yields a specific blocked reason. Finalize once. Never retry an explicit denial.
3. GET /api/v1/audits/{id} returns state, completed count, limit, skips and next poll delay. Poll with backoff, stop on terminal states. GET /api/v1/audits/{id}/report returns authorized versioned results or 409 while pending. DELETE cancels and purges. Return indistinguishable 404 for unknown, expired and unauthorized IDs. Recheck cancellation before every write.
4. Phase 2 adds consented analysis and intent comparison under the audit resource. Phase 3 adds projects, snapshots, schedules and shares. Phase 4 adds workspace integrations and tokens. Version schemas and generate typed clients from OpenAPI. Return stable error codes and request IDs without stack traces.

## Public fetch policy

- Allow absolute HTTP(S) on ports 80/443 only, no credentials, local names or secret-bearing URLs. Normalize international domains and IP literals. Resolve A and AAAA through the broker. Reject any nonpublic, reserved, mapped private or metadata destination. Pin validated addresses at connect while preserving host and TLS validation. Revalidate every redirect, DNS retry and browser request. Limit redirects to three. Only permit same-host HTTP to HTTPS upgrade before locking origin. For other hosts ask for the final URL.
- Enforce network isolation outside the browser too. Only the broker may connect to public destinations. Deny direct DNS, local files, private networks, cloud metadata, service workers, WebSockets and downloads. Use disposable sandboxed browser contexts without application credentials or access to storage services. Permit only approved GET/HEAD resources. Never bypass login, consent screens or crawl restrictions.
- Honor robots for Masteradin per origin and path. Treat a real 404 as absent and deny on ambiguous errors, 401/403 or unavailable policy. Back off on 429. One concurrent page per origin, minimum one second between page starts. Default caps of 10 seconds per HTML fetch, 2 MiB decoded per page, 100 browser requests and 15 MiB per render, 120 seconds per audit. Count redirects and failures. Reject unsupported media. Return explicit scope gaps at limits.
- Start with three submissions per hour per anonymous session and privacy-preserving network bucket, ten per origin per hour globally. Enforce atomically, including refresh. Tune from measured load. Cache only within authorized scope for 15 minutes. Never replay personalized content across users.

## Persistence and trust

Use UUIDs, UTC timestamps and explicit foreign keys. Audits carry owner/session digest, canonical input, state, versions and expiry. Pages are unique per audit and normalized URL. Evidence stores page, selector, text hash, sanitized excerpt and observation time. Findings reference rule, subject, status, severity, confidence and evidence IDs. Store measurements separately from interpretations. Version snapshots immutably. Index expiry, tenant plus created time, pending outbox and due schedules.

Discard raw HTML after extraction. Expire anonymous reports and intent within 24 hours. Purge cached copies and queue payloads on deletion. Never log raw URLs, query strings, tokens, prompts or excerpts. Use aggregate event counts, stage timing, sanitized reason codes and correlation IDs. Treat fetched content as data, escape all output and disallow executable markup. No model network tools. Require explicit consent and redaction before sending selected text externally. Keep credentials server-side and scoped per service.

Use additive migrations, deploy readers before writers and postpone destructive cleanup until backups and rollback are verified. Preserve old report readers across version changes. Include recovery steps in each promotion.
