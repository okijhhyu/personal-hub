from datetime import date, timedelta

from .conftest import register

TODAY = date.today()


def make_event(client, auth, **kw):
    body = {"title": "Run", "start_date": "2026-03-02", "freq": "weekly", "byweekday": [0]}
    body.update(kw)
    r = client.post("/api/events", json=body, headers=auth)
    assert r.status_code == 201, r.text
    return r.json()[0]


def cal(client, auth, a="2026-03-01", b="2026-03-31"):
    r = client.get(f"/api/calendar?from={a}&to={b}", headers=auth)
    assert r.status_code == 200, r.text
    return r.json()


# ---------- auth / profile ----------
def test_register_validates_birth_date_and_country(client):
    base = {"email": "b@example.com", "password": "password123", "name": "B", "country": "LT", "topics": ["world"]}
    assert client.post("/api/auth/register", json={**base, "birth_date": "2999-01-01"}).status_code == 422
    assert client.post("/api/auth/register", json={**base, "birth_date": "1990-01-01", "country": "ZZ"}).status_code == 422
    assert client.post("/api/auth/register", json={**base, "birth_date": "1990-01-01", "topics": []}).status_code == 422


def test_register_login_profile_age_zodiac(client):
    headers, user = register(client)
    assert user["zodiac"] == "aries" and user["age"] >= 30
    assert sorted(user["source_ids"]) == ["bbc-tech", "bbc-world", "habr", "hn", "lenta", "meduza"]
    assert client.post("/api/auth/register", json={"email": "ann@example.com", "password": "password123", "name": "A", "birth_date": "1990-01-01", "country": "LT", "topics": ["world"]}).status_code == 409
    assert client.post("/api/auth/login", json={"email": "ann@example.com", "password": "nope-nope"}).status_code == 401
    ok = client.post("/api/auth/login", json={"email": "ANN@example.com", "password": "password123"})
    assert ok.status_code == 200
    assert client.get("/api/profile").status_code == 401
    r = client.patch("/api/profile", json={"language": "ru", "topics": ["sport"]}, headers=headers)
    assert r.json()["language"] == "ru" and r.json()["topics"] == ["sport"]


# ---------- calendar ----------
def test_weekly_event_and_holidays_and_birthday(client, auth):
    make_event(client, auth)
    data = cal(client, auth)
    assert [o["date"] for o in data["occurrences"]] == ["2026-03-02", "2026-03-09", "2026-03-16", "2026-03-23", "2026-03-30"]
    assert all(o["recurring"] for o in data["occurrences"])
    assert any(h["date"] == "2026-03-11" for h in data["holidays"])  # Lithuania: Restoration of Independence
    assert "Independence" in next(h["name"] for h in data["holidays"] if h["date"] == "2026-03-11")  # English UI -> English names
    assert data["birthdays"] == [{"date": "2026-03-25", "age": 31}]


def test_delete_modes(client, auth):
    ev = make_event(client, auth)
    url = f"/api/events/{ev['id']}"
    assert client.delete(url + "?mode=this", headers=auth).status_code == 422  # date missing
    assert client.delete(url + "?mode=this&date=2026-03-10", headers=auth).status_code == 404  # not an occurrence
    assert client.delete(url + "?mode=this&date=2026-03-09", headers=auth).json() == {"deleted": "occurrence"}
    assert "2026-03-09" not in [o["date"] for o in cal(client, auth)["occurrences"]]

    assert client.delete(url + "?mode=this_and_following&date=2026-03-23", headers=auth).json() == {"deleted": "following"}
    assert [o["date"] for o in cal(client, auth)["occurrences"]] == ["2026-03-02", "2026-03-16"]

    assert client.delete(url + "?mode=all", headers=auth).json() == {"deleted": "series"}
    assert cal(client, auth)["occurrences"] == []


def test_delete_following_from_first_occurrence_removes_series(client, auth):
    ev = make_event(client, auth)
    client.delete(f"/api/events/{ev['id']}?mode=this_and_following&date=2026-03-02", headers=auth)
    assert client.get(f"/api/events/{ev['id']}", headers=auth).status_code == 404


def test_multi_date_create_and_clear_days(client, auth):
    made = client.post("/api/events", json={"title": "Dentist", "dates": ["2026-03-03", "2026-03-05", "2026-03-05"]}, headers=auth).json()
    assert len(made) == 2 and made[0]["group_id"] == made[1]["group_id"] is not None
    assert client.post("/api/events", json={"title": "x", "dates": ["2026-03-03", "2026-03-04"], "freq": "daily"}, headers=auth).status_code == 422
    make_event(client, auth)  # Mondays
    assert client.post("/api/calendar/clear-days", json={"dates": ["2026-03-03", "2026-03-09"]}, headers=auth).json() == {"removed": 2}
    days = [o["date"] for o in cal(client, auth)["occurrences"]]
    assert "2026-03-03" not in days and "2026-03-09" not in days and "2026-03-05" in days and "2026-03-16" in days


def test_events_are_private(client, auth):
    ev = make_event(client, auth)
    other, _ = register(client, "bob@example.com")
    assert client.get(f"/api/events/{ev['id']}", headers=other).status_code == 404
    assert client.delete(f"/api/events/{ev['id']}", headers=other).status_code == 404
    assert cal(client, other)["occurrences"] == []


def test_patch_series(client, auth):
    ev = make_event(client, auth)
    r = client.patch(f"/api/events/{ev['id']}", json={"title": "Long run", "freq": "daily", "byweekday": None}, headers=auth)
    assert r.json()["title"] == "Long run"
    assert len(cal(client, auth, "2026-03-02", "2026-03-04")["occurrences"]) == 3


# ---------- habits ----------
def test_habits_per_day_and_streak(client, auth):
    h = client.post("/api/habits", json={"name": "Read"}, headers=auth).json()
    for d in (TODAY, TODAY - timedelta(days=1), TODAY - timedelta(days=3)):
        r = client.post(f"/api/habits/{h['id']}/toggle", json={"day": d.isoformat()}, headers=auth).json()
    assert r["streak"] == 2 and r["total_done"] == 3 and (TODAY - timedelta(days=3)).isoformat() in r["done_dates"]
    r = client.post(f"/api/habits/{h['id']}/toggle", json={"day": TODAY.isoformat()}, headers=auth).json()  # undo
    assert r["streak"] == 1 and r["total_done"] == 2  # streak counts from yesterday while today is open
    assert client.post(f"/api/habits/{h['id']}/toggle", json={"day": (TODAY + timedelta(days=1)).isoformat()}, headers=auth).status_code == 422
    assert client.delete(f"/api/habits/{h['id']}", headers=auth).status_code == 204
    assert client.get("/api/habits", headers=auth).json() == []


# ---------- news + adaptation ----------
def news(client, auth, topic=None, limit=50):
    r = client.get(f"/api/news?limit={limit}" + (f"&topic={topic}" if topic else ""), headers=auth)
    assert r.status_code == 200, r.text
    return r.json()


def test_news_filtered_by_interests_and_marked_demo(client, auth):
    data = news(client, auth)
    assert data["items"] and all(a["demo"] for a in data["items"])  # offline demo mode is always labelled
    assert {a["topic"] for a in data["items"]} == {"world", "technology"}
    assert news(client, auth, "technology")["items"] and {a["topic"] for a in news(client, auth, "technology")["items"]} == {"technology"}


def test_language_is_a_profile_signal(client, auth):
    items = news(client, auth)["items"]
    en = [a for a in items if a["source_id"].startswith(("bbc", "hn"))]
    ru = [a for a in items if a["source_id"] in ("lenta", "meduza", "habr")]
    assert all(a["language_factor"] == 1.0 for a in en) and all(a["language_factor"] == 0.7 for a in ru)


def test_interest_change_recomputes_selection(client, auth):
    client.patch("/api/profile", json={"topics": ["science"], "source_ids": ["bbc-science", "nplus1"]}, headers=auth)
    assert {a["topic"] for a in news(client, auth)["items"]} == {"science"}


def test_feedback_adapts_ranking_and_reset(client, auth):
    before = news(client, auth)["items"]
    tech = next(a for a in before if a["topic"] == "technology")
    for _ in range(3):
        r = client.post("/api/news/feedback", json={"action": "interesting", "article_id": tech["id"], "title": tech["title"], "topic": "technology", "source_id": tech["source_id"]}, headers=auth)
        assert r.json()["applied"]["topic"] > 0
    after = news(client, auth)["items"]
    same = next(a for a in after if a["id"] == tech["id"])
    assert same["topic_weight"] > tech["topic_weight"] and same["score"] > tech["score"]

    world = next(a for a in before if a["topic"] == "world")
    client.post("/api/news/feedback", json={"action": "not_interesting", "article_id": world["id"], "title": world["title"], "topic": "world", "source_id": world["source_id"]}, headers=auth)
    assert world["id"] not in [a["id"] for a in news(client, auth)["items"]]  # hidden

    state = client.get("/api/adaptation", headers=auth).json()
    assert {t["key"]: t["weight"] for t in state["topics"]}["technology"] > 1.0
    assert {t["key"]: t["weight"] for t in state["topics"]}["world"] < 1.0
    assert state["hidden_count"] == 1 and len(state["events"]) == 4 and state["events"][0]["action"] == "not_interesting"

    assert client.post("/api/adaptation/reset", headers=auth).status_code == 204
    state = client.get("/api/adaptation", headers=auth).json()
    assert all(t["weight"] == 1.0 for t in state["topics"]) and state["events"] == [] and state["hidden_count"] == 0
    assert world["id"] in [a["id"] for a in news(client, auth)["items"]]


def test_weights_are_clamped(client, auth):
    a = news(client, auth)["items"][0]
    body = {"action": "interesting", "article_id": a["id"], "title": a["title"], "topic": a["topic"], "source_id": a["source_id"]}
    for _ in range(15):
        client.post("/api/news/feedback", json=body, headers=auth)
    w = {t["key"]: t["weight"] for t in client.get("/api/adaptation", headers=auth).json()["topics"]}
    assert w[a["topic"]] == 3.0


def test_telegram_accepts_links_and_names(client, auth):
    forms = ["https://t.me/gigabyteru", "t.me/s/durov_news", "http://telegram.me/channel_one/123?single", "@name_five", "plainname"]
    got = []
    for raw in forms:
        r = client.post("/api/telegram", json={"username": raw, "topic": "technology"}, headers=auth)
        assert r.status_code == 201, (raw, r.text)
        got.append(r.json()["username"])
    assert got == ["gigabyteru", "durov_news", "channel_one", "name_five", "plainname"]
    for bad in ["https://t.me/+AbCdEfGhIj", "https://t.me/joinchat/AAAA", "https://evil.example/t.me/abcde", "ab", "https://t.me/"]:
        assert client.post("/api/telegram", json={"username": bad, "topic": "world"}, headers=auth).status_code == 422, bad
    assert client.post("/api/telegram", json={"username": "t.me/GigabyteRU", "topic": "world"}, headers=auth).status_code == 409  # case-insensitive duplicate


def test_telegram_channel_without_public_posts_reports_error(client, auth, monkeypatch):
    from types import SimpleNamespace
    from app.services import news_fetcher

    async def empty_page(client, url):
        return SimpleNamespace(text="<html><body>channel preview disabled</body></html>", content=b"")

    client.post("/api/telegram", json={"username": "t.me/gigabyteru", "topic": "technology"}, headers=auth)
    client.patch("/api/profile", json={"source_ids": ["bbc-tech"]}, headers=auth)
    monkeypatch.setattr(news_fetcher, "NEWS_OFFLINE", False)
    monkeypatch.setattr(news_fetcher, "_get", empty_page)
    news_fetcher._cache.clear()
    data = client.get("/api/news?topic=technology", headers=auth).json()
    assert any("@gigabyteru" in e and "no public posts" in e for e in data["errors"])


def test_telegram_channels(client, auth):
    r = client.post("/api/telegram", json={"username": "@durov", "topic": "technology"}, headers=auth)
    assert r.status_code == 201 and r.json()["username"] == "durov"
    assert client.post("/api/telegram", json={"username": "durov", "topic": "technology"}, headers=auth).status_code == 409
    assert client.post("/api/telegram", json={"username": "../etc", "topic": "world"}, headers=auth).status_code == 422
    assert [c["username"] for c in client.get("/api/telegram", headers=auth).json()] == ["durov"]
    assert "@durov" in [s["name"] for s in client.get("/api/adaptation", headers=auth).json()["sources"]]
    assert client.delete(f"/api/telegram/{r.json()['id']}", headers=auth).status_code == 204


# ---------- entertainment ----------
def test_horoscope_is_deterministic_and_localised(client, auth):
    a = client.get("/api/fun/day?date=2026-03-10", headers=auth).json()
    b = client.get("/api/fun/day?date=2026-03-10", headers=auth).json()
    c = client.get("/api/fun/day?date=2026-03-11", headers=auth).json()
    assert a == b and a != c and a["horoscope"]["sign"] == "aries" and "entertainment" in a["disclaimer"]
    client.patch("/api/profile", json={"language": "ru"}, headers=auth)
    assert "развлечения" in client.get("/api/fun/day?date=2026-03-10", headers=auth).json()["disclaimer"]


def test_tarot_one_card_per_day(client, auth):
    state = client.get("/api/fun/tarot?date=2026-03-10", headers=auth).json()
    assert state["drawn"] is None and state["slots"] == 7
    first = client.post("/api/fun/tarot/draw", json={"day": "2026-03-10", "slot": 2}, headers=auth).json()
    assert first["already_drawn"] is False and first["drawn"]["slot"] == 2
    again = client.post("/api/fun/tarot/draw", json={"day": "2026-03-10", "slot": 5}, headers=auth).json()
    assert again["already_drawn"] is True and again["drawn"] == first["drawn"]  # no re-draw
    assert client.get("/api/fun/tarot?date=2026-03-10", headers=auth).json()["drawn"] == first["drawn"]
    other_day = client.post("/api/fun/tarot/draw", json={"day": "2026-03-11", "slot": 2}, headers=auth).json()
    assert other_day["already_drawn"] is False
    assert client.post("/api/fun/tarot/draw", json={"day": "2026-03-12", "slot": 9}, headers=auth).status_code == 422


def test_dice(client, auth):
    results = {client.post("/api/fun/dice/roll", json={"sides": 6}, headers=auth).json()["result"] for _ in range(40)}
    assert results <= set(range(1, 7)) and len(results) > 1
    assert client.post("/api/fun/dice/roll", json={"sides": 7}, headers=auth).status_code == 422
    assert len(client.get("/api/fun/dice/history", headers=auth).json()) == 10


def test_failed_source_reports_error_and_never_shows_fake_news(client, auth, monkeypatch):
    """Spec: tell the user a source is unavailable, never pass invented news off as real."""
    from app.services import news_fetcher

    async def boom(client, url):
        raise ConnectionError("no network")

    monkeypatch.setattr(news_fetcher, "NEWS_OFFLINE", False)
    monkeypatch.setattr(news_fetcher, "_get", boom)
    news_fetcher._cache.clear()
    data = client.get("/api/news", headers=auth).json()
    assert data["items"] == [] and data["sample_sources"] == []
    assert len(data["errors"]) == 6 and all("ConnectionError" in e for e in data["errors"])
