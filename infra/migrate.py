"""Serialize migration writers and record each applied script transactionally."""

import os
from pathlib import Path

import psycopg


def migrate() -> None:
    with psycopg.connect(os.environ["DATABASE_URL"], connect_timeout=3) as db:
        db.execute("SELECT pg_advisory_xact_lock(101)")
        db.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations (name text PRIMARY KEY, applied_at timestamptz DEFAULT now())"
        )
        for path in sorted(Path("infra/migrations").glob("*.sql")):
            if not db.execute(
                "SELECT 1 FROM schema_migrations WHERE name=%s", (path.name,)
            ).fetchone():
                db.execute(path.read_text())
                db.execute(
                    "INSERT INTO schema_migrations (name) VALUES (%s)", (path.name,)
                )
                print(f"Applied {path.name}")


if __name__ == "__main__":
    migrate()
