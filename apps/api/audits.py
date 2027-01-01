"""Anonymous, session-bound audit endpoints."""

import hmac
import ipaddress
import os
import re
import secrets
from uuid import UUID, uuid4

from fastapi import APIRouter, Header, HTTPException, Request, Response

from apps.api.contracts import Accepted, Page, Progress, Report, Submission
from apps.api.jobs import DB, Row, database, purge
from packages.crawler.policy import Denied, canonical, origin
from packages.scoring.v1 import scores

router = APIRouter(prefix="/api/v1")
COOKIE = "__Host-masteradin"


def digest(scope: str, value: str) -> str:
    secret = os.environ["SESSION_SECRET"].encode()
    if len(secret) < 32:
        raise HTTPException(503, "configuration")
    return hmac.digest(secret, f"{scope}:{value}".encode(), "sha256").hex()


def owner(request: Request, response: Response | None = None) -> str:
    cookie = request.cookies.get(COOKIE, "")
    nonce, _, signature = cookie.partition(".")
    if not (
        re.fullmatch("[0-9a-f]{64}", nonce)
        and re.fullmatch("[0-9a-f]{64}", signature)
        and hmac.compare_digest(signature, digest("cookie", nonce))
    ):
        if response is None:
            raise HTTPException(404, "not_found")
        nonce = secrets.token_hex(32)
        response.set_cookie(
            COOKIE,
            nonce + "." + digest("cookie", nonce),
            secure=True,
            httponly=True,
            samesite="strict",
            max_age=86400,
        )
    return digest("owner", nonce)


def mutation(request: Request) -> None:
    if request.headers.getlist("origin") != [os.environ["PUBLIC_BASE_URL"]]:
        raise HTTPException(403, "origin")


def network(request: Request) -> str:
    # The only ingress is the web server. It replaces this header with its TCP peer.
    try:
        peer = ipaddress.ip_address(request.headers["x-masteradin-peer"])
        if isinstance(peer, ipaddress.IPv6Address) and peer.ipv4_mapped:
            peer = peer.ipv4_mapped
        prefix = 24 if peer.version == 4 else 64
        return str(ipaddress.ip_network((peer, prefix), strict=False))
    except (KeyError, ValueError):
        raise HTTPException(403, "peer")


def charge(db: DB, buckets: list[tuple[str, int]]) -> None:
    delay = 0
    for bucket, limit in buckets:
        row = db.execute(
            """SELECT count(*) AS total,ceil(extract(epoch FROM min(charged_at)+interval '1 hour'-now())) AS wait
                        FROM audit_charges WHERE bucket=%s AND charged_at>now()-interval '1 hour'""",
            (bucket,),
        ).fetchone()
        assert row
        if row["total"] >= limit:
            delay = max(delay, int(row["wait"]), 1)
    if delay:
        raise HTTPException(429, "quota", headers={"Retry-After": str(delay)})
    for bucket, _ in buckets:
        db.execute("INSERT INTO audit_charges(bucket) VALUES (%s)", (bucket,))


@router.post("/session", status_code=204)
def establish(request: Request, response: Response) -> None:
    mutation(request)
    owner(request, response)


@router.post("/audits", status_code=202)
def submit(
    request: Request,
    response: Response,
    body: Submission,
    idempotency_key: str = Header(
        min_length=1, max_length=128, pattern=r"^[A-Za-z0-9_.-]+$"
    ),
) -> Accepted:
    mutation(request)
    mode = os.environ.get("AUDIT_MODE", "disabled")
    if mode not in ("fixture", "public"):
        raise HTTPException(503, "disabled")
    if not body.url.lower().startswith(("http://", "https://")):
        raise HTTPException(422, "invalid_url")
    try:
        url = canonical(body.url)
    except Denied as error:
        raise HTTPException(422 if error.code == "invalid_url" else 403, error.code)
    if mode == "fixture" and origin(url) != "http://fixture.example":
        raise HTTPException(403, "destination")
    session = owner(request, response)
    key = digest("key", idempotency_key)
    buckets = [
        (session, 3),
        (digest("network", network(request)), 3),
        (digest("origin", origin(url)), 10),
    ]
    if body.maxPages > int(os.environ["MAX_PAGES"]):
        raise HTTPException(422, "page_limit")
    with database() as db:
        # Always acquire the same ordered set before duplicate and rolling-window checks.
        for bucket, _ in sorted(buckets):
            db.execute(
                "SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (bucket,)
            )
        previous = db.execute(
            "SELECT *,expires_at<=now() AS expired FROM audits WHERE owner_digest=%s AND key_digest=%s FOR UPDATE",
            (session, key),
        ).fetchone()
        if previous and previous["expired"]:
            purge(db, previous["id"])
            previous = None
        if previous:
            if (previous["url"], previous["locale"], previous["page_limit"]) != (
                url,
                body.locale,
                body.maxPages,
            ):
                raise HTTPException(409, "key_conflict")
            job = previous["id"]
        else:
            charge(db, buckets)
            job = uuid4()
            db.execute(
                """INSERT INTO audits (id,owner_digest,key_digest,url,locale,page_limit,expires_at,deadline,version)
                    VALUES (%s,%s,%s,%s,%s,%s,now()+make_interval(hours=>%s),now()+make_interval(secs=>%s),2)""",
                (
                    job,
                    session,
                    key,
                    url,
                    body.locale,
                    body.maxPages,
                    int(os.environ["RETENTION_HOURS"]),
                    int(os.environ["AUDIT_TIMEOUT_SECONDS"]),
                ),
            )
            db.execute("INSERT INTO audit_outbox(audit_id) VALUES (%s)", (job,))
    return Accepted(id=job, statusUrl=f"/api/v1/audits/{job}")


def owned(db: DB, request: Request, audit_id: str) -> Row:
    session = owner(request)
    try:
        job = UUID(audit_id)
    except ValueError:
        raise HTTPException(404, "not_found")
    row = db.execute(
        """SELECT * FROM audits WHERE id=%s AND owner_digest=%s AND expires_at>now() FOR UPDATE""",
        (job, session),
    ).fetchone()
    if not row:
        raise HTTPException(404, "not_found")
    return row


def progress(row: Row) -> Progress:
    pending = row["state"] in {"queued", "running"}
    return Progress(
        state=row["state"],
        completed=row["cursor_pos"],
        limit=row["page_limit"],
        skips=row["skips"],
        reason=row["reason"],
        nextPollMs=1000 if pending else None,
    )


@router.get("/audits/{audit_id}")
def status(request: Request, audit_id: str) -> Progress:
    with database() as db:
        return progress(owned(db, request, audit_id))


@router.get("/audits/{audit_id}/report")
def report(request: Request, audit_id: str) -> Report:
    with database() as db:
        row = owned(db, request, audit_id)
        state = progress(row)
        if state.nextPollMs:
            raise HTTPException(409, "pending")
        pages = db.execute(
            """SELECT id,url,status,skip,observed_at AS "observedAt",evidence,analysis
             FROM audit_pages WHERE audit_id=%s ORDER BY position""",
            (row["id"],),
        )
        items = [Page.model_validate(item) for item in pages]
        return Report(
            version=row["version"],
            url=row["url"],
            locale=row["locale"],
            createdAt=row["created_at"],
            expiresAt=row["expires_at"],
            progress=state,
            pages=items,
            scores=scores(item.analysis for item in items)
            if row["version"] == 2 and row["state"] != "failed"
            else [],
        )


@router.delete("/audits/{audit_id}", status_code=204)
def cancel(request: Request, audit_id: str) -> None:
    mutation(request)
    with database() as db:
        purge(db, owned(db, request, audit_id)["id"])
