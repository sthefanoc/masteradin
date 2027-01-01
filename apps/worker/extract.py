"""Extract bounded evidence without storing HTML or raw renderer output."""

import re
from datetime import UTC, datetime
from typing import Any

from packages.audit_engine.analyze import analyze
from packages.crawler.policy import canonical


def extract(event: dict[str, Any]) -> dict[str, Any]:
    if "skip" in event:
        result: dict[str, Any] = {
            "url": canonical(event["url"]),
            "status": None,
            "skip": event["skip"],
            "observedAt": datetime.now(UTC),
            "evidence": [],
            "analysis": None,
        }
        match = re.fullmatch(r"http_(\d{3})", event["skip"])
        if match:
            check, observed = analyze(
                {"url": result["url"], "depth": 1, "status": int(match[1])}
            )
            # Only the status was measured. No markup or browser was sampled.
            check.findings = [
                finding for finding in check.findings if finding.rule == "fetch.status"
            ]
            finding = check.findings[0]
            result["evidence"] = [observed[finding.evidenceIndex]]
            finding.evidenceIndex = 0
            result["analysis"] = check.model_dump(mode="json")
        return result
    page = event["page"]
    analysis, evidence = analyze(page)
    return {
        "url": canonical(page["url"]),
        "observedAt": page["observedAt"],
        "status": page["status"],
        "skip": None,
        "evidence": evidence,
        "analysis": analysis.model_dump(mode="json"),
    }
