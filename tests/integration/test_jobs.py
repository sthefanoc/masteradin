import os
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from psycopg import sql

from apps.api import jobs
from apps.api.audits import COOKIE
from apps.api.main import app
from apps.worker import store
from infra.migrate import migrate

BASE = "/api/v1/audits"
URL = "http://fixture.example/en/"
BODY = {"url": URL, "maxPages": 5, "locale": "en"}
HEADERS = {"Origin": os.environ["PUBLIC_BASE_URL"], "X-Masteradin-Peer": "192.0.2.25"}


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    schema = "test_" + uuid4().hex
    ident = sql.Identifier(schema)
    with jobs.database() as db:
        db.execute(sql.SQL("CREATE SCHEMA {}").format(ident))
    monkeypatch.setenv("PGOPTIONS", f"-c search_path={schema}")
    monkeypatch.setattr(jobs, "QUEUE", schema)
    monkeypatch.setattr(store, "QUEUE", schema)
    try:
        migrate()
        with TestClient(app, base_url="https://client.test", headers=HEADERS) as test:
            result = test.post("/api/v1/session")
            assert result.status_code == 204
            cookie = result.headers["set-cookie"].lower()
            assert all(
                part in cookie
                for part in ("httponly", "samesite=strict", "secure", "path=/")
            )
            yield test
    finally:
        with jobs.database() as db, jobs.queue() as transport:
            transport.delete(schema)
            db.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(ident))


def start(client: TestClient, key: str = "a") -> str:
    response = client.post(BASE, json=BODY, headers={"Idempotency-Key": key})
    assert response.status_code == 202
    return str(response.json()["statusUrl"])


def test_duplicate_and_quotas(client: TestClient) -> None:
    with ThreadPoolExecutor(max_workers=4) as pool:
        paths = list(pool.map(lambda _: start(client), range(4)))
    assert len(set(paths)) == 1
    with jobs.database() as db:
        assert db.execute("SELECT count(*) AS n FROM audit_charges").fetchone() == {
            "n": 3
        }
        assert db.execute("SELECT count(*) AS n FROM audit_outbox").fetchone() == {
            "n": 1
        }
    assert (
        client.post(
            BASE, json={**BODY, "maxPages": 1}, headers={"Idempotency-Key": "a"}
        ).status_code
        == 409
    )
    assert client.delete(paths[0]).status_code == 204
    assert start(client, "b") != start(client, "c")
    quota = client.post(BASE, json=BODY, headers={"Idempotency-Key": "d"})
    assert quota.status_code == 429 and int(quota.headers["retry-after"]) > 0
    client.cookies.clear()
    assert (
        client.post(BASE, json=BODY, headers={"Idempotency-Key": "new"}).status_code
        == 429
    )


def test_global_origin_quota(client: TestClient) -> None:
    for i in range(11):
        client.cookies.clear()
        response = client.post(
            BASE,
            json=BODY,
            headers={"Idempotency-Key": "scan", "X-Masteradin-Peer": f"192.0.{i}.25"},
        )
        assert response.status_code == (202 if i < 10 else 429)


def test_private_and_cancel(client: TestClient) -> None:
    path = start(client)
    assert client.get(path + "/report").status_code == 409
    assert "no-store" in client.get(path).headers["cache-control"]
    assert (
        client.delete(path, headers={"Origin": "https://other.example"}).status_code
        == 403
    )
    with TestClient(app, base_url="https://client.test", headers=HEADERS) as intruder:
        intruder.post("/api/v1/session")
        for other in (
            path,
            path + "/report",
            BASE + "/" + str(uuid4()),
            BASE + "/invalid",
        ):
            response = intruder.get(other)
            assert (
                response.status_code == 404 and response.json()["code"] == "not_found"
            )
        assert intruder.delete(path).status_code == 404
    store.maintain()
    active = store.claim()
    assert active
    assert client.delete(path).status_code == 204
    assert not store.heartbeat(active)
    assert not store.save(active, 0, {"skip": "timeout", "url": URL})
    assert client.get(path).status_code == 404
    second = start(client, "second")
    store.maintain()
    assert client.delete(second).status_code == 204
    with jobs.queue() as transport:
        assert transport.zcard(jobs.QUEUE) == 0


def test_retry_and_stale_writes(client: TestClient) -> None:
    path = start(client)
    store.maintain()
    first = store.claim()
    assert first
    with jobs.database() as db:
        db.execute("UPDATE audits SET lease_until=now()")
    store.maintain()
    second = store.claim()
    assert (
        second and second["attempts"] == 2 and second["deadline"] == first["deadline"]
    )
    assert not store.save(first, 0, {"skip": "timeout", "url": URL})
    with jobs.database() as db:
        db.execute("UPDATE audits SET lease_until=now()")
    store.maintain()
    assert store.claim() is None
    assert client.get(path).json()["reason"] == "worker_lost"


def test_storage_and_expiration(client: TestClient) -> None:
    path = start(client)
    store.maintain()
    job = store.claim()
    assert job
    page = {
        "url": URL,
        "html": "<title>Shop buyer@example.org</title><script>raw private body</script>",
        "status": 200,
        "observedAt": "2026-01-01T00:00:00Z",
    }
    assert store.save(job, 0, {"page": page})
    assert not store.save(job, 0, {"page": page})
    assert store.save(job, 1, {"skip": "timeout", "url": URL + "contact"})
    assert not store.save(job, 2, {"done": True, "counts": {"timeout": 1}})
    result = client.get(path + "/report")
    assert result.json()["progress"]["state"] == "partial"
    assert "buyer@" not in result.text and "private body" not in result.text
    assert client.cookies[COOKIE] not in result.text
    with jobs.database() as db:
        db.execute("UPDATE audits SET expires_at=now()")
    assert client.get(path).status_code == 404
    store.maintain()
    with jobs.database() as db:
        assert not db.execute("SELECT FROM audits").fetchall()
        assert not db.execute("SELECT FROM audit_pages").fetchall()


def test_blocked(client: TestClient) -> None:
    path = start(client)
    store.maintain()
    job = store.claim()
    assert job
    assert not store.save(job, 0, {"url": URL, "skip": "robots_denied"})
    assert not store.save(job, 0, {"done": True, "counts": {}})
    result = client.get(path).json()
    assert result["state"] == "failed" and result["reason"] == "robots_denied"
    store.maintain()
    assert store.claim() is None


def test_validation(client: TestClient) -> None:
    headers = {"Idempotency-Key": "test"}
    for url, status in (
        ("bad", 422),
        ("http://127.0.0.1/", 403),
        (URL + "?token=private", 403),
    ):
        response = client.post(BASE, json={**BODY, "url": url}, headers=headers)
        assert response.status_code == status and "private" not in response.text
    for count in (0, 6, True, "2"):
        assert (
            client.post(
                BASE, json={**BODY, "maxPages": count}, headers=headers
            ).status_code
            == 422
        )
    assert client.post(BASE, json=BODY).status_code == 422


def test_retry_reuses_unacknowledged_page(client: TestClient) -> None:
    """Simulate losing the worker after a fetch and before the page transaction."""
    import asyncio
    from unittest.mock import AsyncMock, patch

    import httpx

    from apps.worker.main import run
    from packages.crawler.broker import create_app
    from packages.crawler.transport import Response

    hits = []

    async def transport(url: str, limit: int) -> Response:
        hits.append(url)
        if url.endswith("robots.txt"):
            return Response(404, {})
        if url.endswith("missing"):
            return Response(404, {})
        return Response(
            200,
            {"content-type": "text/html"},
            b'<title>Shop</title><a href="/missing">missing</a>',
        )

    path = start(client)
    store.maintain()
    first = store.claim()
    assert first and store.heartbeat(first, True)

    async def simulate() -> None:
        assert first
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=create_app(transport)),
            base_url="http://broker",
        ) as broker:
            result = await broker.post(
                f"/steps/{first['id']}",
                json={
                    "url": URL,
                    "position": 0,
                    "maxPages": 5,
                    "remaining": 110.0,
                    "start": True,
                },
            )
            assert "page" in result.json()
            with jobs.database() as db:
                db.execute("UPDATE audits SET lease_until=now()")
            store.maintain()
            replacement = store.claim()
            assert replacement
            await run(broker, replacement)

    with patch(
        "packages.crawler.render.render_page", new_callable=AsyncMock, return_value={}
    ):
        asyncio.run(simulate())
    assert hits == [
        "http://fixture.example/robots.txt",
        URL,
        "http://fixture.example/missing",
    ]
    assert client.get(path).json()["state"] == "partial"
    assert client.get(path).json()["completed"] == 2


def test_deadline_and_orphan_cleanup(client: TestClient) -> None:
    path = start(client)
    store.maintain()
    with jobs.queue() as transport:
        transport.delete(jobs.QUEUE)
    with jobs.database() as db:
        db.execute("UPDATE audit_outbox SET due_at=now()")
    store.maintain()
    job = store.claim()
    assert job
    with jobs.database() as db:
        db.execute("UPDATE audits SET deadline=now()")
    assert not store.heartbeat(job)
    store.maintain()
    assert client.get(path).json()["reason"] == "audit_timeout"
    assert not store.claim()
