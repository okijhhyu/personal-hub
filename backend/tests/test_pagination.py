"""Cursor pagination over the article archive, the updates endpoint and Telegram history paging."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from app.db import SessionLocal
from app.models import Article
from app.services import news_fetcher, news_store

from .conftest import add_articles, register


def walk(client, headers, limit=20, topic=None, start_cursor=None, max_pages=400):
    pages, cursor = [], start_cursor
    while True:
        url = f"/api/news?limit={limit}" + (f"&topic={topic}" if topic else "") + (f"&cursor={cursor}" if cursor else "")
        r = client.get(url, headers=headers)
        assert r.status_code == 200, r.text
        pages.append(r.json())
        if not pages[-1]["has_more"]:
            return pages
        cursor = pages[-1]["next_cursor"]
        assert len(pages) < max_pages, "pagination never ends"


def ids_of(pages):
    return [a["id"] for p in pages for a in p["items"]]


def one_source_user(client, email="one@example.com"):
    return register(client, email, topics=["world"], source_ids=["bbc-world"])[0]


def archive_count(source_ids):
    with SessionLocal() as db:
        return db.query(Article).filter(Article.source_id.in_(source_ids), Article.demo.is_(True)).count()


# ---------- no hidden ceiling ----------
def test_single_source_shows_far_more_than_four(client):
    headers = one_source_user(client)
    first = client.get("/api/news", headers=headers).json()
    assert len(first["items"]) == 20 and first["has_more"] is True  # a page is 20, not 4


def test_every_article_of_a_source_can_be_reached_page_by_page(client):
    headers = one_source_user(client)
    client.get("/api/news", headers=headers)  # first page refreshes the archive (demo data in tests)
    add_articles("bbc-world", 130)
    total = archive_count(["bbc-world"])
    assert total > 130
    pages = walk(client, headers, limit=20)
    ids = ids_of(pages)
    assert len(ids) == len(set(ids)) == total  # all of them, each once
    assert all(len(p["items"]) == 20 for p in pages[:-1])
    assert pages[-1]["has_more"] is False
    scores = [a["score"] for p in pages for a in p["items"]]
    assert all(x >= y - 1e-9 for x, y in zip(scores, scores[1:]))  # personalised order holds across pages


def test_page_size_does_not_change_the_result(client):
    headers, _ = register(client, "sizes@example.com", topics=["world", "technology", "science"])
    small = ids_of(walk(client, headers, limit=7))
    large = ids_of(walk(client, headers, limit=50))
    assert small == large and len(small) == len(set(small))
    assert len(small) == archive_count(["bbc-world", "bbc-tech", "bbc-science", "hn", "lenta", "meduza", "habr", "nplus1"])


def test_topic_filter_and_bad_cursor(client):
    headers, _ = register(client, "filt@example.com", topics=["world", "technology"])
    ids = ids_of(walk(client, headers, limit=30, topic="technology"))
    assert ids and len(ids) == len(set(ids))
    assert {a["topic"] for p in walk(client, headers, limit=30, topic="technology") for a in p["items"]} == {"technology"}
    assert client.get("/api/news?cursor=not-a-cursor", headers=headers).status_code == 400


# ---------- stability while new articles arrive ----------
def test_cursor_stays_consistent_when_new_articles_arrive(client):
    headers = one_source_user(client)
    page1 = client.get("/api/news?limit=10", headers=headers).json()
    everything_before = set(ids_of(walk(client, headers, limit=10)))

    newest = add_articles("bbc-world", 1, newest_minutes_ago=0, prefix="new-top")[0]            # ranks above the cursor
    oldest = add_articles("bbc-world", 1, newest_minutes_ago=60 * 24 * 400, prefix="new-low")[0]  # ranks far below it
    rest = walk(client, headers, limit=10, start_cursor=page1["next_cursor"])
    later = ids_of(rest)
    seen_first = {a["id"] for a in page1["items"]}

    assert not seen_first & set(later)                         # nothing shown twice
    assert len(later) == len(set(later))
    assert everything_before <= seen_first | set(later)        # nothing that existed was skipped
    assert oldest in later                                     # new but low-ranked: reached by "Show more"
    assert newest not in later                                 # new and high-ranked: arrives through the updates endpoint


def test_updates_return_only_what_is_new_and_respect_hidden(client):
    headers = one_source_user(client, "upd@example.com")
    first = client.get("/api/news?limit=20", headers=headers).json()
    since = first["server_time"]
    shown = {a["id"] for a in first["items"]}

    nothing = client.get("/api/news/updates", params={"since": since}, headers=headers).json()
    assert nothing["items"] == []                                                   # no new publications -> nothing changes

    fresh = add_articles("bbc-world", 3, newest_minutes_ago=1, prefix="fresh")
    backfilled = add_articles("bbc-world", 2, newest_minutes_ago=60 * 24 * 90, prefix="hist",
                              created_at=datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=90))
    got = client.get("/api/news/updates", params={"since": since}, headers=headers).json()
    ids = [a["id"] for a in got["items"]]
    assert set(ids) == set(fresh) and not set(ids) & shown
    assert not set(backfilled) & set(ids)                                             # old history is never "news"
    assert [a["score"] for a in got["items"]] == sorted((a["score"] for a in got["items"]), reverse=True)

    a = got["items"][0]
    client.post("/api/news/feedback", json={"action": "not_interesting", "article_id": a["id"], "title": a["title"], "topic": a["topic"], "source_id": a["source_id"]}, headers=headers)
    again = client.get("/api/news/updates", params={"since": since}, headers=headers).json()
    assert a["id"] not in [x["id"] for x in again["items"]]


def test_hidden_article_disappears_from_every_page(client):
    headers = one_source_user(client, "hide@example.com")
    before = walk(client, headers, limit=15)
    victim = before[1]["items"][3]
    client.post("/api/news/feedback", json={"action": "not_interesting", "article_id": victim["id"], "title": victim["title"], "topic": victim["topic"], "source_id": victim["source_id"]}, headers=headers)
    after_ids = ids_of(walk(client, headers, limit=15))
    assert victim["id"] not in after_ids and len(after_ids) == len(ids_of(before)) - 1


def test_personalisation_still_decides_the_order(client):
    headers, _ = register(client, "pers@example.com", topics=["world", "technology"])
    base = walk(client, headers, limit=50)
    tech = next(a for p in base for a in p["items"] if a["topic"] == "technology" and a["source_id"] == "hn")
    for _ in range(4):
        client.post("/api/news/feedback", json={"action": "interesting", "article_id": tech["id"], "title": tech["title"], "topic": "technology", "source_id": "hn"}, headers=headers)
    after = walk(client, headers, limit=50)
    pos = lambda pages: [a["id"] for p in pages for a in p["items"]].index(tech["id"])  # noqa: E731
    assert pos(after) < pos(base)                                                      # boosted topic and source rank higher
    items = [a for p in after for a in p["items"]]
    assert all(x["score"] >= y["score"] - 1e-9 for x, y in zip(items, items[1:]))
    assert len(ids_of(after)) == len(set(ids_of(after)))


# ---------- Telegram: the whole history, not just the newest page ----------
def fake_channel(total: int, page: int = 20, media_only_every: int = 5, fail_once_before: int | None = None):
    """A public channel with messages 1..total; every `media_only_every`-th has no text. Records every request."""
    calls, state = [], {"failed": False}
    base = datetime(2026, 12, 1, tzinfo=timezone.utc)

    def html(numbers):
        out = []
        for n in numbers:
            when = (base + timedelta(minutes=n)).isoformat()
            text = "" if n % media_only_every == 0 else f'<div class="tgme_widget_message_text">Post number {n}</div>'
            out.append(f'<div class="tgme_widget_message" data-post="bigchan/{n}"><a class="tgme_widget_message_date" href="https://t.me/bigchan/{n}"><time datetime="{when}"></time></a>{text}</div>')
        return "<html><body>" + "".join(out) + "</body></html>"

    async def fake_get(client, url):
        calls.append(url)
        before = int(url.split("before=")[1]) if "before=" in url else total + 1
        if fail_once_before is not None and before == fail_once_before and not state["failed"]:
            state["failed"] = True
            raise ConnectionError("boom")
        hi, lo = before - 1, max(before - page, 1)
        return SimpleNamespace(text=html(range(lo, hi + 1)), content=b"")

    return fake_get, calls


def go_live(monkeypatch, fake_get):
    for module in (news_fetcher, news_store):
        monkeypatch.setattr(module, "NEWS_OFFLINE", False)
    monkeypatch.setattr(news_fetcher, "_get", fake_get)
    news_fetcher._cache.clear()


def telegram_user(client, email="tg@example.com"):
    headers, _ = register(client, email, topics=["technology"])
    client.patch("/api/profile", json={"source_ids": []}, headers=headers)  # only the channel
    assert client.post("/api/telegram", json={"username": "https://t.me/bigchan", "topic": "technology"}, headers=headers).status_code == 201
    return headers


def test_telegram_history_is_read_back_to_the_first_post(client, monkeypatch):
    fake_get, calls = fake_channel(total=95)
    go_live(monkeypatch, fake_get)
    headers = telegram_user(client)

    pages = walk(client, headers, limit=10)
    ids = ids_of(pages)
    expected = [n for n in range(1, 96) if n % 5]                        # 76 posts with text
    assert len(ids) == len(set(ids)) == len(expected)
    titles = [a["title"] for p in pages for a in p["items"]]
    assert sorted(int(t.split()[-1]) for t in titles) == expected          # newest-first order is time order here
    assert [int(t.split()[-1]) for t in titles] == sorted(expected, reverse=True)
    assert pages[-1]["has_more"] is False
    older_requests = [u for u in calls if "before=" in u]
    assert len(older_requests) >= 3                                        # it walked back several pages (95 posts, 20 per page)

    calls.clear()
    news_fetcher._cache.clear()
    again = ids_of(walk(client, headers, limit=25))
    assert len(again) == len(expected) and not [u for u in calls if "before=" in u]   # history is cached; the end is remembered


def test_failed_history_read_can_be_retried_with_show_more(client, monkeypatch):
    fake_get, calls = fake_channel(total=60, fail_once_before=41)
    go_live(monkeypatch, fake_get)
    headers = telegram_user(client, "tg2@example.com")
    first = client.get("/api/news?limit=30", headers=headers).json()
    assert len(first["items"]) <= 30
    page = first
    seen = {a["id"] for a in first["items"]}
    for _ in range(10):
        if not page["has_more"]:
            break
        page = client.get(f"/api/news?limit=30&cursor={page['next_cursor']}", headers=headers).json()
        seen |= {a["id"] for a in page["items"]}
    assert len(seen) == len([n for n in range(1, 61) if n % 5])             # the retry completed the list
    assert any("before=41" in u for u in calls)


def test_rss_parser_keeps_every_entry_and_normalises_urls():
    entries = "".join(f"<item><title>T{i}</title><link>https://ex.com/a/{i}?utm_source=x#frag</link></item>" for i in range(150))
    xml = f'<?xml version="1.0"?><rss version="2.0"><channel><title>t</title>{entries}</channel></rss>'.encode()
    items = news_fetcher.parse_rss(xml, {"id": "x"})
    assert len(items) == 150                                                  # no cap at 30 any more
    assert items[0]["url"] == "https://ex.com/a/0" and len({i["id"] for i in items}) == 150
    assert news_fetcher.article_id("https://ex.com/a/0?utm_medium=y") == items[0]["id"]  # same story, same id
