# Phase 3 · History, monitoring and sharing

Start after Phase 2 production acceptance. Preserve anonymous use. Give returning owners control of stored reports, recurring traffic and recipients.

## MA-301 · Accounts and project boundaries

Integrate the approved identity adapter, verified sign-in, secure sessions, logout and deletion. Add users, workspaces, memberships and projects. Authorize every operation against the authenticated workspace on the server. Allow claiming an anonymous report only with its secret and explicit consent. Rotate the secret atomically.

**Accept** with two unrelated accounts, expired sessions, concurrent claim attempts and direct API access tests. Membership removal immediately removes access including queued exports.

## MA-302 · Saved sites and snapshots (301)

Persist projects with canonical origin, locale, timezone, retention and verification state. Verify control via an expiring DNS or hosted-file challenge before scheduling. Require periodic revalidation. Store immutable report summaries and minimal evidence linked to rule, model and crawl versions. Add paginated history, export and deletion. Default to 90 days for saved reports pending owner confirmation.

**Accept** when unrelated hosts fail verification, an origin change invalidates proof, a deleted project cancels work and expired snapshots leave no active share or cached copy.

## MA-303 · Reliable schedules (302)

Support weekly and monthly runs with local timezone, next UTC execution, pause and resume. Define the last valid day for short months and run once across daylight-saving transitions. Enqueue with a unique schedule/slot key and transaction-backed outbox. Recheck ownership, consent, quotas and robots on execution. Skip stale slots after downtime and avoid overlapping jobs. Provide global and project pause controls.

**Accept** with simulated clock transitions, concurrent schedulers, worker restart, revoked verification and quota exhaustion. Each due slot produces at most one logical audit.

## MA-304 · Meaningful changes (303)

Compare against the latest comparable completed snapshot. Match stable normalized page, rule and subject keys. Group new, resolved, persistent, changed and no-longer-observed findings. Separate crawl failures, rule changes and model changes. Suppress volatile lab noise using repeat measurements before alerting.

**Accept** when a missing page on partial crawl never resolves its previous findings and a rules upgrade cannot manufacture a regression alert.

## MA-305 · Opt-in notifications (304)

Deliver verified recipients a localized digest using a provider adapter and a deduplicated outbox. Include a signed-in report link and one-click unsubscribe. Exclude private excerpts. Check opt-in on every send attempt, cap retries and handle bounces. Record delivery status without message bodies.

**Accept** with a sink mailbox, duplicate callbacks, provider failure, unsubscribe during retry and a confirmed owner-only live delivery before general enablement.

## MA-306 · Revocable sharing (304)

Preview a redacted read-only report before creating a random scoped link. Default expiry seven days. Store only a token digest. Remove owner input, sensitive query strings and internal IDs. Disable indexing, third-party resources, referrers and caching. Recheck expiry, revocation and project status on every view and download.

**Accept** when an anonymous viewer sees only selected data and loses access immediately after revocation. Explain that previously downloaded copies cannot be recalled.

## MA-307 · Operations and lifecycle (305, 306)

Add queue lag, missed schedules, delivery failure and purge monitoring. Rehearse backup recovery in isolation, including replay of deletions. Document session revocation, provider outage and scheduler disablement. Verify deletion cascades and retention jobs with fake time.

**Exit** after two simulated cycles, one controlled live scheduled run, a verified change, a single digest, a revoked share and complete tenant isolation tests. Re-run anonymous Phase 1 and Phase 2 smoke checks.

## Owner production test

Use two owner-controlled accounts and a verified domain. Save an audit, run a scheduled slot using a short-lived owner test schedule, change a real page and confirm one meaningful alert. Check another account cannot view it. Open a share in a private window, revoke and reload. Unsubscribe, pause and delete the test project. Inspect queued jobs. Disable scheduling, sending and sharing on failure while preserving read-only history. **Stop for owner verdict.**
