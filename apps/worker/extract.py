"""Extract only bounded public evidence. Never persist HTML or renderer output."""

import hashlib
import re
from datetime import UTC, datetime
from html.parser import HTMLParser
from typing import Any

from packages.crawler.policy import canonical


class Title(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.active = False
        self.value = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.active = tag == "title" and not self.value

    def handle_endtag(self, tag: str) -> None:
        self.active = False

    def handle_data(self, data: str) -> None:
        if self.active:
            self.value += data[: max(0, 512 - len(self.value))]


def extract(event: dict[str, Any]) -> dict[str, Any]:
    if "skip" in event:
        return {
            "url": canonical(event["url"]),
            "status": None,
            "skip": event["skip"],
            "observedAt": datetime.now(UTC),
            "evidence": [],
        }
    page = event["page"]
    parser = Title()
    try:
        parser.feed(page["html"][:65536])
        parser.close()
    except (AssertionError, ValueError):
        parser.value = ""
    title = " ".join(
        "".join(c for c in parser.value if c.isprintable() or c.isspace()).split()
    )
    excerpt = re.sub(
        r"(?i)\S+@\S+|https?://\S+|(?:token|password|secret|api[_-]?key)\s*[:=]\s*\S+|[a-z0-9_-]{32,}",
        "[redacted]",
        title,
    )
    evidence = (
        [
            {
                "selector": "title",
                "excerpt": excerpt[:240],
                "textHash": hashlib.sha256(title.encode()).hexdigest(),
            }
        ]
        if title
        else []
    )
    return {
        "url": canonical(page["url"]),
        "observedAt": page["observedAt"],
        "status": page["status"],
        "skip": None,
        "evidence": evidence,
    }
