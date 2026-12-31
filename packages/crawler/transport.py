"""Single-hop HTTP. No cookies, proxy environment, implicit redirects or DNS retries."""

import asyncio
import socket
import ssl
import zlib
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from urllib.parse import urlsplit

import h11

from packages.crawler.policy import Denied, public_ip

PAGE_BYTES = 2 * 1024 * 1024
AGENT = "Masteradin/1.0"


@dataclass(frozen=True)
class Response:
    status: int
    headers: dict[str, str]
    body: bytes = b""


Transport = Callable[[str, int], Awaitable[Response]]


async def resolve(host: str, port: int) -> str:
    records = await asyncio.get_running_loop().getaddrinfo(
        host, port, type=socket.SOCK_STREAM
    )
    addresses = [public_ip(str(record[4][0])) for record in records]
    if not addresses:
        raise Denied("destination")
    return addresses[0]


def decode(raw: bytes, encoding: str, limit: int = PAGE_BYTES) -> bytes:
    if not 0 < limit <= PAGE_BYTES:
        raise Denied("size")
    if encoding in ("", "identity"):
        if len(raw) > limit:
            raise Denied("size")
        return raw
    if encoding != "gzip":
        raise Denied("encoding")
    stream = zlib.decompressobj(16 + zlib.MAX_WBITS)
    result = stream.decompress(raw, limit)
    if not stream.eof or stream.unused_data:
        raise Denied("size")
    return result


async def exchange(
    url: str, address: str, port: int, limit: int = PAGE_BYTES
) -> Response:
    parts = urlsplit(url)
    tls = ssl.create_default_context() if parts.scheme == "https" else None
    reader, writer = await asyncio.open_connection(
        address, port, ssl=tls, server_hostname=parts.hostname if tls else None
    )
    try:
        conn = h11.Connection(h11.CLIENT)
        writer.write(
            conn.send(
                h11.Request(
                    method="GET",
                    target=parts.path,
                    headers=[
                        ("Host", parts.netloc),
                        ("User-Agent", AGENT),
                        ("Connection", "close"),
                        ("Accept-Encoding", "gzip"),
                    ],
                )
            )
            or b""
        )
        writer.write(conn.send(h11.EndOfMessage()) or b"")
        await writer.drain()
        raw = bytearray()
        headers: dict[str, str] = {}
        status = 0
        wire = 0
        while True:
            event = conn.next_event()
            if event is h11.NEED_DATA:
                chunk = await reader.read(65536)
                wire += len(chunk)
                if wire > PAGE_BYTES + 65536:
                    raise Denied("size")
                conn.receive_data(chunk)
            elif isinstance(event, h11.Response):
                status = event.status_code
                for name, value in event.headers:
                    key = name.decode("ascii")
                    if key not in (
                        "location",
                        "content-type",
                        "content-encoding",
                        "x-robots-tag",
                        "retry-after",
                        "content-disposition",
                        "content-security-policy",
                    ):
                        continue
                    if key in headers and key != "x-robots-tag":
                        raise Denied("ambiguous")
                    headers[key] = (
                        headers.get(key, "")
                        + (", " if key in headers else "")
                        + value.decode("latin1")
                    )
                if status != 200:
                    return Response(status, headers)
            elif isinstance(event, h11.Data):
                bound = (
                    PAGE_BYTES
                    if headers.get("content-encoding", "").lower() == "gzip"
                    else limit
                )
                if len(raw) + len(event.data) > bound:
                    raise Denied("size")
                raw.extend(event.data)
            elif isinstance(event, h11.EndOfMessage):
                return Response(
                    status,
                    headers,
                    decode(
                        bytes(raw), headers.get("content-encoding", "").lower(), limit
                    ),
                )
            else:
                raise Denied("protocol")
    finally:
        writer.close()


async def fetch(url: str, limit: int = PAGE_BYTES) -> Response:
    parts = urlsplit(url)
    port = 443 if parts.scheme == "https" else 80
    address = await resolve(parts.hostname or "", port)
    return await exchange(url, address, port, limit)


NETWORK_ERRORS = (OSError, ValueError, zlib.error, h11.ProtocolError)
