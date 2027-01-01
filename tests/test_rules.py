from pathlib import Path
from typing import Any

import pytest

from apps.worker.extract import extract
from packages.audit_engine.analyze import analyze
from packages.audit_engine.models import Analysis
from packages.audit_engine.registry import RULES
from packages.scoring.v1 import scores

OFFER = Path("tests/fixtures/offer.html").read_text()
URL = "http://fixture.example/produto"
NOW = "2027-01-01T00:00:00Z"


def page(html: str = OFFER, **kwargs: Any) -> dict[str, Any]:
    return {
        "url": URL,
        "html": html,
        "status": 200,
        "depth": 1,
        "observedAt": NOW,
        "robots": "",
        "redirects": [],
        **kwargs,
    }


def statuses(data: dict[str, Any]) -> dict[str, str]:
    report, evidence = analyze(data)
    assert len(report.findings) == len(evidence) == len(RULES)
    assert {f.rule for f in report.findings} == set(RULES)
    for f in report.findings:
        assert f.version == 1 and f.remediation == f.rule
        assert f.source.startswith("https://") and RULES[f.rule].reviewed
        assert evidence[f.evidenceIndex]["selector"] == RULES[f.rule].selector
    return {f.rule: f.status for f in report.findings}


def test_offer_graph_and_discovery() -> None:
    result = statuses(page())
    for key in (
        "seo.title",
        "seo.heading",
        "seo.description",
        "seo.links",
        "seo.canonical",
        "fetch.status",
        "fetch.redirects",
        "access.language",
        "access.alt",
        "schema.syntax",
        "schema.type",
        "schema.price",
        "schema.priceCurrency",
        "schema.availability",
    ):
        assert result[key] == "pass"
    assert (
        result["render.viewport"]
        == result["access.axe"]
        == result["lab.mobile"]
        == "irrelevant"
    )


@pytest.mark.parametrize(
    "before,after,rule,status",
    [
        ("R$129,00", "R$119,00", "schema.price", "fail"),
        ("R$129,00", "USD 129", "schema.priceCurrency", "fail"),
        ("R$129,00", "USD 129", "schema.price", "unknown"),
        ("Em estoque", "Esgotado", "schema.availability", "fail"),
        ("R$129,00", "R$129,00 R$149,90", "schema.price", "unknown"),
        ('"price":"129.00",', "", "schema.price", "irrelevant"),
        ('"Product"', '"Other"', "schema.type", "unknown"),
        ('"Product"', '"Product","hasVariant":{}', "schema.price", "unknown"),
        ('"name":"Caneca azul",', "", "schema.type", "fail"),
        ('"@graph":', '"@graph"', "schema.syntax", "fail"),
        ("<h1>", "<div>", "seo.heading", "fail"),
        (' alt="Caneca"', "", "access.alt", "fail"),
        ('lang="pt-BR"', "", "access.language", "fail"),
        (
            'href="/produto"',
            'href="/produto"><link rel="canonical" href="/other"',
            "seo.canonical",
            "fail",
        ),
        (
            'href="/produto"',
            'href="/produto?token=private"',
            "seo.canonical",
            "unknown",
        ),
        ('href="/contato"', 'href="https://example.com/"', "seo.links", "warning"),
    ],
)
def test_variations(before: str, after: str, rule: str, status: str) -> None:
    assert statuses(page(OFFER.replace(before, after)))[rule] == status


def test_policy_not_observation_or_penalty() -> None:
    disabled = (
        "User-agent: GPTBot\nDisallow: /\nUser-agent: Bingbot\nDisallow: /produto"
    )
    report, evidence = analyze(
        page(robots=disabled, xRobotsTag="nosnippet, noindex", redirects=[301, 302])
    )
    by_rule = {f.rule: f for f in report.findings}
    assert report.crawlers == {
        "Googlebot": "allow",
        "Bingbot": "disallow",
        "OAI-SearchBot": "allow",
        "GPTBot": "disallow",
    }
    assert (
        report.redirects == [301, 302]
        and by_rule["fetch.redirects"].status == "warning"
    )
    assert (
        evidence[by_rule["policy.snippet"].evidenceIndex]["excerpt"]
        == "max-snippet:30, nosnippet"
    )
    assert scores([report]) == scores([analyze(page(redirects=[301, 302]))[0]])
    assert statuses(page(robots="invalid"))["policy.Googlebot"] == "unknown"


def render() -> dict[str, Any]:
    return {
        "devices": [
            {
                "device": key,
                "width": width,
                "height": 800,
                "observedAt": NOW,
                "text": "Caneca azul R$129,00 Em estoque",
                "clipped": False,
                "overflow": False,
                "controls": True,
                "focus": True,
                "axe": {"violations": [], "incomplete": 0},
            }
            for key, width in [("mobile", 390), ("desktop", 1280)]
        ],
        "lab": {
            "version": "13.9.1",
            "observedAt": NOW,
            "fcpMs": 21.2,
            "lcpMs": 34,
            "cls": 0,
            "omitted": 0,
        },
    }


def test_devices_and_lab() -> None:
    browser = render()
    sample = page(depth=0, render=browser)
    result = statuses(sample)
    assert (
        result["render.viewport"]
        == result["render.overflow"]
        == result["access.axe"]
        == result["access.focus"]
        == "pass"
    )
    report = analyze(sample)[0]
    assert (
        report.lab
        and report.lab.scope == "isolated_replay"
        and report.lab.device == "mobile"
        and report.lab.observedAt.year == 2027
    )
    assert report.devices[0].textChanged and not report.gaps
    browser["devices"][0].update(
        overflow=True, focus=False, axe={"violations": ["image-alt"], "incomplete": 2}
    )
    browser["lab"].update(omitted=2, lcpMs=None)
    result = statuses(sample)
    assert result["render.overflow"] == result["access.axe"] == "fail"
    assert result["access.focus"] == "warning"
    assert set(analyze(sample)[0].gaps) == {
        "lab_omitted",
        "lab_incomplete",
        "axe_incomplete",
    }


def test_browser_failure_retains_html() -> None:
    result = statuses(page(depth=0, render={"error": "browser_unavailable"}))
    assert result["seo.title"] == "pass"
    assert (
        result["schema.price"]
        == result["access.axe"]
        == result["lab.mobile"]
        == "unknown"
    )
    plain = statuses(page("<img alt=''>"))
    assert plain["seo.title"] == "fail" and plain["schema.syntax"] == "irrelevant"
    assert statuses(page("<base href='javascript:bad'>"))["seo.title"] == "unknown"


def test_evidence_and_failed_response() -> None:
    result = extract(
        {
            "page": page(
                "<title>buyer@example.org token=private</title><p>unrelated private text</p>"
            )
        }
    )
    assert "private" not in str(result) and "buyer@" not in str(result)
    assert statuses(page("<title>Store</title>"))["access.alt"] == "irrelevant"
    failed = extract({"skip": "http_404", "url": URL})
    assert failed["analysis"]["findings"][0]["status"] == "fail"
    assert failed["evidence"][0]["excerpt"] == "404"
    assert extract({"skip": "robots_denied", "url": URL})["analysis"] is None


def test_scoring_gate_and_rounding() -> None:
    report = analyze(page())[0]
    rules = {f.rule: f for f in report.findings}
    example: Analysis = report.model_copy(deep=True)
    example.findings = [
        rules[k] for k in ("seo.title", "seo.heading", "seo.links", "seo.canonical")
    ]
    example.findings[1].status = "warning"
    example.findings[2].status = "fail"
    example.findings[3].status = "unknown"
    score = scores([None, example])[0]
    assert (score.score, score.coverage, score.evaluated, score.applicable) == (
        67,
        75,
        6,
        8,
    )
    example.findings[0].status = "unknown"
    assert scores([example])[0].score is None
    for f in example.findings:
        f.status = "unknown"
    assert scores([example])[0].coverage == 0 and scores([example])[0].score is None


@pytest.mark.parametrize(
    "phrase",
    [
        "Not in stock",
        "Não está em estoque",
        "Isn't in stock",
        "Sem produtos em estoque",
    ],
)
def test_negated_stock_stays_unknown(phrase: str) -> None:
    assert (
        statuses(page(OFFER.replace("Em estoque", phrase)))["schema.availability"]
        == "unknown"
    )


@pytest.mark.parametrize(
    "replacement",
    [
        "https://unsupported.example/InStock",
        "https://schema.org.evil.example/InStock",
        "stock/InStock",
    ],
)
def test_unsupported_stock_identifier(replacement: str) -> None:
    sample = OFFER.replace("https://schema.org/InStock", replacement)
    assert statuses(page(sample))["schema.availability"] == "unknown"


@pytest.mark.parametrize(
    "before,after",
    [
        (
            '"@type":"Product"',
            '"@context":"https://unsupported.example","@type":"Product"',
        ),
        ('"@type":"Offer"', '"@context":{"price":"other"},"@type":"Offer"'),
        (
            '"@type":"Offer"',
            '"@type":"Offer","@id":"#oferta","price":0},{"@type":"Offer"',
        ),
    ],
)
def test_unsupported_or_ambiguous_graph(before: str, after: str) -> None:
    data = statuses(page(OFFER.replace(before, after)))
    assert data["schema.syntax"] == "pass"
    for field in ("type", "availability", "price", "priceCurrency"):
        assert data["schema." + field] == "unknown"


@pytest.mark.parametrize(
    "second", ["R$139,00.", "R$1.299,00", "$139.00", "1.299,00 EUR", "£129"]
)
def test_ambiguous_money_signals(second: str) -> None:
    data = statuses(page(OFFER.replace("R$129,00", "R$129,00 ou " + second)))
    assert data["schema.price"] == data["schema.priceCurrency"] == "unknown"
