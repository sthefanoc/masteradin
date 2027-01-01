# Setup and environments

## Available now

Use Git, Python 3.10+, a Codex session with independent agents and worktrees, and authenticated GitHub access for PRs and checks. From a clone after the planning PR merges, use a clean checkout of staging. Keep the owner's active checkout untouched during orchestrated work.

```sh
git fetch origin
git branch --remotes
python3 scripts/check_docs.py
git diff --check
```

Read the [start prompt](../README.md) and [orchestrator](../.agents/orchestrator.md). To launch from an interactive Codex CLI in a staging checkout, run the following only when implementation is authorized.

```sh
codex "Act as Masteradin orchestrator. Follow AGENTS.md and .agents/orchestrator.md. Implement Phase 1 only and stop at the promotion PR."
```

A fresh clone defaults to production. Until the first promotion, access the planning documents with `git switch staging` in a fresh unused clone. Do not run a coordinator from the empty production tree.

## Local stack

Use Make, Python 3.10+ and Docker with Compose v2.24+ (tested with v5.5.0). Reserve port 3100. Run in a dedicated checkout with no production environment variables. Compose creates a project named after that checkout. Do not share its storage with other projects. The check suite briefly stops both storage services.

```sh
make bootstrap
make up
make fixtures
make check
make down
```

- `make bootstrap` creates an ignored, private .env if missing. It builds the pinned Python 3.13.18 and Node 24.24.0 images, verifies pip 26.2.2 and npm 11.21.3, installs hash-locked Python and npm dependencies and verifies Playwright 1.66.1. It requires registry access. The disconnected renderer separately locks Lighthouse, Puppeteer, Playwright and axe-core in [its lab manifest](../packages/crawler/lab/package.json). Repeat after source changes to rebuild. Docker image digests pin the compiler and package manager environments.
- `make up` starts PostgreSQL 17 and Redis 7, runs `make migrate` under a PostgreSQL transaction lock, then waits for all services. Open [English](http://127.0.0.1:3100/en) or [Português](http://127.0.0.1:3100/pt-BR). Check /api/live and /api/ready via the same origin. The API returns 503 if the migrated database or queue is unavailable. The worker writes a local heartbeat with no incoming port.
- `make fixtures` starts the immutable bilingual test origin and reads both roots through the isolated test network. Seed data lives in tests/fixtures/origin.py. No provider integrations are installed. The local broker accepts fixture URLs only. See [the crawl boundary](crawler.md).
- `make check` starts the stack, repeats the migration, verifies docs, formatting, lint, types, unit and integration tests, probes storage outages, then calls `make smoke`. The broker test checks the disconnected renderer and actual origin counters. The smoke test uses a separate Chromium container against local synthetic UI only. It also submits a five-page fixture job, polls, checks private evidence and deletes the job through the same-origin proxy. Each run consumes one of the three hourly submissions per network bucket. Use a fresh isolated Compose project to test from empty storage. This test browser must never load submitted content.
- `make down` preserves database volumes. Keep .env with the matching volume. For empty storage, use a separate checkout with a unique Compose project name after stopping the first one.

Use .env.example as a reference. POSTGRES_PASSWORD and DATABASE_URL configure the local database, REDIS_URL the private queue, SESSION_SECRET a local random secret, PUBLIC_BASE_URL the web origin and BROKER_URL the internal broker. MAX_PAGES, AUDIT_TIMEOUT_SECONDS and RETENTION_HOURS enforce upper bounds of five pages, 120 seconds and 24 hours respectively. See [anonymous jobs](jobs.md) for the fixture mode and release gate. Never use this development configuration or its secrets for production.

## Owner-managed deployment

Use separate staging and production databases, queues, credentials and origins. Build immutable web/API/worker images labeled with commit SHA. Configure TLS, health checks, private service networking, egress isolation, backups, retention and alerts. Keep production auto-deploy disabled. Confirm hosting can enforce the crawl boundary before enabling submissions. Each phase must replace assumptions with tested runbook commands for the chosen host. Follow the [release checklist](testing.md).
