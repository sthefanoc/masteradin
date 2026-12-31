import os

import psycopg
from fastapi.testclient import TestClient

from apps.api.main import app
from tests.fixtures.origin import app as origin


def test_readiness() -> None:
    with TestClient(app) as client:
        assert client.get("/api/live").json() == {"live": True}
        assert client.get("/api/ready").json() == {"ready": True}
    with psycopg.connect(os.environ["DATABASE_URL"]) as db:
        assert db.execute(
            "SELECT count(*) FROM schema_migrations WHERE name='001_bootstrap.sql'"
        ).fetchone() == (1,)


def test_fixtures() -> None:
    with TestClient(origin) as client:
        for locale in ("en", "pt-BR"):
            root = client.get(f"/{locale}/")
            assert f'lang="{locale}"' in root.text
            for slug in ("product", "shipping", "faq", "contact"):
                assert f'href="/{locale}/{slug}"' in root.text
                assert client.get(f"/{locale}/{slug}").status_code == 200
