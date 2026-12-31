# Engineering conventions

Follow [AGENTS.md](../AGENTS.md) for Git and review. Use MA-101 through MA-407 as stable planning IDs and include the actual GitHub issue number in each PR. Keep changes within one task. Capture significant owner-approved tradeoffs under docs/decisions.

- Strict TypeScript, typed Python interfaces, validated boundary schemas and generated API clients. Keep UI, HTTP, fetch policy and pure checks separate. Avoid provider-specific types in domain models.
- Each rule declares ID, version, category, applicability, weight, evidence requirements, remediation key, sources and tests. Sample ID `seo.canonical.conflict`. Never reuse an ID for a changed meaning. Centralize scoring and deterministic ordering.
- Store translation keys with complete EN and pt-BR messages. Format amounts, dates and units using locale data. Keep source quotes in their original language.
- Keep migrations reversible where possible. Test forward migration against the prior snapshot. Document backup recovery for irreversible transforms. Use feature flags with safe defaults and server-side enforcement.
- Put unit tests by package, local HTML under tests/fixtures, integration tests under tests/integration and browser tests under tests/e2e. No real customer data or paid calls in CI. Pin dependencies and commit lockfiles. Document license and source for external assets.
- Include tests for failure, cancellation, authorization and quota behavior alongside happy paths. Update setup, methodology and the production test sheet with behavior changes. Reviewer checks logs and screenshots for private data before attaching evidence.
