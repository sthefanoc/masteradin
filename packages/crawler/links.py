"""Bounded HTML-only link discovery. No form submission or script execution."""

import re
from html.parser import HTMLParser
from urllib.parse import urlsplit


class Links(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[str] = []
        self.base: str | None = None
        self.truncated = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        fields = dict(attrs)
        href = fields.get("href")
        if tag == "base" and self.base is None:
            self.base = href
        if tag == "a" and href and "download" not in fields:
            if len(self.links) < 256:
                self.links.append(href)
            else:
                self.truncated = True


def priority(url: str) -> int | None:
    path = urlsplit(url).path.lower()
    if re.search(
        r"(calendar|calendario|agenda|/\d{4}/\d{1,2}/|download|logout|signout|checkout|cart|carrinho|login|signin|consent)",
        path,
    ):
        return None
    if "." in path.split("/")[-1] and not path.endswith(
        (".html", ".htm", ".php", ".asp", ".aspx")
    ):
        return None
    for i, group in enumerate(
        (
            ("product", "service", "produto", "servico", "servi%c3%a7o"),
            ("pricing", "price", "preco", "pre%c3%a7o"),
            ("faq", "perguntas"),
            (
                "contact",
                "contato",
                "policy",
                "privacy",
                "politica",
                "shipping",
                "entrega",
                "privacidade",
            ),
        )
    ):
        if any(term in path for term in group):
            return i
    return 4
