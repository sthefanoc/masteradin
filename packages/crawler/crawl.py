"""A bounded crawl session. No state or response bodies survive the session."""

import asyncio
import heapq
import time
from collections import Counter
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import Any
from urllib.parse import urlsplit

from packages.crawler import robots
from packages.crawler.links import Links, priority
from packages.crawler.policy import Denied, canonical, origin
from packages.crawler.transport import NETWORK_ERRORS, PAGE_BYTES, Response, Transport


@dataclass
class Gate:
    users: int = 0
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    next_page: float = 0
    backoff: float = 0

    def throttle(self, value: str) -> None:
        try:
            if value.isdecimal():
                delay = float(value)
            else:
                delay = parsedate_to_datetime(value).timestamp() - time.time()
        except (ValueError, TypeError, OverflowError):
            delay = 60
        self.backoff = time.monotonic() + max(delay, 60)


# One broker process and event loop per deployment. HTTP/HTTPS share the same gate.
gates: dict[str, Gate] = {}
RENDER_BYTES = 15 * 1024 * 1024


@dataclass
class Budget:
    requests: int = 0
    size: int = 0

    def charge(self) -> None:
        if self.requests >= 100 or self.size >= RENDER_BYTES:
            raise Denied("render_limit")
        self.requests += 1

    def reserve(self) -> int:
        """A failed read consumes its reservation even if no body is returned."""
        limit = min(PAGE_BYTES, RENDER_BYTES - self.size)
        if limit <= 0:
            raise Denied("render_limit")
        self.size += limit
        return limit


class Session:
    def __init__(self, url: str, transport: Transport, gate: Gate):
        self.site = origin(url)
        self.transport = transport
        self.gate = gate
        self.policy: dict[str, list[tuple[str, bool]]] | None = None
        self.policy_text = ""
        self.skips: Counter[str] = Counter()
        self.visited: set[str] = set()
        self.hops = 0

    async def request(
        self, url: str, page: bool = False, budget: Budget | None = None
    ) -> Response:
        if self.gate.backoff > time.monotonic():
            raise Denied("rate_limited")
        if page:
            await asyncio.sleep(max(0, self.gate.next_page - time.monotonic()))
            self.gate.next_page = time.monotonic() + 1
        limit = budget.reserve() if budget else PAGE_BYTES
        self.hops += 1
        try:
            async with asyncio.timeout(10):
                response = await self.transport(url, limit)
                if budget:
                    if len(response.body) > limit:
                        raise Denied("render_limit")
                    budget.size -= limit - len(response.body)
        except TimeoutError:
            raise Denied("timeout")
        except NETWORK_ERRORS:
            raise Denied("unavailable")
        if response.status == 429:
            self.gate.throttle(response.headers.get("retry-after", ""))
            raise Denied("rate_limited")
        return response

    async def policy_for(self) -> dict[str, list[tuple[str, bool]]]:
        if self.policy is None:
            try:
                result = await self.request(self.site + "/robots.txt")
                if result.status == 404:
                    self.policy = {}
                elif result.status == 200 and media(result) == "text/plain":
                    self.policy = robots.parse(result.body)
                    self.policy_text = result.body.decode("utf-8-sig")
                else:
                    raise Denied("robots_unavailable")
            except Denied as e:
                if e.code in ("rate_limited", "destination"):
                    raise
                raise Denied("robots_unavailable")
            except UnicodeError:
                raise Denied("robots_unavailable")
        return self.policy

    async def follow(
        self, url: str, root: bool = False, budget: Budget | None = None
    ) -> tuple[str, Response, list[int]]:
        chain: list[int] = []
        seen: set[str] = set()
        while True:
            if url in seen or len(chain) > 3:
                raise Denied("redirect_limit")
            seen.add(url)
            if origin(url) != self.site:
                if (
                    root
                    and self.site.startswith("http://")
                    and origin(url) == "https" + self.site[4:]
                ):
                    self.site = origin(url)
                    self.policy = None
                    self.policy_text = ""
                else:
                    raise Denied("final_url_required")
            if not robots.allowed(await self.policy_for(), url):
                raise Denied("robots_denied")
            if budget is not None:
                if chain:
                    budget.charge()
            else:
                if url in self.visited:
                    raise Denied("duplicate")
                self.visited.add(url)
            response = await self.request(url, page=budget is None, budget=budget)
            if response.status not in (301, 302, 303, 307, 308):
                break
            chain.append(response.status)
            url = canonical(response.headers.get("location", ""), url)
        if response.status != 200:
            raise Denied(f"http_{response.status}")
        if "attachment" in response.headers.get("content-disposition", "").lower():
            raise Denied("download")
        if budget is None and media(response) != "text/html":
            raise Denied("media")
        return url, response, chain

    async def resource(self, raw: str, budget: Budget) -> Response:
        url = canonical(raw)
        _, response, _ = await self.follow(url, budget=budget)
        if media(response) not in {
            "text/css",
            "text/javascript",
            "application/javascript",
            "application/json",
            "image/png",
            "image/jpeg",
            "image/webp",
            "image/gif",
            "image/avif",
            "font/woff",
            "font/woff2",
        }:
            raise Denied("media")
        return response

    async def pages(
        self, url: str, limit: int, render: bool
    ) -> AsyncIterator[dict[str, Any]]:
        from packages.crawler.render import render_page

        pending = [(0, 0, url)]
        queued = {url}
        count = 0
        while pending and count < limit:
            _, depth, target = heapq.heappop(pending)
            count += 1
            try:
                async with asyncio.timeout(10):
                    final, response, chain = await self.follow(target, root=depth == 0)
            except TimeoutError:
                reason = "timeout"
            except Denied as error:
                reason = error.code
            else:
                html = response.body.decode("utf-8", "replace")
                page: dict[str, Any] = {
                    "url": final,
                    "requested": target,
                    "depth": depth,
                    "status": response.status,
                    "redirects": chain,
                    "html": html,
                    "robots": self.policy_text,
                    "xRobotsTag": response.headers.get("x-robots-tag", ""),
                    "observedAt": datetime.now(UTC).isoformat(),
                }
                if depth == 0 and render:
                    page["render"] = await render_page(self, final, response)
                yield {"page": page}
                parser = Links()
                try:
                    parser.feed(html)
                    parser.close()
                    base = canonical(parser.base, final) if parser.base else final
                except (ValueError, AssertionError, Denied):
                    self.skips["links_unavailable"] += 1
                    continue
                if parser.truncated:
                    self.skips["link_limit"] += 1
                for href in parser.links:
                    try:
                        link = canonical(href, base)
                        if origin(link) != self.site:
                            raise Denied("external")
                        order = priority(link)
                        if order is None:
                            raise Denied("excluded")
                        if link in self.visited or link in queued:
                            raise Denied("duplicate")
                        if depth >= 2:
                            raise Denied("depth_limit")
                        queued.add(link)
                        heapq.heappush(pending, (order, depth + 1, link))
                    except Denied as error:
                        self.skips[error.code] += 1
                continue
            self.skips[reason] += 1
            yield {"skip": reason, "url": target}
            if depth == 0 or reason == "rate_limited":
                break
        if pending:
            self.skips["page_limit"] += len(pending)
        yield {"done": True, "counts": dict(self.skips), "requests": self.hops}


def media(response: Response) -> str:
    return response.headers.get("content-type", "").split(";")[0].strip().lower()


async def crawl(
    url: str, limit: int, transport: Transport, render: bool = True
) -> AsyncIterator[dict[str, Any]]:
    root = canonical(url)
    if not 1 <= limit <= 5:
        raise Denied("page_limit")
    key = urlsplit(root).netloc
    for host, entry in list(gates.items()):
        if entry.users == 0 and max(entry.backoff, entry.next_page) < time.monotonic():
            del gates[host]
    gate = gates.setdefault(key, Gate())
    gate.users += 1
    try:
        async with asyncio.timeout(120), gate.lock:
            session = Session(root, transport, gate)
            async for event in session.pages(root, limit, render):
                yield event
    except TimeoutError:
        yield {"done": True, "counts": {"audit_timeout": 1}}
    finally:
        gate.users -= 1
