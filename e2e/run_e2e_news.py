"""Browser checks for: age limit 12+, automatic refresh every 5 minutes, "Show more" through the whole archive.

Needs the backend on :8000 started with  NEWS_OFFLINE=1 DATABASE_URL=sqlite:////tmp/e2e.db  and the frontend on :5173.
The 5-minute interval is shortened to 1.5 s for the test through localStorage.newsRefreshMs (the code default stays 300000 ms).

    python e2e/run_e2e_news.py      # E2E_DB=/tmp/e2e.db by default
"""
import hashlib
import os
import re
import sqlite3
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

BASE = "http://127.0.0.1:5173"
DB = os.environ.get("E2E_DB", "/tmp/e2e.db")
SHOTS = Path(__file__).resolve().parent.parent / "docs" / "screenshots"
SHOTS.mkdir(parents=True, exist_ok=True)
T = date.today()
steps = []


def ok(msg):
    steps.append(msg)
    print("ok  ", msg)


def born(years):
    try:
        return T.replace(year=T.year - years).isoformat()
    except ValueError:
        return T.replace(year=T.year - years, day=28).isoformat()


def stamp(minutes_ago=0):
    return (datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=minutes_ago)).strftime("%Y-%m-%d %H:%M:%S.%f")


def add_article(source, title, minutes_ago=0):
    """Insert a new article straight into the archive, as if the source had just published it."""
    aid = hashlib.sha1(title.encode()).hexdigest()[:16]
    con = sqlite3.connect(DB)
    con.execute("insert into articles (id, source_id, title, url, summary, published, ext_id, demo, created_at) values (?,?,?,?,?,?,?,?,?)",
                (aid, source, title, f"https://example.com/e2e/{aid}", "", stamp(minutes_ago), None, 1, stamp(0)))
    con.commit()
    con.close()
    return aid


def archive_count(sources):
    con = sqlite3.connect(DB)
    n = con.execute(f"select count(*) from articles where demo=1 and source_id in ({','.join('?' * len(sources))})", sources).fetchone()[0]
    con.close()
    return n


def register(page, email, birth, topics=("World",), expect_interests=True):
    page.goto(f"{BASE}/register")
    page.fill("input[autocomplete=given-name]", "Test")
    page.fill("input[type=email]", email)
    page.fill("input[type=password]", "password123")
    page.fill("input[type=date]", birth)
    page.select_option("select", "LT")
    if expect_interests:
        for t in topics:
            page.get_by_role("button", name=t, exact=True).click()
    page.get_by_role("button", name="Create account").click()


def cards(page):
    return page.locator("[data-test=news-card]")


def titles(page):
    return page.locator("[data-test=news-card] .headline").all_inner_texts()


def watch_requests(page):
    log = []
    page.on("request", lambda r: log.append(r.url))
    return log


def load_everything(page, limit_clicks=80):
    """Click 'Show more' until it goes away. A click may add no cards when the last page only repeats stories already shown."""
    clicks = 0
    while page.locator("[data-test=show-more]").count():
        before = cards(page).count()
        page.locator("[data-test=show-more]").click()
        page.wait_for_function(
            "(b) => document.querySelectorAll('[data-test=news-card]').length !== b || document.querySelector('[data-test=end-of-list]')",
            arg=before, timeout=8000)
        clicks += 1
        assert clicks < limit_clicks
    return clicks


SENSITIVE = ("/api/news", "/api/fun", "/api/telegram", "/api/adaptation")
hit = lambda log, start=0: [u for u in log[start:] if any(p in u for p in SENSITIVE)]  # noqa: E731


with sync_playwright() as pw:
    browser = pw.chromium.launch()
    errors = []

    def new_page(width=1366, height=900):
        ctx = browser.new_context(viewport={"width": width, "height": height}, locale="en-GB")
        ctx.add_init_script("localStorage.setItem('newsRefreshMs', '1500')")
        p = ctx.new_page()
        p.on("pageerror", lambda e: errors.append(str(e)))
        return p

    # =============================== 1. AGE LIMIT ===============================
    kid = new_page()
    log = watch_requests(kid)
    kid.goto(f"{BASE}/register")
    kid.fill("input[type=date]", born(11))
    expect(kid.get_by_text("News and entertainment are available from age 12")).to_be_visible()
    expect(kid.get_by_role("button", name="World", exact=True)).to_have_count(0)
    ok("registration form for an 11-year-old offers no interests or sources")
    register(kid, f"kid-{uuid.uuid4().hex[:6]}@example.com", born(11), expect_interests=False)
    expect(kid.get_by_role("heading", name="News and entertainment are available from age 12")).to_be_visible()
    expect(kid.get_by_role("heading", name="News", exact=True)).to_have_count(0)
    expect(kid.get_by_role("heading", name="For fun")).to_have_count(0)
    expect(kid.get_by_role("heading", name="Calendar")).to_be_visible()
    expect(kid.get_by_role("heading", name="Habits")).to_be_visible()
    kid.screenshot(path=str(SHOTS / "07-under-12.png"), full_page=True)
    kid.wait_for_timeout(2500)  # longer than one refresh interval
    assert not hit(log), hit(log)
    ok("11 years: no news, no entertainment, no source controls, and not a single request for them")

    kid.get_by_role("button", name="Profile", exact=True).click()
    dlg = kid.get_by_role("dialog")
    expect(dlg.get_by_text("Telegram channels")).to_have_count(0)
    expect(dlg.get_by_role("button", name="Technology", exact=True)).to_have_count(0)
    assert not hit(log), hit(log)
    ok("profile dialog of a minor has no interests, sources or Telegram controls")

    dlg.locator("input[type=date]").fill(born(12))
    expect(dlg.get_by_role("button", name="Technology", exact=True)).to_be_visible()
    dlg.get_by_role("button", name="Save").click()
    expect(kid.get_by_role("heading", name="For fun")).to_be_visible()
    expect(kid.get_by_role("heading", name="News", exact=True)).to_be_visible()
    expect(cards(kid).first).to_be_visible()
    ok("birth date changed to exactly 12 today: sections appear without reloading")

    mark = len(log)
    kid.get_by_role("button", name="Interests & profile").click()
    kid.get_by_role("dialog").locator("input[type=date]").fill(born(11))
    kid.get_by_role("dialog").get_by_role("button", name="Save").click()
    expect(kid.get_by_role("heading", name="For fun")).to_have_count(0)
    expect(kid.get_by_role("heading", name="News and entertainment are available from age 12")).to_be_visible()
    kid.wait_for_timeout(3200)  # two refresh intervals
    later = [u for u in hit(log, mark) if "/updates" in u]
    assert not later, later
    ok("changing the date back to 11 hides the sections and stops the automatic refresh")

    twelve = new_page()
    register(twelve, f"twelve-{uuid.uuid4().hex[:6]}@example.com", born(12))
    expect(twelve.get_by_role("heading", name="For fun")).to_be_visible()
    expect(cards(twelve).first).to_be_visible()
    ok("a user who is exactly 12 today gets news and entertainment")

    older = new_page()
    register(older, f"old-{uuid.uuid4().hex[:6]}@example.com", "1980-05-05")
    expect(older.get_by_role("heading", name="For fun")).to_be_visible()
    ok("an adult gets news and entertainment")

    # ============================ 2. PAGING THROUGH EVERYTHING ============================
    page = new_page()
    register(page, f"news-{uuid.uuid4().hex[:6]}@example.com", "1990-01-01", topics=("World", "Technology"))
    expect(cards(page).first).to_be_visible()
    expect(cards(page)).to_have_count(20)
    expect(page.get_by_role("heading", name="News", exact=True)).to_be_visible()
    ok("first page: 20 stories (not 4)")

    world = ["bbc-world", "lenta", "meduza", "bbc-tech", "hn", "habr"]
    expected_total = archive_count(world)
    assert expected_total >= 200, expected_total
    clicks = load_everything(page)
    expect(page.locator("[data-test=end-of-list]")).to_be_visible()
    page.locator("[data-test=end-of-list]").scroll_into_view_if_needed()
    page.screenshot(path=str(SHOTS / "08-news-end-of-list.png"))
    all_titles = titles(page)
    assert len(all_titles) == len(set(all_titles)) == expected_total, (len(all_titles), len(set(all_titles)), expected_total)
    assert clicks >= 8
    ok(f"'Show more' loaded the whole archive ({expected_total} stories, no duplicates) and then showed the end-of-list message")

    # ============================ 3. AUTOMATIC REFRESH ============================
    page.reload()
    expect(cards(page)).to_have_count(20)
    page.locator("[data-test=show-more]").click()
    expect(cards(page)).to_have_count(40)
    first_title = titles(page)[0]

    # scroll down to a card in the middle and remember where it is on screen
    target = cards(page).nth(25)
    target.scroll_into_view_if_needed()
    page.evaluate("window.scrollBy(0, 120)")
    target_title = target.locator(".headline").inner_text()
    top_before = target.bounding_box()["y"]
    scroll_before = page.evaluate("window.scrollY")
    assert scroll_before > 400

    add_article("bbc-world", "E2E breaking story one", minutes_ago=0)
    add_article("bbc-world", "E2E breaking story two", minutes_ago=1)
    expect(cards(page).first.locator(".headline")).to_have_text(re.compile(r"E2E breaking story"), timeout=6000)
    page.wait_for_timeout(900)  # let the fade-in finish
    assert titles(page)[:2].count("E2E breaking story one") == 1 and "E2E breaking story two" in titles(page)[:3]
    assert titles(page)[2] == first_title or first_title in titles(page)[2:5]  # old cards follow, in their old order
    top_after = cards(page).filter(has_text=target_title).first.bounding_box()["y"]
    scroll_after = page.evaluate("window.scrollY")
    assert abs(top_after - top_before) <= 2, (top_before, top_after)
    assert scroll_after > scroll_before
    ok("new stories appeared on top while the reading position stayed exactly where it was")
    t = titles(page)
    assert len(t) == len(set(t)) == 42
    ok("nothing was replaced or duplicated: 40 old + 2 new")

    # fade-in is really animated (opacity passes through values below 1)
    add_article("bbc-world", "E2E fade story", minutes_ago=0)
    page.evaluate("window.scrollTo(0, 0)")
    low = page.evaluate("""async () => {
        document.querySelector('[data-test=refresh]').click()
        let min = 1; const t0 = performance.now()
        while (performance.now() - t0 < 3000) {
          const li = document.querySelector('[data-test=news-card]')
          if (li && li.querySelector('.headline').textContent === 'E2E fade story') {
            min = Math.min(min, parseFloat(getComputedStyle(li).opacity))
            if (min < 1 && getComputedStyle(li).opacity === '1') break
          }
          await new Promise((r) => requestAnimationFrame(r))
        }
        return min
    }""")
    assert 0 <= low < 1, low
    ok(f"new cards fade in (opacity started at {low:.2f})")

    # a story that is new AND would only be reached on a later page is shown once, not twice
    add_article("bbc-world", "E2E ancient new story", minutes_ago=60 * 24 * 300)
    expect(cards(page).filter(has_text="E2E ancient new story")).to_have_count(1, timeout=6000)
    load_everything(page)
    t = titles(page)
    assert t.count("E2E ancient new story") == 1 and len(t) == len(set(t))
    ok("a story seen through the refresh is not repeated when paging reaches it")

    # ---- refresh error keeps the list and recovers ----
    n = cards(page).count()
    page.route("**/api/news/updates*", lambda route: route.abort())
    expect(page.locator("[data-test=refresh-failed]")).to_be_visible(timeout=6000)
    assert cards(page).count() == n
    add_article("bbc-world", "E2E after outage", minutes_ago=0)
    page.unroute("**/api/news/updates*")
    expect(cards(page).first.locator(".headline")).to_have_text("E2E after outage", timeout=6000)
    expect(page.locator("[data-test=refresh-failed]")).to_have_count(0)
    ok("a failed refresh keeps the list, shows a notice, and the next attempt picks up what was missed")

    # ---- "Show more" error keeps the list and can be retried ----
    page.reload()
    expect(cards(page)).to_have_count(20)
    page.route("**/api/news?*cursor=*", lambda route: route.abort())
    page.locator("[data-test=show-more]").click()
    expect(page.locator("[data-test=more-failed]")).to_be_visible()
    assert cards(page).count() == 20
    page.unroute("**/api/news?*cursor=*")
    page.get_by_role("button", name="Try again").click()
    expect(cards(page)).to_have_count(40)
    ok("failed 'Show more' leaves the list intact and 'Try again' loads the page")

    # ---- topic filter survives refreshes ----
    page.get_by_role("button", name="Technology", exact=True).first.click()
    expect(cards(page).first).to_be_visible()
    add_article("bbc-world", "E2E world story hidden by filter", minutes_ago=0)
    add_article("hn", "E2E tech story shown", minutes_ago=0)
    expect(cards(page).first.locator(".headline")).to_have_text("E2E tech story shown", timeout=6000)
    assert "E2E world story hidden by filter" not in titles(page)
    expect(page.get_by_role("button", name="Technology", exact=True).first).to_have_attribute("aria-pressed", "true")
    ok("refresh respects the selected topic filter and keeps it selected")

    # ---- personalisation still sorts the list ----
    page.get_by_role("button", name="All", exact=True).click()
    expect(cards(page)).to_have_count(20)
    card = cards(page).nth(5)
    name = card.locator(".headline").inner_text()
    card.get_by_role("button", name="Interesting").first.click()
    page.wait_for_timeout(1200)
    new_pos = titles(page).index(name) if name in titles(page) else -1
    assert 0 <= new_pos < 5, new_pos
    ok("marking a story 'Interesting' re-ranks the list (it moved up)")

    # ---- leaving the page stops the refresh ----
    log2 = watch_requests(page)
    page.get_by_role("button", name="Log out").click()
    page.wait_for_url("**/login")
    page.wait_for_timeout(3500)
    assert not [u for u in log2 if "/api/news" in u], [u for u in log2 if "/api/news" in u]
    ok("after leaving the page no more refresh requests are sent")

    browser.close()
    real = [e for e in errors if "Failed to load resource" not in e]
    assert not real, real
    ok("no JavaScript errors")
print(f"\n{len(steps)} checks passed")
