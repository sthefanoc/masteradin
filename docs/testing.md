# Test sheet and production handoff

## Required staging checks

QA records commands, environment, commit, time, outcomes and sanitized evidence. Never check off a test based on intention. The GitHub Actions check job runs make bootstrap and make check on a fresh runner. See [setup](setup.md) for current coverage and limitations.

- [ ] Fresh locked install, build, lint, types and unit checks pass. Migration from blank and previous versions succeeds. Backup restore rehearsed.
- [ ] Local integration fixtures cover allow, deny, partial, timeout, retry, cancellation, quota, deletion and provider outage. Inspect origin request counts.
- [ ] Browser flow works at 320px and desktop, EN and pt-BR, keyboard and screen-reader smoke. Check loading, failure and recovery states.
- [ ] No tokens, submitted text, raw URLs or private results in logs, analytics or public caches. Test separate sessions and all enabled roles.
- [ ] Run the assigned phase's exit criteria and previous regression suites. Record throughput, queue drain, memory, cost, worst observed latency and skipped checks against approved limits.
- [ ] Confirm all task issues resolved, exact staging SHA tested, CI green and release branch identical. No unresolved release blockers.

### Anonymous job checks

- [ ] Run `make check` against a clean project. Confirm storage isolation, concurrent duplicate submissions, all three quota buckets, lease recovery, blocked and partial reports, deletion and expiry. See [job behavior](jobs.md).
- [ ] Confirm a real secure browser accepts the session cookie on the configured origin and retains ownership through refresh. The isolated HTTP smoke client holds the cookie in memory for its API requests.
- [ ] Verify the ingress passes the intended network identity to the trusted application boundary before enabling public submissions.

## Technical audit evidence

Run make check with the isolated fixture stack. Verify both device observations, real axe results, a mobile Lighthouse paint measurement and zero denied origin hits. Confirm that the product reports a mismatch between the visible 129 and declared 119. Inspect [scope gaps](methodology.md) and private evidence. Verify declared GPTBot exclusions have no score effect and a browser outage preserves HTML checks.

## Handoff for the promotion PR

Copy this block and complete it. Leave production fields for the owner.

```text
Phase / tracker / task PRs
Validated staging SHA / promotion branch / CI run / QA evidence
Scope and owner-approved exceptions
Artifacts and environment changes / feature flags / cost limits
Backup ID and restore rehearsal / migration order
Deployment commands and health checks for selected host
Production sample plan / expected results / stop conditions
Rollback commands / previous known good artifact
Outstanding risks
Owner production SHA / deployment time / observed results / verdict
```

## Owner-only production gate

1. Review the frozen diff and evidence. If changes are required, return them to staging. Approve and merge the promotion only when satisfied. Record actual production SHA. Back up current state and retain previous artifacts.
2. Deploy the merged revision manually using the tested runbook. Check deployed version, readiness, storage and queues. Enable new features incrementally for owner testing. Confirm disabled paths make no external calls.
3. Run the live checklist in [Phase 1](phases/1-audit.md), [Phase 2](phases/2-understanding.md), [Phase 3](phases/3-monitoring.md) or [Phase 4](phases/4-integrations.md) as applicable. Use authorized real sites and test accounts. Record expected versus observed values, locale, device, timestamps, costs and failures privately. Post only sanitized summaries.
4. Stop on data leakage, unauthorized requests, incorrect access, broken core flows, runaway spending or material wrong results. Disable affected features, pause workers, preserve sanitized diagnostics, revert to compatible artifacts and verify recovery. Restore data only if necessary under owner control. Record FAIL and request a same-phase repair. No advancement.
5. On success post the owner comment in the [resume protocol](../.agents/orchestrator.md) with the deployed full SHA. A separate new assignment is required to proceed. After Phase 4 close the tracker and retain the evidence.

## Coordinator dry runs

Before first use, walk through missing approval, stale SHA, failed CI, a new commit after approval, a pending promotion and a failed live test. In each case confirm the coordinator stops or routes a repair without advancing. These are human/agent gates. The docs check does not enforce GitHub permissions or validate live verdicts.
