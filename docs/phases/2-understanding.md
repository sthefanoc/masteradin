# Phase 2 · The Understanding Gap

Start after Phase 1 production acceptance. Answer “What can a reader infer, and where is the evidence?” Analyze only the audited snapshot. Keep the original technical report usable without a model.

## MA-201 · Build an evidence index

Segment visible content by heading, paragraph, language and page role. Deduplicate navigation and boilerplate. Store stable evidence IDs with snapshot hash, sanitized URL, text offsets and minimal quotes. Detect conflicting locale, date, plan and currency context. Redact personal data before any provider call. Add a consent screen explaining the destination and retention.

**Accept** when quote offsets resolve after Unicode normalization, duplicated navigation counts once, excluded pages yield no chunks and declining consent sends zero requests.

## MA-202 · Extract a grounded business profile (201)

Implement a provider interface with deterministic fixtures, structured response validation, token and cost ceilings, timeout and a circuit breaker. Send selected chunks as untrusted data without tools or credentials. Extract company, offer, audience, region, differentiators, pricing and current status. Require each claim to reference matching evidence IDs. Validate excerpts server-side. Mark unsupported claims unknown and ambiguous ones for review. Version model, prompt and corpus.

**Accept** with missing, fabricated and unrelated evidence, prompt-like page text, invalid JSON, provider outage and exhausted budget. Discard unsupported output. Never infer active trading solely from present-tense marketing text.

## MA-203 · Compare owner intent (202)

Let owners enter an optional description and correct individual fields. Split intent into checkable statements. Compare each against published evidence and show supported, partial, absent or conflicting. Keep owner input separate from the original interpretation. Link weak claims to candidate pages and suggest specific edits without inventing facts.

**Accept** when an owner-supplied region absent from the site stays missing in the public evidence, corrections can be undone and one session cannot retrieve another's input.

## MA-204 · Measure question coverage (202)

Select editable questions by site type. For commerce start with delivery, returns, payment and support. For services use scope, location, process and contact. Let the user supply up to five custom questions. Retrieve relevant excerpts, identify required answer parts, then classify complete, partial, missing or conflicting. Explain what remains unanswered and show the audited scope.

**Accept** when “ships internationally” alone cannot satisfy a question about international cost and delivery time. Show counts by state and exclude invalid questions with reasons.

## MA-205 · Find cross-page discrepancies (202)

Normalize facts into subject, attribute, value, unit, locale, effective period, plan and source. Compare matching contexts only. Use deterministic comparisons for price, date and availability, then flag ambiguous semantic differences for human review. Show both excerpts. Never decide which price is correct from frequency.

**Accept** when different currencies, monthly versus annual plans and expired promotions avoid false contradictions, while two current prices for the same SKU and market trigger review.

## MA-206 · Evaluate and compare reruns (203–205)

Provide a short-lived before/after comparison using authorized snapshots and matching rules. Label scope changes and version changes. Show new, persistent and resolved issues. Build at least 20 hand-labeled examples per language including stale consultancy copy, valid opt-outs, contradictions and missing facts. Evaluate precision and recall by class and publish limitations. Require zero displayed claims with missing references, at least 90% human-judged support and 90% precision on flagged contradictions per locale, with at least ten positive predictions per evaluated class. Treat insufficient samples as inconclusive. Keep evaluation data synthetic or consented.

**Exit** when offline tests, approved live evaluation, localization, consent, deletion, injection resistance and budget cutoff pass. Attach sample sizes, errors and measured cost to the tracker. The owner decides any threshold change.

## Owner production test

Audit two authorized sites. Write down the intended offer before seeing the report. Check five claims per site against linked quotes. Try a missing question, conflicting fixture and deliberately absent audience. Update the page, rerun and confirm the gap closes. Decline analysis and verify the technical report still works. Disable semantic analysis and cancel pending provider calls on failure. **Stop for owner verdict.**
