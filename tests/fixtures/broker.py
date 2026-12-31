"""Dedicated local transport. Cannot select its destination from any URL."""

import asyncio
import socket
from urllib.parse import urlsplit

from packages.crawler.broker import create_app
from packages.crawler.policy import Denied
from packages.crawler.transport import Response, exchange


async def fixture(url: str, limit: int) -> Response:
    if urlsplit(url).netloc != "fixture.example" or not url.startswith("http://"):
        raise Denied("destination")
    result = await asyncio.get_running_loop().getaddrinfo(
        "origin", 8000, type=socket.SOCK_STREAM
    )
    return await exchange(url, str(result[0][4][0]), 8000, limit)


app = create_app(fixture)
