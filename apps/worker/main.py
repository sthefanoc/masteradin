"""Consume only IDs from Redis. Refuse to continue on lease loss."""

import asyncio
import os
from pathlib import Path

import httpx

from apps.api.jobs import Row
from apps.worker.store import claim, gone, heartbeat, maintain, save


async def collect(client: httpx.AsyncClient, job: Row) -> None:
    while True:
        row = await asyncio.to_thread(heartbeat, job, True)
        if not row:
            return
        position = row["cursor_pos"]
        try:
            async with asyncio.timeout(float(row["remaining"])):
                response = await client.post(
                    f"/steps/{job['id']}",
                    json={
                        "url": row["url"],
                        "maxPages": row["page_limit"],
                        "start": not row["dispatched"],
                        "position": position,
                        "remaining": float(row["remaining"]),
                    },
                )
            response.raise_for_status()
            event = response.json()
        except (httpx.HTTPError, TimeoutError, ValueError):
            event = {"done": True, "counts": {"interrupted": 1}}
        if not await asyncio.to_thread(save, job, position, event):
            return


async def run(client: httpx.AsyncClient, job: Row) -> None:
    task = asyncio.create_task(collect(client, job))
    try:
        while not task.done():
            if await asyncio.wait({task}, timeout=0.5) and task.done():
                break
            if not await asyncio.to_thread(heartbeat, job):
                return
        await task
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        if await asyncio.to_thread(gone, job):
            await client.delete(f"/steps/{job['id']}", timeout=2)


async def supervise() -> None:
    while True:
        try:
            await asyncio.to_thread(maintain)
            Path("/tmp/heartbeat").touch()
        except Exception:  # noqa: BLE001 - isolate failures without exposing untrusted input
            print("maintenance_unavailable")
        await asyncio.sleep(1)


async def main() -> None:
    monitor = asyncio.create_task(supervise())
    async with httpx.AsyncClient(
        base_url=os.environ["BROKER_URL"], timeout=125, trust_env=False
    ) as client:
        while not monitor.done():
            try:
                job = await asyncio.to_thread(claim)
                if job:
                    await run(client, job)
                    continue
            except Exception:  # noqa: BLE001 - isolate failures without exposing untrusted input
                print("worker_unavailable")
            await asyncio.sleep(0.5)


if __name__ == "__main__":
    asyncio.run(main())
