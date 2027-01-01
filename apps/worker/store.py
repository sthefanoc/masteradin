"""Lease fencing, idempotent page writes and outbox recovery."""

from typing import Any, cast
from uuid import UUID, uuid4

from psycopg.types.json import Jsonb

from apps.api.jobs import DB, QUEUE, Row, database, purge, queue
from apps.worker.extract import extract


def finish(
    db: DB, job: UUID, reason: str | None, counts: dict[str, int] | None = None
) -> None:
    db.execute(
        """UPDATE audits SET lease=NULL,lease_until=NULL,
        state=CASE WHEN NOT EXISTS (SELECT FROM audit_pages WHERE audit_id=id_arg AND status IS NOT NULL)
                        THEN 'failed'
                   WHEN %s::text IS NOT NULL OR EXISTS (SELECT FROM audit_pages WHERE audit_id=id_arg AND skip IS NOT NULL)
                        THEN 'partial'
                   ELSE 'complete' END,
        reason=%s, skips=coalesce(%s,skips)
        FROM (SELECT %s::uuid AS id_arg) AS target
        WHERE id=id_arg AND state IN ('running','queued')""",
        (reason, reason, Jsonb(counts) if counts is not None else None, job),
    )
    db.execute("DELETE FROM audit_outbox WHERE audit_id=%s", (job,))


def maintain() -> None:
    with database() as db:
        db.execute(
            "DELETE FROM audit_charges WHERE charged_at<=now()-interval '1 hour'"
        )
        for row in db.execute(
            "SELECT id FROM audits WHERE expires_at<=now() LIMIT 100 FOR UPDATE SKIP LOCKED"
        ):
            purge(db, row["id"])
        for (
            row
        ) in db.execute("""SELECT id,deadline<=now() AS timeout,attempts FROM audits
          WHERE state IN ('queued','running') AND (deadline<=now() OR lease_until<=now())
          LIMIT 100 FOR UPDATE SKIP LOCKED"""):
            job = row["id"]
            if row["timeout"] or row["attempts"] >= 2:
                with queue() as transport:
                    transport.zrem(QUEUE, str(job))
                finish(db, job, "audit_timeout" if row["timeout"] else "worker_lost")
            else:
                db.execute(
                    "UPDATE audits SET state='queued',lease=NULL,lease_until=NULL WHERE id=%s",
                    (job,),
                )
                db.execute(
                    "INSERT INTO audit_outbox(audit_id) VALUES(%s) ON CONFLICT DO NOTHING",
                    (job,),
                )
    with database() as db, queue() as transport:
        # A lost Redis message or crash after pop becomes eligible again after two seconds.
        for (
            row
        ) in db.execute("""SELECT id,extract(epoch FROM created_at) AS score FROM audits
            JOIN audit_outbox ON id=audit_id WHERE due_at<=now() AND state='queued' AND deadline>now()
            ORDER BY due_at LIMIT 25 FOR UPDATE OF audits SKIP LOCKED"""):
            transport.zadd(QUEUE, {str(row["id"]): float(row["score"])}, nx=True)
            db.execute(
                "UPDATE audit_outbox SET due_at=now()+interval '2 seconds' WHERE audit_id=%s",
                (row["id"],),
            )


def claim() -> Row | None:
    with queue() as transport:
        items = cast(list[tuple[str, float]], transport.zpopmin(QUEUE))
    if not items:
        return None
    job = UUID(items[0][0])
    with database() as db:
        row = db.execute(
            """UPDATE audits SET state='running',attempts=attempts+1,lease=%s,
           lease_until=clock_timestamp()+interval '8 seconds'
           WHERE id=%s AND state='queued' AND attempts<2 AND deadline>clock_timestamp() AND expires_at>clock_timestamp()
           RETURNING *""",
            (uuid4(), job),
        ).fetchone()
        if row:
            db.execute("DELETE FROM audit_outbox WHERE audit_id=%s", (job,))
        return row


def locked(db: DB, job: Row) -> Row | None:
    return db.execute(
        """SELECT *,extract(epoch FROM deadline-clock_timestamp()) AS remaining
             FROM audits WHERE id=%s AND lease=%s AND state='running' AND lease_until>clock_timestamp()
             AND expires_at>clock_timestamp() AND deadline>clock_timestamp() FOR UPDATE""",
        (job["id"], job["lease"]),
    ).fetchone()


def heartbeat(job: Row, dispatch: bool = False) -> Row | None:
    with database() as db:
        row = locked(db, job)
        if row:
            db.execute(
                """UPDATE audits SET lease_until=clock_timestamp()+interval '8 seconds',
                        dispatched=dispatched OR %s WHERE id=%s""",
                (dispatch, job["id"]),
            )
        return row


def gone(job: Row) -> bool:
    with database() as db:
        return (
            db.execute(
                "SELECT 1 FROM audits WHERE id=%s AND state IN ('running','queued') AND deadline>now() AND expires_at>now()",
                (job["id"],),
            ).fetchone()
            is None
        )


def save(job: Row, position: int, event: dict[str, Any]) -> bool:
    page = extract(event) if not event.get("done") else None
    with database() as db:
        row = locked(db, job)
        if not row or row["cursor_pos"] != position:
            return False
        if page is None:
            counts = event["counts"]
            reason = next(
                (key for key in ("interrupted", "audit_timeout") if key in counts), None
            )
            if position == 0:
                reason = reason or "empty"
            finish(db, row["id"], reason, counts)
            return False
        db.execute(
            """INSERT INTO audit_pages (id,audit_id,position,url,status,skip,observed_at,evidence,analysis)
                 VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (audit_id,url) DO NOTHING""",
            (
                uuid4(),
                row["id"],
                position,
                page["url"],
                page["status"],
                page["skip"],
                page["observedAt"],
                Jsonb(page["evidence"]),
                Jsonb(page["analysis"]) if page["analysis"] else None,
            ),
        )
        counts = row["skips"]
        if page["skip"]:
            reason = page["skip"]
            counts[reason] = counts.get(reason, 0) + 1
        db.execute(
            "UPDATE audits SET cursor_pos=cursor_pos+1,skips=%s WHERE id=%s",
            (Jsonb(counts), row["id"]),
        )
        if page["skip"] and position == 0:
            finish(db, row["id"], page["skip"])
            return False
        return True
