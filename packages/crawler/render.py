"""Duplex JSON lines over a private Unix socket. Chromium has no network."""

import asyncio
import base64
import json
from typing import Any

from packages.crawler.crawl import Budget, Session
from packages.crawler.policy import Denied
from packages.crawler.transport import Response


def payload(response: Response) -> dict[str, str]:
    return {
        "body": base64.b64encode(response.body).decode(),
        "type": response.headers["content-type"],
        "csp": response.headers.get("content-security-policy", ""),
    }


async def render_page(session: Session, url: str, response: Response) -> dict[str, Any]:
    budget = Budget(1, len(response.body))
    try:
        async with asyncio.timeout(20):
            reader, writer = await asyncio.open_unix_connection(
                "/run/render/browser.sock", limit=1024 * 1024
            )
            try:
                writer.write(
                    json.dumps({"url": url, **payload(response)}).encode() + b"\n"
                )
                await writer.drain()
                while True:
                    line = await reader.readline()
                    event = json.loads(line)
                    if "result" in event and isinstance(event["result"], dict):
                        return {
                            **event["result"],
                            "requests": budget.requests,
                            "bytes": budget.size,
                        }
                    try:
                        budget.charge()
                        if not isinstance(event.get("resource"), str):
                            raise Denied("browser_denied")
                        reply = payload(
                            await session.resource(event["resource"], budget)
                        )
                    except Denied as error:
                        session.skips[error.code] += 1
                        reply = {"denied": error.code}
                    writer.write(json.dumps(reply).encode() + b"\n")
                    await writer.drain()
            finally:
                writer.close()
    except (OSError, ValueError, KeyError, TypeError):
        session.skips["browser_unavailable"] += 1
        return {"error": "browser_unavailable"}
