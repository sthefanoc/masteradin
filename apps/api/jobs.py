"""Shared persistence boundary. PostgreSQL owns job state, Redis carries UUIDs."""

import os
from typing import Any
from uuid import UUID

import psycopg
from psycopg.rows import dict_row
from redis import Redis

QUEUE = "audits:v1"
Row = dict[str, Any]
DB = psycopg.Connection[Row]


def database() -> DB:
    db = psycopg.connect(
        os.environ["DATABASE_URL"],
        row_factory=dict_row,
        connect_timeout=2,
    )
    db.execute("SET statement_timeout=3000")
    return db


def queue() -> Redis:
    return Redis.from_url(
        os.environ["REDIS_URL"],
        socket_timeout=2,
        socket_connect_timeout=2,
        decode_responses=True,
    )


def purge(db: DB, job: UUID) -> None:
    # Caller holds the row lock, preventing dispatch and racing writes.
    with queue() as transport:
        transport.zrem(QUEUE, str(job))
    db.execute("DELETE FROM audits WHERE id=%s", (job,))
