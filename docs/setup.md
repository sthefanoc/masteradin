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

## MA-101 deliverables

These are commands to implement. They do not exist in the planning commit.

| Command | Required behavior |
|---|---|
| make bootstrap | Verify pinned Node, Python, package managers, Docker Compose and browser packages. Install locked dependencies. Generate local-only settings. |
| make up | Start DB, queue, test origin, broker, web, API and worker. Print local URLs and readiness. |
| make migrate | Apply pending migrations with a single writer. |
| make fixtures | Seed synthetic bilingual content and deterministic provider responses. |
| make check | Run formatting, lint, types, unit, integration, migration, docs and browser tests. |
| make smoke | Submit a fixture URL, poll, inspect evidence and clean up. |
| make down | Stop services without deleting volumes. |

Keep an example environment file with empty secrets. Document DATABASE_URL, REDIS_URL, PUBLIC_BASE_URL, BROKER_URL, SESSION_SECRET, audit limits and retention. Use local fixtures and providers disabled by default. Test fixtures require a dedicated isolated test network. Never relax production address validation. Keep model, email, OAuth and API credentials in the environment's secret store only when approved. Fail startup for enabled features missing required settings.

## Owner-managed deployment

Use separate staging and production databases, queues, credentials and origins. Build immutable web/API/worker images labeled with commit SHA. Configure TLS, health checks, private service networking, egress isolation, backups, retention and alerts. Keep production auto-deploy disabled. Confirm hosting can enforce the crawl boundary before enabling submissions. Each phase must replace assumptions with tested runbook commands for the chosen host. Follow the [release checklist](testing.md).
