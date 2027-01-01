"""Immutable synthetic seed data for the isolated Compose origin."""

import json

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, PlainTextResponse

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
PAGES = {
    "en": {
        "product": "Blue mug",
        "shipping": "Shipping",
        "faq": "FAQ",
        "contact": "Contact",
    },
    "pt-BR": {
        "product": "Caneca azul",
        "shipping": "Entrega",
        "faq": "Perguntas frequentes",
        "contact": "Contato",
    },
}


@app.get("/robots.txt", response_class=PlainTextResponse)
def robots() -> str:
    return "User-agent: *\nAllow: /\nDisallow: /blocked.js\n"


@app.get("/{locale}/", response_class=HTMLResponse)
@app.get("/{locale}/{slug}", response_class=HTMLResponse)
def page(locale: str, slug: str = "") -> str:
    if locale not in PAGES or (slug and slug not in PAGES[locale]):
        raise HTTPException(404)
    pages = PAGES[locale]
    title = pages.get(slug, "Loja" if locale == "pt-BR" else "Store")
    links = " ".join(
        f'<a href="/{locale}/{key}">{label}</a>' for key, label in pages.items()
    )
    details = ""
    if slug == "product":
        currency, amount, supply = (
            ("BRL", "R$129,00", "Em estoque")
            if locale == "pt-BR"
            else ("USD", "USD 129.00", "In stock")
        )
        product = json.dumps(
            {
                "@context": "https://schema.org",
                "@type": "Product",
                "name": title,
                "offers": {
                    "@type": "Offer",
                    "priceCurrency": currency,
                    "price": "119.00",
                    "availability": "https://schema.org/InStock",
                },
            }
        )
        details = f'<p>{amount}</p><p>{supply}</p><script type="application/ld+json">{product}</script>'
    return f'<!doctype html><html lang="{locale}"><title>{title}</title><h1>{title}</h1>{details}<nav>{links}</nav></html>'


# Dedicated synthetic probes. No submitted paths, URL parameters or bodies stored.
hits: dict[str, int] = {}


@app.get("/probe")
def counts() -> dict[str, int]:
    return hits


@app.get("/probe.html", response_class=HTMLResponse)
def probe() -> str:
    return """<!doctype html><title>Probe</title><body>waiting
    <script src="/allowed.js"></script>
    <script src="/blocked.js"></script>
    <script src="http://origin:8000/tripwire"></script>
    <script src="http://127.0.0.1/tripwire"></script>
    <script>
    fetch('/tripwire', {method:'POST'}).catch(()=>{});
    new WebSocket('ws://origin:8000/tripwire');
    </script></body>"""


@app.get("/allowed.js")
def allowed() -> PlainTextResponse:
    hits["allowed"] = hits.get("allowed", 0) + 1
    return PlainTextResponse(
        "document.body.innerText='script executed';", media_type="text/javascript"
    )


@app.api_route("/tripwire", methods=["GET", "POST"])
@app.get("/blocked.js")
def tripwire() -> PlainTextResponse:
    hits["denied"] = hits.get("denied", 0) + 1
    return PlainTextResponse("denied")
