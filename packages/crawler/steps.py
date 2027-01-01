"""One acknowledged page at a time, even across a worker lease change."""

import asyncio
from typing import Any
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from packages.crawler.crawl import crawl
from packages.crawler.transport import Transport


class Step(BaseModel):
    url: str = Field(max_length=2048)
    maxPages: int = Field(ge=1, le=5)
    position: int = Field(ge=0, le=5)
    remaining: float = Field(gt=0, le=120)
    start: bool = False


class Cursor:
    def __init__(self) -> None:
        self.position = 0
        self.advance = asyncio.Event()
        self.result: asyncio.Future[dict[str, Any]] = (
            asyncio.get_running_loop().create_future()
        )

    async def read(self, position: int) -> dict[str, Any]:
        # No await between validating a cursor and rotating its result slot.
        if (
            position == self.position + 1
            and self.result.done()
            and not self.result.result().get("done")
        ):
            self.position = position
            self.result = asyncio.get_running_loop().create_future()
            self.advance.set()
        if position != self.position:
            raise HTTPException(409, "cursor")
        return await asyncio.shield(self.result)


def steps(transport: Transport) -> APIRouter:
    router = APIRouter()
    active: dict[UUID, tuple[Cursor, asyncio.Task[None]]] = {}

    async def produce(job: UUID, body: Step, cursor: Cursor) -> None:
        try:
            async with asyncio.timeout(body.remaining):
                async for event in crawl(body.url, body.maxPages, transport):
                    cursor.result.set_result(event)
                    # Keep at most one unacknowledged event. No further page is
                    # requested until the previous one has committed in Postgres.
                    async with asyncio.timeout(25):
                        await cursor.advance.wait()
                    cursor.advance.clear()
        except Exception:  # noqa: BLE001 - isolate failures without exposing untrusted input
            print("cursor_closed")
        finally:
            if not cursor.result.done():
                cursor.result.set_result({"done": True, "counts": {"interrupted": 1}})
            active.pop(job, None)

    @router.post("/steps/{job}")
    async def step(job: UUID, body: Step) -> dict[str, Any]:
        if job not in active:
            if not body.start or body.position:
                raise HTTPException(409, "cursor_lost")
            cursor = Cursor()
            active[job] = (cursor, asyncio.create_task(produce(job, body, cursor)))
        return await active[job][0].read(body.position)

    @router.delete("/steps/{job}")
    async def close(job: UUID) -> dict[str, bool]:
        if job in active:
            active[job][1].cancel()
        return {"closed": True}

    return router
