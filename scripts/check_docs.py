"""Validate the planning packet without network access."""

import re
from pathlib import Path

root = Path(__file__).resolve().parents[1]
files = [root / name for name in ("README.md", "AGENTS.md", ".agents/orchestrator.md")]
files.extend((root / "docs").rglob("*.md"))
for path in files:
    body = path.read_text(encoding="utf-8")
    if body.count("```") % 2:
        raise SystemExit(f"Unclosed code fence in {path}")
    for link in re.findall(
        r"\]\(([^)]+)\)", re.sub(r"```.*?```", "", body, flags=re.DOTALL)
    ):
        target = link.split("#")[0]
        if target and "://" not in target and not (path.parent / target).is_file():
            raise SystemExit(f"Broken link in {path}: {link}")

plans = sorted((root / "docs/phases").glob("*.md"))
if len(plans) != 4:
    raise SystemExit("Expected four phase plans")
for phase, (plan, count) in enumerate(zip(plans, (6, 6, 7, 7)), 1):
    body = plan.read_text(encoding="utf-8")
    tasks = re.findall(r"^## MA-(\d+) ", body, flags=re.MULTILINE)
    if tasks != [f"{phase}{n:02d}" for n in range(1, count + 1)]:
        raise SystemExit(f"Unexpected task sequence in {plan}")
    for marker in ("**Exit**", "## Owner production test", "**Stop"):
        if marker not in body:
            raise SystemExit(f"Missing {marker} in {plan}")
print(f"Validated {len(files)} documents, four phase gates and 26 task IDs")
