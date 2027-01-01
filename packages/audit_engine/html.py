"""Collect a bounded sample without script execution or network access."""

import hashlib
import re
from html.parser import HTMLParser

from packages.crawler.policy import Denied, canonical, origin


def clean(value: str) -> str:
    value = value.encode("utf-8", "replace").decode()
    return " ".join("".join(c for c in value if c.isprintable() or c.isspace()).split())


def evidence(selector: str, value: str) -> dict[str, str]:
    text = clean(value)
    excerpt = re.sub(
        r"(?i)\S+@\S+|https?://\S+|(?:token|password|secret|api[_-]?key)\s*[:=]\s*\S+|[a-z0-9_-]{32,}",
        "[redacted]",
        text[:1024],
    )
    return {
        "selector": selector,
        "excerpt": excerpt[:240],
        "textHash": hashlib.sha256(text.encode()).hexdigest(),
    }


class Document(HTMLParser):
    def __init__(self, url: str):
        super().__init__()
        self.url = url
        self.base = url
        self.title: list[str] = []
        self.description: list[str] = []
        self.headings: list[int] = []
        self.h1: list[str] = []
        self.lang = ""
        self.canonicals: list[str] = []
        self.robots: list[str] = []
        self.viewport = ""
        self.links: list[str] = []
        self.missing_alt = 0
        self.images = 0
        self.ld: list[str] = []
        self.parts: list[str] = []
        self.active = ""
        self.hidden: list[str] = []
        self.tags = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.tags += 1
        if self.tags > 20000:
            raise ValueError("markup_limit")
        a = {key: value or "" for key, value in attrs}
        if self.hidden:
            if tag == self.hidden[-1]:
                self.hidden.append(tag)
            return
        if (
            tag == "script"
            and a.get("type", "").lower().split(";")[0].strip() == "application/ld+json"
        ):
            self.ld.append("")
            self.active = "ld"
            return
        if tag in {"script", "style", "template", "noscript"} or (
            tag
            not in {
                "img",
                "input",
                "meta",
                "link",
                "br",
                "hr",
                "source",
                "area",
                "base",
                "embed",
                "param",
                "track",
                "wbr",
                "col",
            }
            and (
                "hidden" in a
                or re.search(
                    r"display\s*:\s*none|visibility\s*:\s*hidden",
                    a.get("style", ""),
                    re.IGNORECASE,
                )
            )
        ):
            self.hidden.append(tag)
            return
        if tag == "html":
            self.lang = a.get("lang", "")
        if tag == "title":
            self.title.append("")
            self.active = "title"
        if tag == "meta":
            name = a.get("name", "").lower()
            content = a.get("content", "").strip()
            if name == "description":
                self.description.append(content)
            if name == "robots":
                self.robots.append(content)
            if name == "viewport":
                self.viewport = content
        if tag == "link" and "canonical" in a.get("rel", "").lower().split():
            self.canonicals.append(a.get("href", ""))
        if tag == "base" and "href" in a:
            self.base = canonical(a["href"], self.url)
        if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self.headings.append(int(tag[1]))
            if tag == "h1":
                self.h1.append("")
                self.active = "h1"
        if tag == "a" and a.get("href"):
            self.links.append(a["href"])
        if tag == "img":
            self.images += 1
            self.missing_alt += int("alt" not in a)

    def handle_endtag(self, tag: str) -> None:
        if self.hidden:
            if tag == self.hidden[-1]:
                self.hidden.pop()
            return
        if tag == self.active or (tag == "script" and self.active == "ld"):
            self.active = ""

    def handle_data(self, data: str) -> None:
        if self.hidden:
            return
        if self.active == "ld":
            self.ld[-1] += data
        elif self.active == "title":
            self.title[-1] += data
        else:
            self.parts.append(data)
            if self.active == "h1":
                self.h1[-1] += data

    def internal(self) -> int:
        count = 0
        for href in self.links[:256]:
            try:
                target = canonical(href, self.base)
                count += int(origin(target) == origin(self.url) and target != self.url)
            except Denied:
                continue
        return count
