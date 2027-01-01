import os
from collections.abc import Awaitable, Callable, Mapping
from uuid import uuid4

import psycopg
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from redis import Redis
from redis.exceptions import RedisError

from apps.api.audits import router

for name, ceiling in (
    ("MAX_PAGES", 5),
    ("RETENTION_HOURS", 24),
    ("AUDIT_TIMEOUT_SECONDS", 120),
):
    if not 1 <= int(os.environ.get(name, str(ceiling))) <= ceiling:
        raise ValueError(name)
if os.environ.get("AUDIT_MODE", "disabled") != "disabled" and (
    len(os.environ.get("SESSION_SECRET", "")) < 32
    or not os.environ.get("PUBLIC_BASE_URL")
):
    raise ValueError("anonymous session configuration required")

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/api/live")
def live() -> dict[str, bool]:
    return {"live": True}


def storage_ready() -> bool:
    try:
        with psycopg.connect(
            os.environ["DATABASE_URL"],
            connect_timeout=2,
            options="-c statement_timeout=1500",
        ) as db:
            if not db.execute(
                "SELECT 1 FROM schema_migrations WHERE name='002_audits.sql'"
            ).fetchone():
                return False
        with Redis.from_url(
            os.environ["REDIS_URL"], socket_timeout=1, socket_connect_timeout=1
        ) as queue:
            return bool(queue.ping())
    except (psycopg.Error, RedisError):
        return False


@app.get("/api/ready")
def ready(response: Response) -> dict[str, bool]:
    available = storage_ready()
    if not available:
        response.status_code = 503
    return {"ready": available}


@app.middleware("http")
async def private(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    request.state.request_id = uuid4().hex
    try:
        result = await call_next(request)
    except Exception:  # noqa: BLE001 - isolate failures without exposing untrusted input
        # Never let validation bodies or database exceptions reach logs.
        result = problem(request, 503, "unavailable")
    result.headers.update(
        {
            "Cache-Control": "private, no-store",
            "X-Robots-Tag": "noindex, nofollow",
            "X-Request-ID": request.state.request_id,
            "Referrer-Policy": "no-referrer",
        }
    )
    return result


def problem(
    request: Request, status: int, code: str, headers: Mapping[str, str] | None = None
) -> Response:
    return JSONResponse(
        {"code": code, "requestId": request.state.request_id},
        status_code=status,
        headers=headers,
    )


@app.exception_handler(HTTPException)
async def http_problem(request: Request, error: HTTPException) -> Response:
    return problem(request, error.status_code, error.detail, error.headers)


@app.exception_handler(RequestValidationError)
async def validation(request: Request, error: RequestValidationError) -> Response:
    return problem(request, 422, "invalid_request")


app.include_router(router)
