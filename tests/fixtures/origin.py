"""Immutable synthetic seed data for the isolated Compose origin."""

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
    return "User-agent: *\nAllow: /\n"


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
    return f'<!doctype html><html lang="{locale}"><title>{title}</title><h1>{title}</h1><nav>{links}</nav></html>'
