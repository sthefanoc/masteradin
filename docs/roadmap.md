# Delivery roadmap

Each row is an independently deployable milestone. Read the linked plan as the task backlog. Each numbered item becomes one focused issue and one PR at phase entry. The dependency list sets the earliest start. No shared PRs by default.

| Phase | Critical path | Proof before promotion |
|---|---|---|
| [1 · Audit](phases/1-audit.md) | 101 → 102 → 103 → 104 → 105 → 106 | Anonymous five-page report, safe failures, verified repairs |
| [2 · Understanding](phases/2-understanding.md) | 201 → 202 → 203/204/205 → 206 | Grounded multilingual answers and corrections |
| [3 · Monitoring](phases/3-monitoring.md) | 301 → 302 → 303 → 304 → 305/306 → 307 | Isolated accounts, reliable reruns and revocable access |
| [4 · Integrations](phases/4-integrations.md) | 401 → 402/403/404/405/406 → 407 | Bounded independent modules with real integration evidence |

## Decisions at entry

- Phase 1 establishes free anonymous use, HTML-first crawling, local browser measurements and EN/pt-BR reports. Confirm hosting, egress isolation and quotas before provisioning.
- Phase 2 requires owner approval for model, permitted content, retention, maximum cost per run and daily ceiling.
- Phase 3 requires identity and delivery provider choices, retention and scheduled crawl limits.
- Phase 4 requires explicit provider scopes, allowed properties, spend, API limits and agency permissions. Resolve deferrals with the owner and record scope changes on the tracker.

No ads, payments, backlink index, autonomous transactions or claims of guaranteed search inclusion. Prioritize repeatable repairs over a composite marketing score. Record baseline completion rate, time to report, skipped checks, cost per completed run and verified repairs using aggregate counts without URLs. Compare against owner observations at each gate.

Follow the [coordinator protocol](../.agents/orchestrator.md) and [production test sheet](testing.md). A production failure keeps the same milestone active.
