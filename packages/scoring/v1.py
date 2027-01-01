"""Stable category weights. Round once, half up, only after the coverage gate."""

from collections.abc import Iterable

from packages.audit_engine.models import Analysis, Score


def percent(part: int, total: int) -> int:
    return (200 * part + total) // (2 * total)


def scores(pages: Iterable[Analysis | None]) -> list[Score]:
    buckets: dict[str, list[int]] = {}
    for page in pages:
        if page is None:
            continue
        for finding in page.findings:
            if not finding.weight or finding.status in ("irrelevant", "info"):
                continue
            totals = buckets.setdefault(finding.category, [0, 0, 0])
            totals[0] += finding.weight
            if finding.status == "unknown":
                continue
            totals[1] += finding.weight
            totals[2] += (
                finding.weight * {"pass": 2, "warning": 1, "fail": 0}[finding.status]
            )
    return [
        Score(
            category=category,
            applicable=total,
            evaluated=evaluated,
            coverage=percent(evaluated, total),
            score=percent(earned, 2 * evaluated)
            if evaluated and 5 * evaluated >= 3 * total
            else None,
        )
        for category, (total, evaluated, earned) in sorted(buckets.items())
    ]
