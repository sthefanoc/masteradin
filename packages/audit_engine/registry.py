"""Rule version 1. Stable IDs double as localization and remediation keys."""

from dataclasses import dataclass
from typing import Literal

SEO = "https://developers.google.com/search/docs/fundamentals/seo-starter-guide"
POLICY = "https://developers.google.com/search/docs/crawling-indexing/robots-meta-tag"
WCAG = "https://www.w3.org/TR/WCAG22/"
MERCHANT = "https://developers.google.com/search/docs/appearance/structured-data/merchant-listing"
BOTS = "https://developers.openai.com/api/docs/bots"
RFC = "https://www.rfc-editor.org/rfc/rfc9309"
LAB = "https://developer.chrome.com/docs/lighthouse/performance/performance-scoring"
JSONLD = "https://www.w3.org/TR/json-ld11/"


@dataclass(frozen=True)
class Rule:
    selector: str
    weight: int
    source: str
    applies: str = "html"
    effort: Literal["low", "medium", "high"] = "low"
    version: int = 1
    reviewed: str = "2027-01-01"

    @property
    def severity(self) -> Literal["info", "low", "medium", "high"]:
        if self.weight == 3:
            return "high"
        if self.weight == 2:
            return "medium"
        return "low" if self.weight else "info"


RULES = {
    "seo.title": Rule("title", 3, SEO),
    "seo.description": Rule("meta[name=description]", 1, SEO),
    "seo.heading": Rule("h1", 2, SEO),
    "seo.canonical": Rule("link[rel=canonical]", 2, SEO),
    "seo.links": Rule("a[href]", 1, SEO),
    "access.alt": Rule("img", 2, WCAG, "images"),
    "access.language": Rule("html[lang]", 2, WCAG),
    "fetch.status": Rule("HTTP", 3, SEO, "response", "medium"),
    "fetch.redirects": Rule("HTTP redirects", 1, SEO, "response", "medium"),
    "policy.meta": Rule("meta[name=robots]", 0, POLICY),
    "policy.header": Rule("X-Robots-Tag", 0, POLICY, "response"),
    "policy.snippet": Rule("snippet", 0, POLICY),
    **{
        "policy." + bot: Rule("robots.txt", 0, source, "robots")
        for bot, source in [
            ("Googlebot", RFC),
            ("Bingbot", RFC),
            ("OAI-SearchBot", BOTS),
            ("GPTBot", BOTS),
        ]
    },
    "schema.syntax": Rule(
        "script[type=application/ld+json]", 2, JSONLD, "jsonld", "medium"
    ),
    "schema.type": Rule("@type", 2, MERCHANT, "jsonld", "medium"),
    **{
        "schema." + field: Rule(
            "Product.offers." + field, 3, MERCHANT, "product", "medium"
        )
        for field in ("price", "priceCurrency", "availability")
    },
    "render.viewport": Rule("meta[name=viewport]", 2, WCAG, "root"),
    "render.text": Rule("body", 0, SEO, "root"),
    "render.overflow": Rule("documentElement", 2, WCAG, "root", "medium"),
    "access.focus": Rule("Tab", 2, WCAG, "root", "medium"),
    "access.axe": Rule("axe-core", 2, WCAG, "root", "medium"),
    "lab.mobile": Rule("Lighthouse", 0, LAB, "root"),
}
