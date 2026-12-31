# Product design and scoring

Lead with “What can visitors and search systems learn from your site?” Offer a URL field, example report and short privacy notice. Make the first useful result free and anonymous. Provide EN and pt-BR from launch. Keep language selection independent of the audited site's language.

## Report hierarchy

1. State the inspected origin, sample size, timestamp, device, limits, failures and versions. A five-page sample cannot establish whole-site coverage.
2. Show the three highest priority repairs, then categories and page details. Each card needs an observation, source, implication, fix, effort and verification step. Group repeated template problems and list all affected URLs.
3. Separate policy, observed fetch, rendered output, measured lab results and model interpretation. Unknown access or indexing stays unknown. Never infer actual bot visits from robots rules. Training permission is a preference. Optional llms.txt, arbitrary word counts and special AI schema earn no points.
4. In Phase 2 add a cited business summary, owner intent comparison, editable question set and discrepancies. In Phase 3 add history, diff and sharing. In Phase 4 show observed third-party data in separate panels with source and sample size.

Example finding — “The product page shows R$129. The structured offer lists R$119 for the same variant. Confirm the current price and generate both from one field. Rerun the product audit and check both excerpts.” If currency or variant is ambiguous, request review.

## Reproducible scoring v1

Use stable rule IDs and one result per rule per applicable page. Count site-wide rules once. Pass = 1, warning = 0.5, fail = 0. Weights for high, medium and low impact are 3, 2 and 1. Score each category as 100 times weighted earned points divided by evaluated weight. Round once. Show evaluated weight divided by applicable weight as coverage. Unknown checks affect coverage only. Exclude irrelevant and informational rules. Suppress scores below 60% coverage or with zero evaluated weight.

Example with a high pass, medium warning, low failure and medium unknown gives 4/6 or 67 points and 6/8 or 75% coverage. Keep category scores separate. Show blocked roots as blocked. No synthetic probability of ranking, recommendation or citation. Sort repairs by blocking impact, severity, affected pages, lower effort and rule ID. Label AI suggestions separately. Publish version, references and rule changes. Require owner approval for scoring changes.

## Interaction states

Support empty, invalid, queued, running, partial, denied, expired, over quota, provider disabled and retry states. Preserve technical output when optional modules fail. Never use color alone. Support keyboard-only operation, visible focus, announced status changes, reduced motion, responsive tables and 320px widths. Use synthetic example data clearly labeled. Avoid exposing private reports to indexing, previews or analytics.

## Reference points

Recheck primary guidance before implementing or revising rules. Record source and review date per rule.

- [Google AI search guidance](https://developers.google.com/search/docs/fundamentals/ai-optimization-guide)
- [OpenAI crawler purposes](https://developers.openai.com/api/docs/bots)
- [Google merchant listings](https://developers.google.com/search/docs/appearance/structured-data/merchant-listing)
- [Robots exclusion protocol](https://www.rfc-editor.org/rfc/rfc9309)
