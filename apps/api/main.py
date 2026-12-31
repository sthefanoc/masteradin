import os

import psycopg
from fastapi import FastAPI, Response
from redis import Redis
from redis.exceptions import RedisError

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
                "SELECT 1 FROM service_metadata WHERE key='schema'"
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
