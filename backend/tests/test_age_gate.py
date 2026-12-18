from datetime import date

import pytest

from app.services.age_gate import MIN_AGE, access_status

from .conftest import birth_for_age, register

NEWS_AND_FUN = [
    ("get", "/api/news", None),
    ("get", "/api/news?limit=5&cursor=abc", None),
    ("get", "/api/news/updates?since=2026-01-01T00:00:00Z", None),
    ("post", "/api/news/feedback", {"action": "click", "article_id": "a", "title": "t", "topic": "world", "source_id": "bbc-world"}),
    ("get", "/api/telegram", None),
    ("post", "/api/telegram", {"username": "gigabyteru", "topic": "world"}),
    ("delete", "/api/telegram/1", None),
    ("get", "/api/adaptation", None),
    ("post", "/api/adaptation/reset", None),
    ("get", "/api/fun/daily", None),
    ("get", "/api/fun/day?date=2026-03-10", None),
    ("get", "/api/fun/tarot?date=2026-03-10", None),
    ("post", "/api/fun/tarot/draw", {"day": "2026-03-10", "slot": 1}),
    ("post", "/api/fun/dice/roll", {"sides": 6}),
    ("get", "/api/fun/dice/history", None),
]


def call(client, headers, method, url, body):
    return getattr(client, method)(url, headers=headers, **({"json": body} if body is not None else {}))


# ---------- the rule itself ----------
@pytest.mark.parametrize("birth, today, expected", [
    (date(2014, 12, 17), date(2026, 12, 17), "ok"),                  # exactly 12 today
    (date(2014, 12, 18), date(2026, 12, 17), "age_restricted"),      # turns 12 tomorrow -> still 11
    (date(2014, 12, 31), date(2026, 12, 17), "age_restricted"),      # same year difference, birthday later in the year
    (date(2014, 1, 1), date(2026, 12, 17), "ok"),
    (date(2010, 5, 5), date(2026, 12, 17), "ok"),
    (date(2015, 6, 1), date(2026, 12, 17), "age_restricted"),
    (date(2016, 12, 17), date(2026, 12, 17), "age_restricted"),      # 10
    (date(2026, 12, 17), date(2026, 12, 17), "age_restricted"),      # born today
    (date(2012, 2, 29), date(2024, 2, 28), "age_restricted"),        # leap day: 12th birthday is not yet reached
    (date(2012, 2, 29), date(2024, 2, 29), "ok"),
    (None, date(2026, 12, 17), "birth_date_required"),
    (date(2027, 1, 1), date(2026, 12, 17), "birth_date_required"),   # in the future
    (date(1899, 1, 1), date(2026, 12, 17), "birth_date_required"),   # implausible
])
def test_access_status(birth, today, expected):
    assert access_status(birth, today) == expected


def test_minimum_age_is_12():
    assert MIN_AGE == 12


# ---------- through the API ----------
def test_user_aged_11_gets_nothing_from_any_news_or_entertainment_endpoint(client):
    headers, user = register(client, "kid@example.com", birth_date=birth_for_age(11), topics=[])
    assert user["access"] == "age_restricted" and user["age"] == 11 and user["topics"] == [] and user["source_ids"] == []
    for method, url, body in NEWS_AND_FUN:
        r = call(client, headers, method, url, body)
        assert r.status_code == 403, (method, url, r.status_code, r.text)
        assert r.json()["detail"] == {"code": "age_restricted", "min_age": 12}, (method, url)
    # the rest of the page keeps working
    assert client.get("/api/profile", headers=headers).status_code == 200
    assert client.get("/api/habits", headers=headers).status_code == 200
    assert client.get("/api/calendar?from=2026-03-01&to=2026-03-31", headers=headers).status_code == 200


def test_user_aged_exactly_12_has_access(client):
    headers, user = register(client, "twelve@example.com", birth_date=birth_for_age(12))
    assert user["access"] == "ok" and user["age"] == 12
    assert client.get("/api/news", headers=headers).status_code == 200
    assert client.get("/api/fun/day?date=2026-03-10", headers=headers).status_code == 200
    assert client.get("/api/adaptation", headers=headers).status_code == 200


def test_user_turning_12_tomorrow_is_still_blocked(client):
    headers, user = register(client, "almost@example.com", birth_date=birth_for_age(12, days_until_next_birthday=1), topics=[])
    assert user["age"] == 11 and user["access"] == "age_restricted"
    assert client.get("/api/news", headers=headers).status_code == 403


def test_user_older_than_12_has_access(client):
    headers, user = register(client, "adult@example.com", birth_date="1990-06-15")
    assert user["access"] == "ok"
    assert client.get("/api/news", headers=headers).status_code == 200
    assert client.get("/api/fun/daily", headers=headers).status_code == 200


def test_registration_rules_depend_on_age(client):
    base = {"email": "r@example.com", "password": "password123", "name": "R", "country": "LT", "language": "en"}
    adult = {**base, "birth_date": "1990-01-01"}
    assert client.post("/api/auth/register", json={**adult, "topics": []}).status_code == 422  # adults must pick an interest
    kid = client.post("/api/auth/register", json={**base, "email": "k@example.com", "birth_date": birth_for_age(10), "topics": ["world"], "source_ids": ["bbc-world"]})
    assert kid.status_code == 201
    assert kid.json()["user"]["topics"] == [] and kid.json()["user"]["source_ids"] == []  # nothing news-related is stored


def test_changing_birth_date_recalculates_access(client):
    headers, _ = register(client, "change@example.com", birth_date=birth_for_age(11), topics=[])
    assert client.get("/api/news", headers=headers).status_code == 403
    assert client.patch("/api/profile", json={"topics": ["world"]}, headers=headers).status_code == 403  # no news settings while restricted

    r = client.patch("/api/profile", json={"birth_date": birth_for_age(12)}, headers=headers)
    assert r.status_code == 200 and r.json()["access"] == "ok" and len(r.json()["topics"]) >= 1  # starts with default interests
    assert client.get("/api/news", headers=headers).status_code == 200

    r = client.patch("/api/profile", json={"birth_date": birth_for_age(9)}, headers=headers)
    assert r.json()["access"] == "age_restricted"
    assert client.get("/api/news", headers=headers).status_code == 403
    assert client.get("/api/fun/dice/history", headers=headers).status_code == 403


def test_invalid_birth_date_is_rejected(client):
    headers, _ = register(client, "bad@example.com")
    assert client.patch("/api/profile", json={"birth_date": "2999-01-01"}, headers=headers).status_code == 422
    assert client.patch("/api/profile", json={"birth_date": "1800-01-01"}, headers=headers).status_code == 422
    assert client.get("/api/news", headers=headers).status_code == 200  # the profile is unchanged
