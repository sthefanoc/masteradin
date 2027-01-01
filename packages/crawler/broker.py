"""Internal broker. Only the worker shares its crawl network."""

import json
from collections.abc import AsyncIterator

from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from packages.crawler.crawl import crawl
from packages.crawler.policy import Denied, canonical
from packages.crawler.steps import steps
from packages.crawler.transport import Transport, fetch


class Job(BaseModel):
    url: str = Field(max_length=2048)
    maxPages: int = Field(ge=1, le=5, default=5)


def create_app(transport: Transport) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.get("/live")
    @app.get("/ready")
    def health() -> dict[str, bool]:
        return {"ok": True}

    @app.post("/crawl")
    async def audit(job: Job) -> StreamingResponse:
        try:
            root = canonical(job.url)
        except Denied as error:
            raise HTTPException(403, error.code)

        async def events() -> AsyncIterator[bytes]:
            async for event in crawl(root, job.maxPages, transport):
                yield json.dumps(event).encode() + b"\n"

        return StreamingResponse(
            events(),
            media_type="application/x-ndjson",
            headers={"Cache-Control": "no-store"},
        )

    app.include_router(steps(transport))
    return app


app = create_app(fetch)
