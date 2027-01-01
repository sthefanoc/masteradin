"""Convert ephemeral page observations into bounded evidence and versioned checks."""

import re
from typing import Any

from packages.audit_engine.html import Document, clean, evidence
from packages.audit_engine.models import Analysis, Device, Finding, Lab, Status
from packages.audit_engine.product import structured
from packages.audit_engine.registry import RULES
from packages.crawler import robots
from packages.crawler.policy import Denied, canonical


def observations(
    render: dict[str, Any], initial: str | None, gaps: list[str]
) -> tuple[list[Device], Lab | None, str | None]:
    devices = []
    texts = []
    for data in render.get("devices", [])[:2]:
        try:
            text = clean(data["text"])
            changed = None if data["clipped"] or initial is None else text != initial
            axe = data.get("axe")
            device = Device(
                device=data["device"],
                width=data["width"],
                height=data["height"],
                observedAt=data["observedAt"],
                textChanged=changed,
                overflow=data["overflow"],
                controls=data["controls"],
                focus=data["focus"],
                violations=axe["violations"] if axe else None,
                incomplete=axe["incomplete"] if axe else None,
            )
            if data["clipped"]:
                gaps.append("text_limit")
            else:
                texts.append(text)
            if not axe or device.incomplete:
                gaps.append("axe_incomplete")
            devices.append(device)
        except (TypeError, KeyError, ValueError):
            gaps.append("observation_unavailable")
    if len(devices) != 2:
        gaps.append("browser_unavailable")
    if render.get("omitted") or render.get("truncated"):
        gaps.append("resources_omitted")
    lab = None
    try:
        lab = Lab(device="mobile", scope="isolated_replay", **render["lab"])
        if lab.omitted:
            gaps.append("lab_omitted")
        if None in (lab.fcpMs, lab.lcpMs, lab.cls):
            gaps.append("lab_incomplete")
    except (KeyError, TypeError, ValueError):
        gaps.append("lab_unavailable")
    return devices, lab, texts[0] if len(texts) == 2 and texts[0] == texts[1] else None


def analyze(page: dict[str, Any]) -> tuple[Analysis, list[dict[str, str]]]:
    url = page["url"]
    root = page.get("depth", 0) == 0
    gaps: list[str] = []
    evidence_list: list[dict[str, str]] = []
    results: dict[str, tuple[Status, str]] = {}
    crawlers: dict[str, str] = {}
    redirects = page.get("redirects", [])
    results["fetch.status"] = (
        "pass" if page["status"] == 200 else "fail",
        str(page["status"]),
    )
    results["fetch.redirects"] = (
        "warning" if len(redirects) > 1 else "pass",
        str(redirects),
    )
    header = page.get("xRobotsTag", "")
    results["policy.header"] = ("info", header or "absent")
    try:
        groups = robots.parse(page["robots"].encode())
        for bot in ("Googlebot", "Bingbot", "OAI-SearchBot", "GPTBot"):
            crawlers[bot] = "allow" if robots.allowed(groups, url, bot) else "disallow"
            results["policy." + bot] = ("info", crawlers[bot])
    except (KeyError, ValueError, Denied):
        gaps.append("robots_unavailable")
        crawlers = dict.fromkeys(
            ("Googlebot", "Bingbot", "OAI-SearchBot", "GPTBot"), "unknown"
        )

    initial = None
    doc = Document(url)
    try:
        doc.feed(page["html"])
        doc.close()
        if doc.active == "ld":
            raise ValueError("incomplete_script")
    except (ValueError, AssertionError, Denied, KeyError):
        gaps.append("markup_unavailable")
    else:
        initial = clean(" ".join(doc.parts))
        title = clean(doc.title[0]) if doc.title else ""
        results["seo.title"] = (
            "fail" if not title else "warning" if len(doc.title) > 1 else "pass",
            title or "absent",
        )
        description = doc.description[0] if doc.description else ""
        results["seo.description"] = (
            "pass" if description and len(doc.description) == 1 else "warning",
            description or "absent",
        )
        heading = clean(doc.h1[0]) if doc.h1 else ""
        jump = any(b > a + 1 for a, b in zip(doc.headings, doc.headings[1:]))
        results["seo.heading"] = (
            "fail" if not heading else "warning" if jump or len(doc.h1) > 1 else "pass",
            heading or "absent",
        )
        targets = set()
        try:
            for href in doc.canonicals:
                targets.add(canonical(href, doc.base))
            results["seo.canonical"] = (
                ("fail", "conflict")
                if len(targets) > 1
                else ("pass", "self")
                if url in targets
                else ("info", "alternate")
                if targets
                else ("warning", "absent")
            )
        except Denied:
            results["seo.canonical"] = ("unknown", "unsupported")
        count = doc.internal()
        results["seo.links"] = (
            "pass" if count else "unknown" if len(doc.links) > 256 else "warning",
            str(count),
        )
        results["access.alt"] = (
            "irrelevant" if not doc.images else "fail" if doc.missing_alt else "pass",
            f"{doc.missing_alt}/{doc.images}",
        )
        results["access.language"] = (
            "pass"
            if re.fullmatch("[a-zA-Z]{2,8}(-[a-zA-Z0-9]{1,8})*", doc.lang)
            else "fail",
            doc.lang or "absent",
        )
        meta = ", ".join(doc.robots)
        results["policy.meta"] = ("info", meta or "absent")
        snippets = re.findall(
            r"\b(?:nosnippet|max-snippet\s*:\s*-?\d+|max-image-preview\s*:\s*\w+|max-video-preview\s*:\s*-?\d+)\b",
            meta + ", " + header,
            re.IGNORECASE,
        )
        results["policy.snippet"] = ("info", ", ".join(snippets) or "absent")
        if root:
            results["render.viewport"] = (
                "pass"
                if re.search(
                    r"\bwidth\s*=\s*device-width\b", doc.viewport, re.IGNORECASE
                )
                else "fail",
                doc.viewport or "absent",
            )

    devices: list[Device] = []
    lab = None
    render = page.get("render") or {}
    visible = initial
    if root:
        devices, lab, visible = observations(render, initial, gaps)
        if len(devices) == 2:
            if all(d.textChanged is not None for d in devices):
                results["render.text"] = (
                    "info",
                    "changed" if any(d.textChanged for d in devices) else "same",
                )
            overflowing = [d.device for d in devices if d.overflow]
            results["render.overflow"] = (
                "fail" if overflowing else "pass",
                ", ".join(overflowing) or "none",
            )
            controls = [d for d in devices if d.controls]
            missing = [d.device for d in controls if not d.focus]
            results["access.focus"] = (
                "irrelevant" if not controls else "warning" if missing else "pass",
                ", ".join(missing) or "none",
            )
            violations = sorted({v for d in devices for v in d.violations or []})
            if violations or all(d.violations is not None for d in devices):
                results["access.axe"] = (
                    "fail" if violations else "pass",
                    ", ".join(violations) or "none",
                )
        if lab:
            results["lab.mobile"] = ("info", "isolated_replay")
    if initial is not None:
        for key, value in structured(doc.ld, visible).items():
            results["schema." + key] = value
    findings = []
    for key, rule in RULES.items():
        status, detail = results.get(key, ("unknown", "unavailable"))
        if rule.applies == "root" and not root:
            status, detail = "irrelevant", "outside_sample"
        findings.append(
            Finding(
                rule=key,
                version=rule.version,
                category=key.partition(".")[0],
                status=status,
                severity=rule.severity,
                weight=rule.weight,
                effort=rule.effort,
                blocking=key == "fetch.status" and status == "fail",
                confidence="review" if status in ("unknown", "warning") else "observed",
                remediation=key,
                source=rule.source,
                evidenceIndex=len(evidence_list),
            )
        )
        evidence_list.append(evidence(rule.selector, detail))
    return Analysis(
        version=1,
        findings=findings,
        redirects=redirects,
        crawlers=crawlers,
        devices=devices,
        lab=lab,
        gaps=sorted(set(gaps)),
        omitted=render.get("omitted", 0),
    ), evidence_list
