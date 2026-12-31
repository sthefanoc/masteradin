"""Health only. Do not expose fetching until the crawl policy is in place."""

from fastapi import FastAPI

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/live")
@app.get("/ready")
def health() -> dict[str, bool]:
    return {"ok": True}
