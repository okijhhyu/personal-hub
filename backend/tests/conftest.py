import os
import tempfile

_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["NEWS_OFFLINE"] = "1"  # tests never touch the network

import pytest
from fastapi.testclient import TestClient

from app.db import Base, engine
from app.main import app


@pytest.fixture()
def client():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with TestClient(app) as c:
        yield c


def register(client, email="ann@example.com", **over):
    body = {
        "email": email, "password": "password123", "name": "Ann", "birth_date": "1995-03-25",
        "country": "LT", "language": "en", "topics": ["world", "technology"], "source_ids": [],
    }
    body.update(over)
    r = client.post("/api/auth/register", json=body)
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}, r.json()["user"]


@pytest.fixture()
def auth(client):
    return register(client)[0]


# ---------- helpers for the age gate and pagination tests ----------
from datetime import date, datetime, timedelta, timezone  # noqa: E402


def birth_for_age(years: int, days_until_next_birthday: int = 0) -> str:
    """Birth date of someone who is `years` old today; a positive shift makes the next birthday that many days away."""
    t = date.today()
    try:
        born = t.replace(year=t.year - years)
    except ValueError:  # 29 Feb
        born = t.replace(year=t.year - years, day=28)
    return (born + timedelta(days=days_until_next_birthday)).isoformat()


def add_articles(source_id: str, n: int, *, newest_minutes_ago: int = 10_000, step_minutes: int = 7, prefix: str = "x", created_at=None, demo: bool = True):
    """Insert n articles straight into the archive. Returns their ids."""
    from app.db import SessionLocal
    from app.models import Article

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    ids = []
    with SessionLocal() as db:
        for i in range(n):
            aid = f"{prefix}{source_id}{i}"[:40]
            db.add(Article(id=aid, source_id=source_id, title=f"{prefix} story {i}", url=f"https://example.com/{aid}", summary="",
                           published=now - timedelta(minutes=newest_minutes_ago + i * step_minutes), demo=demo, created_at=created_at or now))
            ids.append(aid)
        db.commit()
    return ids
