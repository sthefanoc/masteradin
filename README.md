# Masteradin

Masteradin will help website owners find three kinds of problems. Can a crawler reach the page? Can a reader understand the offer? Can customers find reliable answers? Each finding should link to evidence, a repair and a way to check it.

**Phase 1 anonymous jobs.** Run `make bootstrap` and `make check` to exercise the [local stack](docs/setup.md). The [audit API](docs/jobs.md) accepts local fixture submissions. Public submissions remain disabled by default. Work starts on `staging`. The default `production` branch only receives owner-approved milestones.

## Start one phase

After this planning PR lands, open a Codex session with the repository on `staging`. Give it this instruction (also usable as a Codex CLI prompt from the repository root).

```text
Act as the Masteradin orchestrator. Read AGENTS.md and .agents/orchestrator.md.
Implement Phase 1 only. Coordinate the workers, independent reviews and CI,
then open the promotion PR and stop. I will promote, deploy and test production.
```

This is an agent playbook. There is no unattended deployment job. Each later phase needs a new assignment and the owner's recorded production verdict. See [orchestration](.agents/orchestrator.md) for the resume protocol.

| Milestone | Owner can test | Implementation plan |
|---|---|---|
| 1 | Audit a public URL without signing up | [Technical audit](docs/phases/1-audit.md) |
| 2 | Compare the intended message with published evidence | [Understanding Gap](docs/phases/2-understanding.md) |
| 3 | Discover changes over time and share selected results | [Monitoring](docs/phases/3-monitoring.md) |
| 4 | Validate advanced capabilities individually | [Integrations](docs/phases/4-integrations.md) |

## Working references

- [Roadmap and dependencies](docs/roadmap.md) · [Product design and scoring](docs/design.md)
- [Architecture and data boundaries](docs/architecture.md) · [Engineering conventions](docs/conventions.md)
- [Setup](docs/setup.md) · [Test sheet and production handoff](docs/testing.md)
- [Contributor rules](AGENTS.md) · [Branch decision](docs/decisions/0001-branch-and-merge-workflow.md)
