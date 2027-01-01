"""Conservative JSON-LD subset. Never dereference remote contexts or identifiers."""

import json
import re
from decimal import Decimal
from typing import Any

from packages.audit_engine.html import clean
from packages.audit_engine.models import Status

Comparison = tuple[Status, str]
# Detect monetary signals separately. An unsupported second amount must
# prevent comparison even if only the first amount can be normalized.
MONEY = re.compile(
    r"(?:\b(?:USD|BRL|EUR|CAD|GBP|JPY|AUD|MXN|CNY|CHF)\b|[$€£¥₹₽₩])", re.IGNORECASE
)
PRICE = re.compile(
    r"(?<!\w)(USD|BRL|EUR|R\$|US\$|€)\s*(\d{1,9}(?:[.,]\d{1,2})?)(?![\d.,])",
    re.IGNORECASE,
)
AVAILABLE = re.compile(
    r"\b(in stock|out of stock|em estoque|esgotado|indisponível)\b", re.IGNORECASE
)
NEGATION = re.compile(
    r"\b(?:not|never|without|não|nao|sem|nunca)\b|n['’]t\b", re.IGNORECASE
)
KNOWN = {
    "Product",
    "Offer",
    "Organization",
    "FAQPage",
    "WebSite",
    "WebPage",
    "Article",
    "BreadcrumbList",
}


def compare(
    product: dict[str, Any], offers: dict[str, dict[str, Any]], text: str, field: str
) -> Comparison:
    unknown: Comparison = ("unknown", "ambiguous")
    name = product.get("name")
    if (
        not isinstance(name, str)
        or not name.strip()
        or clean(name).casefold() not in text.casefold()
        or any(
            k in product for k in ("isVariantOf", "hasVariant", "inProductGroupWithID")
        )
    ):
        return unknown
    offer = product.get("offers")
    if not offer:
        return "irrelevant", "no_offer"
    if isinstance(offer, list) and len(offer) == 1:
        offer = offer[0]
    if not isinstance(offer, dict):
        return unknown
    if set(offer) == {"@id"} and isinstance(offer["@id"], str):
        offer = offers.get(offer["@id"])
    if (
        not isinstance(offer, dict)
        or offer.get("@type") != "Offer"
        or "priceSpecification" in offer
    ):
        return unknown
    if field not in offer:
        return "irrelevant", "optional_missing"
    if field == "availability":
        matches = AVAILABLE.findall(text)
        code = offer[field]
        identifier = (
            re.fullmatch(r"(?:https?://schema\.org/)?(InStock|OutOfStock)", code)
            if isinstance(code, str)
            else None
        )
        if len(matches) != 1 or identifier is None or NEGATION.search(text):
            return unknown
        expected = identifier[1]
        visible = (
            "InStock"
            if matches[0].casefold() in ("in stock", "em estoque")
            else "OutOfStock"
        )
    else:
        prices = PRICE.findall(text)
        if len(prices) != 1 or len(MONEY.findall(text)) != 1:
            return unknown
        symbol, amount = prices[0]
        currency = {"R$": "BRL", "US$": "USD", "€": "EUR"}.get(
            symbol.upper(), symbol.upper()
        )
        visible = currency
        expected = (
            str(offer["priceCurrency"]).upper() if "priceCurrency" in offer else ""
        )
        if not re.fullmatch("[A-Z]{3}", expected):
            return unknown
        if field == "price":
            if currency != expected or not re.fullmatch(
                r"\d{1,9}(?:\.\d{1,2})?", str(offer["price"])
            ):
                return unknown
            visible = str(Decimal(amount.replace(",", ".")).normalize())
            expected = str(Decimal(str(offer["price"])).normalize())
    return ("pass" if visible == expected else "fail", f"{visible} / {expected}")


def supported_graph(value: Any, definitions: set[str], depth: int = 0) -> bool:
    # Never resolve a remote context. A nested override changes the meaning
    # of descendants even when every local key still looks familiar.
    if depth > 32:
        return False
    if isinstance(value, list):
        return all(supported_graph(item, definitions, depth + 1) for item in value)
    if not isinstance(value, dict):
        return True
    if "@context" in value and value["@context"] not in (
        "https://schema.org",
        "http://schema.org",
        "https://schema.org/",
        "http://schema.org/",
    ):
        return False
    if "@id" in value and len(value) > 1:
        key = value["@id"]
        if not isinstance(key, str) or not key or key in definitions:
            return False
        definitions.add(key)
    return all(supported_graph(item, definitions, depth + 1) for item in value.values())


def structured(blocks: list[str], text: str | None) -> dict[str, Comparison]:
    fields = ("price", "priceCurrency", "availability")
    results: dict[str, Comparison] = {
        key: ("irrelevant", "absent") for key in ("syntax", "type", *fields)
    }
    if not blocks:
        return results
    nodes: list[dict[str, Any]] = []
    unsupported = False
    definitions: set[str] = set()
    try:
        for raw in blocks:
            data = json.loads(raw, parse_constant=reject_constant)
            if not supported_graph(data, definitions):
                unsupported = True
            values = data if isinstance(data, list) else [data]
            for node in values:
                if not isinstance(node, dict):
                    unsupported = True
                    continue
                graph = node.get("@graph", [node])
                if not isinstance(graph, list) or len(nodes) + len(graph) > 128:
                    unsupported = True
                    continue
                for item in graph:
                    if isinstance(item, dict) and isinstance(item.get("@type"), str):
                        nodes.append(item)
                    else:
                        unsupported = True
    except (ValueError, RecursionError):
        results["syntax"] = ("fail", "invalid_json")
        results["type"] = ("unknown", "invalid_json")
        return results
    results["syntax"] = ("pass", str(len(blocks)))
    if unsupported or not nodes or any(n["@type"] not in KNOWN for n in nodes):
        results["type"] = ("unknown", "unsupported")
        if any(n["@type"] == "Product" for n in nodes):
            for field in fields:
                results[field] = ("unknown", "ambiguous")
        return results
    products = [n for n in nodes if n["@type"] == "Product"]
    offers = {
        n["@id"]: n
        for n in nodes
        if n["@type"] == "Offer" and isinstance(n.get("@id"), str)
    }
    results["type"] = ("pass", ", ".join(sorted({n["@type"] for n in nodes})))
    if any(
        not isinstance(n.get("name"), str) or not n["name"].strip() for n in products
    ):
        results["type"] = ("fail", "missing_product_name")
    if products:
        for key in fields:
            results[key] = (
                compare(products[0], offers, text, key)
                if len(products) == 1 and text
                else ("unknown", "ambiguous")
            )
    return results


def reject_constant(value: str) -> None:
    raise ValueError("non_json_number")
