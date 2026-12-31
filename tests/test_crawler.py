import asyncio
import gzip
import socket
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest

from packages.crawler import robots, transport
from packages.crawler.crawl import Budget, Gate, Session, crawl, gates
from packages.crawler.policy import Denied, canonical
from packages.crawler.transport import Response

ROOT = "https://test.example"
ALLOW = Response(404, {})
HTML = Response(200, {"content-type": "text/html"}, b"<h1>Hello</h1>")


def sample(
    routes: dict[str, Response], limit: int = 5
) -> tuple[list[str], list[dict[str, Any]]]:
    calls: list[str] = []
    gates.clear()

    async def request(url: str, _limit: int) -> Response:
        calls.append(url)
        return routes[url]

    async def run() -> list[dict[str, Any]]:
        return [event async for event in crawl(ROOT, limit, request, False)]

    with patch("packages.crawler.crawl.asyncio.sleep", new_callable=AsyncMock):
        return calls, asyncio.run(run())


@pytest.mark.parametrize(
    "url",
    [
        "file:///tmp/file",
        "ftp://test.example/",
        "https://localhost",
        "https://127.0.0.1",
        "http://user@test.example",
        "http://metadata.google.internal",
        "http://[::ffff:127.0.0.1]",
        "http://2130706433",
        "http://0x7f.1",
        "https://test.example:444",
        "https://test.example/?key=value",
        "https://test.example/token/foo",
        "http://169.254.169.254",
        "http://[fe80::1]",
        "https://test.example/%25",
        "https://test.example/%2fadmin",
        "https://test.example/%2E./admin",
    ],
)
def test_bad_input(url: str) -> None:
    with pytest.raises(Denied):
        canonical(url)


def test_idn_and_fragment() -> None:
    assert canonical("https://CAFÉ.com:443/%61#x") == "https://xn--caf-dma.com/a"


def test_mixed_dns_and_revalidation() -> None:
    async def run() -> None:
        public = (socket.AF_INET, 1, 6, "", ("93.184.216.34", 443))
        private = (socket.AF_INET6, 1, 6, "", ("::1", 443, 0, 0))
        with (
            patch.object(
                asyncio.get_running_loop(),
                "getaddrinfo",
                side_effect=[[public], [public, private]],
            ),
            patch.object(transport, "exchange", return_value=HTML) as sent,
        ):
            await transport.fetch(ROOT + "/")
            with pytest.raises(Denied, match="destination"):
                await transport.fetch(ROOT + "/")
            sent.assert_awaited_once_with(
                ROOT + "/", "93.184.216.34", 443, transport.PAGE_BYTES
            )

    asyncio.run(run())


@pytest.mark.parametrize("status", [401, 403, 500, 503, 302, 429])
def test_robots_outage(status: int) -> None:
    calls, events = sample({ROOT + "/robots.txt": Response(status, {})})
    assert calls == [ROOT + "/robots.txt"]
    assert events[0]["skip"] == (
        "rate_limited" if status == 429 else "robots_unavailable"
    )


def test_robots_rules() -> None:
    policy = b"User-agent: *\nAllow: /\nUser-agent: Masteradin\nDisallow: /\nAllow: /products/*/info$\n"
    calls, events = sample(
        {ROOT + "/robots.txt": Response(200, {"content-type": "text/plain"}, policy)}
    )
    assert events[0]["skip"] == "robots_denied"
    assert calls == [ROOT + "/robots.txt"]
    groups = robots.parse(policy)
    assert robots.allowed(groups, ROOT + "/products/x/info")
    assert not robots.allowed(groups, ROOT + "/products/x/info/private")
    assert robots.allowed(groups, ROOT + "/", "GPTBot")


@pytest.mark.parametrize(
    ("target", "reason"),
    [
        ("/", "redirect_limit"),
        ("http://127.0.0.1", "destination"),
        ("https://other.example", "final_url_required"),
    ],
)
def test_redirect(target: str, reason: str) -> None:
    calls, events = sample(
        {ROOT + "/robots.txt": ALLOW, ROOT + "/": Response(302, {"location": target})}
    )
    assert events[0]["skip"] == reason
    assert calls == [ROOT + "/robots.txt", ROOT + "/"]


def test_upgrade_rechecks_policy() -> None:
    http = "http://test.example/"
    request = AsyncMock(
        side_effect=[ALLOW, Response(301, {"location": ROOT + "/"}), Response(403, {})]
    )
    with pytest.raises(Denied, match="robots_unavailable"):
        asyncio.run(Session(http, request, Gate()).follow(http, root=True))
    assert [call.args[0] for call in request.await_args_list] == [
        http + "robots.txt",
        http,
        ROOT + "/robots.txt",
    ]


def test_backoff() -> None:
    request = AsyncMock(return_value=Response(429, {"retry-after": "120"}))
    session = Session(ROOT, request, Gate())
    for _ in range(2):
        with pytest.raises(Denied, match="rate_limited"):
            asyncio.run(session.request(ROOT))
    assert request.await_count == 1


def test_decode_limits() -> None:
    assert transport.decode(gzip.compress(b"example"), "gzip") == b"example"
    with pytest.raises(Denied, match="size"):
        transport.decode(gzip.compress(b"x" * (transport.PAGE_BYTES + 1)), "gzip")


def test_limits() -> None:
    with pytest.raises(Denied, match="render_limit"):
        Budget(100).charge()
    with pytest.raises(Denied, match="render_limit"):
        Budget(10, 15 * 1024 * 1024).charge()


def test_stable_bounded_links() -> None:
    html = b"""
      <a href="/other"><a href="/price"><a href="/faq">
      <a href="/products"><a href="/products#duplicate"><a href="/contact">
      <a href="/calendar"><a href="/asset.pdf"><a href="/save" download>
      <form action="/unless"><input name="s"></form>"""
    paths = ["/products", "/price", "/faq", "/contact"]
    routes = {
        ROOT + "/robots.txt": ALLOW,
        ROOT + "/": Response(200, HTML.headers, html),
        **{ROOT + p: HTML for p in paths},
    }
    calls, events = sample(routes)
    assert calls == [ROOT + "/robots.txt", ROOT + "/", *[ROOT + p for p in paths]]
    assert events[-1]["counts"] == {"duplicate": 1, "excluded": 2, "page_limit": 1}


def test_depth_and_failure_budget() -> None:
    def link(url: str) -> Response:
        return Response(200, HTML.headers, f'<a href="/{url}">'.encode())

    routes = {
        ROOT + "/robots.txt": ALLOW,
        ROOT + "/": link("a"),
        ROOT + "/a": link("b"),
        ROOT + "/b": link("c"),
    }
    calls, events = sample(routes)
    assert len(calls) == 4
    assert events[-1]["counts"]["depth_limit"] == 1
    routes[ROOT + "/"] = Response(200, HTML.headers, b'<a href="/a"><a href="/b">')
    routes[ROOT + "/a"] = Response(503, {})
    calls, events = sample(routes, 2)
    assert len(calls) == 3
    assert events[1]["skip"] == "http_503"


def test_cancel_waiting_job_and_inflight_request() -> None:
    gates.clear()

    async def run() -> None:
        started = asyncio.Event()
        calls: list[str] = []

        async def request(url: str, _limit: int) -> Response:
            calls.append(url)
            started.set()
            await asyncio.Event().wait()
            return ALLOW

        async def job() -> None:
            async for _ in crawl(ROOT, 5, request, False):
                pytest.fail("cancelled job emitted data")

        first = asyncio.create_task(job())
        await started.wait()
        waiting = asyncio.create_task(job())
        await asyncio.sleep(0)
        for task in (waiting, first):
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
        assert calls == [ROOT + "/robots.txt"]
        assert not gates["test.example"].lock.locked()

    asyncio.run(run())


def test_pinned_tls_host_and_agent() -> None:
    from unittest.mock import Mock

    reader = AsyncMock()
    reader.read.return_value = (
        b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nContent-Length: 2\r\n\r\nok"
    )
    writer = Mock()
    writer.drain = AsyncMock()
    with patch.object(
        asyncio, "open_connection", return_value=(reader, writer)
    ) as connect:
        response = asyncio.run(transport.exchange(ROOT + "/", "93.184.216.34", 443))
        assert response.body == b"ok"
        assert connect.await_args is not None
        assert connect.await_args.args == ("93.184.216.34", 443)
        assert connect.await_args.kwargs["server_hostname"] == "test.example"
        assert connect.await_args.kwargs["ssl"].check_hostname
        headers = writer.write.call_args_list[0].args[0]
        assert b"Host: test.example" in headers
        assert b"User-Agent: Masteradin/1.0" in headers
        writer.close.assert_called_once()


def test_broker_stream_and_denied_inputs() -> None:
    from fastapi.testclient import TestClient

    from packages.crawler.broker import create_app

    gates.clear()
    request = AsyncMock(return_value=Response(403, {}))
    with TestClient(create_app(request)) as client:
        assert (
            client.post("/crawl", json={"url": "http://localhost"}).status_code == 403
        )
        assert (
            client.post("/crawl", json={"url": ROOT, "maxPages": 6}).status_code == 422
        )
        request.assert_not_awaited()
        response = client.post("/crawl", json={"url": ROOT})
        assert response.headers["cache-control"] == "no-store"
        assert len(response.text.splitlines()) == 2
        assert "robots_unavailable" in response.text
        request.assert_awaited_once_with(ROOT + "/robots.txt", transport.PAGE_BYTES)


@pytest.mark.parametrize("fail", [False, True])
def test_render_remaining_capacity(fail: bool) -> None:
    from packages.crawler.crawl import RENDER_BYTES

    request = AsyncMock(
        return_value=Response(200, {"content-type": "text/javascript"}, b"abc")
    )
    if fail:
        request.side_effect = Denied("size")
    session = Session(ROOT, request, Gate())
    session.policy = {}
    budget = Budget(1, RENDER_BYTES - 3)
    if fail:
        with pytest.raises(Denied, match="size"):
            asyncio.run(session.resource(ROOT + "/a.js", budget))
    else:
        asyncio.run(session.resource(ROOT + "/a.js", budget))
    assert budget.size == RENDER_BYTES
    with pytest.raises(Denied, match="render_limit"):
        asyncio.run(session.resource(ROOT + "/b.js", budget))
    request.assert_awaited_once_with(ROOT + "/a.js", 3)


@pytest.mark.parametrize("encoding", ["gzip", "identity"])
def test_remaining_capacity_on_decompression(encoding: str) -> None:
    raw = gzip.compress(b"abc") if encoding == "gzip" else b"abc"
    assert transport.decode(raw, encoding, 3) == b"abc"
    with pytest.raises(Denied, match="size"):
        transport.decode(raw, encoding, 2)
