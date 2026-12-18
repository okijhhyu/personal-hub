"""Fetching and parsing news: RSS feeds (feedparser) and public Telegram channels (t.me/s/<name>).

Nothing here caps how many entries a source may return. Whatever the feed or the channel page contains is kept;
`news_store` saves it in the archive and pages through it.
"""
import asyncio
import hashlib
import json
import re
import time
import zlib
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import feedparser
import httpx
from bs4 import BeautifulSoup

from ..config import NEWS_CACHE_SECONDS, NEWS_HTTP_TIMEOUT, NEWS_OFFLINE, NEWS_PROXY, SAMPLE_DIR

USER_AGENT = "PersonalHub/1.0 (+news reader prototype)"
CHANNEL_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]{4,31}$")
DEMO_PER_SOURCE = 40

_cache: dict[str, tuple[float, list[dict], list[int]]] = {}
_TRACKING = re.compile(r"^(utm_|fbclid$|gclid$|yclid$|ref$|ref_src$)", re.IGNORECASE)


def canonical_url(url: str) -> str:
    """Stable identity of an article: no fragment, no tracking parameters."""
    parts = urlsplit(url.strip())
    query = urlencode([(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if not _TRACKING.match(k)])
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path, query, ""))


def article_id(url: str) -> str:
    return hashlib.sha1(canonical_url(url).encode()).hexdigest()[:16]


def utc_naive(dt: datetime) -> datetime:
    """The database keeps naive UTC datetimes."""
    return dt.astimezone(timezone.utc).replace(tzinfo=None) if dt.tzinfo else dt


def _clean(html: str, limit: int = 240) -> str:
    text = BeautifulSoup(html or "", "html.parser").get_text(" ", strip=True)
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def parse_rss(content: bytes, source: dict) -> list[dict]:
    """Every entry of the feed. A feed only publishes its recent window, which is the real upper bound for RSS."""
    feed = feedparser.parse(content)
    items = []
    for entry in feed.entries:
        url = entry.get("link") or ""
        title = _clean(entry.get("title", ""), 300)
        if not url or not title:
            continue
        stamp = entry.get("published_parsed") or entry.get("updated_parsed")
        published = datetime(*stamp[:6]) if stamp else datetime.now(timezone.utc).replace(tzinfo=None)
        items.append({
            "id": article_id(url), "title": title, "url": canonical_url(url), "summary": _clean(entry.get("summary", ""), 500),
            "published": published, "source_id": source["id"], "ext_id": None,
        })
    return items


def parse_telegram_page(html: str, channel: str) -> tuple[list[dict], list[int]]:
    """Returns (articles, message numbers). Numbers include posts without text so paging can keep walking back."""
    soup = BeautifulSoup(html, "html.parser")
    items, numbers = [], []
    for msg in soup.select("div.tgme_widget_message"):
        link = msg.select_one("a.tgme_widget_message_date")
        href = link["href"] if link and link.has_attr("href") else ""
        ref = msg.get("data-post") or href
        m = re.search(r"/(\d+)(?:\?.*)?$", ref)
        number = int(m.group(1)) if m else None
        if number is not None:
            numbers.append(number)
        text_el = msg.select_one(".tgme_widget_message_text")
        if not text_el:
            continue  # photo/video/sticker without a caption: nothing to title or rank
        text = text_el.get_text(" ", strip=True)
        url = href or f"https://t.me/{channel}" + (f"/{number}" if number else "")
        stamp = msg.select_one("time")
        try:
            published = utc_naive(datetime.fromisoformat(stamp["datetime"])) if stamp and stamp.has_attr("datetime") else datetime.now(timezone.utc).replace(tzinfo=None)
        except ValueError:
            published = datetime.now(timezone.utc).replace(tzinfo=None)
        items.append({
            "id": article_id(url), "title": text if len(text) <= 140 else text[:139].rstrip() + "…", "url": canonical_url(url),
            "summary": _clean(text, 500), "published": published, "source_id": f"tg:{channel}", "ext_id": number,
        })
    return items, numbers


def parse_telegram(html: str, channel: str, topic: str = "") -> list[dict]:
    return parse_telegram_page(html, channel)[0]


def sample_items(source: dict) -> list[dict]:
    """Offline demo data, clearly labelled DEMO in the UI. Never used as a fallback for a failed real source."""
    data = json.loads((SAMPLE_DIR / "news_sample.json").read_text(encoding="utf-8"))
    base = data.get(source["id"], [])
    if not base:
        return []
    now = datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)
    items = []
    for i in range(DEMO_PER_SOURCE):
        raw = base[i % len(base)]
        url = f"https://example.com/sample/{source['id']}/{i}"
        items.append({
            "id": article_id(url), "title": f"{raw['title']} · demo {i + 1}", "url": url, "summary": raw["summary"],
            "published": now - timedelta(hours=raw["hours_ago"] + i * 2 + (zlib.crc32(source['id'].encode()) % 7)),
            "source_id": source["id"], "ext_id": None,
        })
    return items


def new_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=NEWS_HTTP_TIMEOUT, proxy=NEWS_PROXY)


async def _get(client: httpx.AsyncClient, url: str) -> httpx.Response:
    resp = await client.get(url, headers={"User-Agent": USER_AGENT}, follow_redirects=True)
    resp.raise_for_status()
    return resp


async def fetch_telegram_page(client: httpx.AsyncClient, channel: str, before: int | None = None) -> tuple[list[dict], list[int]]:
    """One page of a public channel. `before` walks back through the whole history, ~20 posts per page."""
    url = f"https://t.me/s/{channel}" + (f"?before={before}" if before else "")
    resp = await _get(client, url)
    return parse_telegram_page(resp.text, channel)


async def _load(client: httpx.AsyncClient, source: dict) -> tuple[list[dict], list[int], str | None, bool]:
    """Returns (items, telegram message numbers, error, is_demo). Demo data only with NEWS_OFFLINE=1."""
    is_tg = source["id"].startswith("tg:")
    if NEWS_OFFLINE:
        return ([], [], None, False) if is_tg else (sample_items(source), [], None, True)
    url = f"https://t.me/s/{source['id'][3:]}" if is_tg else source["url"]
    hit = _cache.get(url)
    if hit and time.monotonic() - hit[0] < NEWS_CACHE_SECONDS:
        return hit[1], hit[2], None, False
    try:
        if is_tg:
            items, numbers = await fetch_telegram_page(client, source["id"][3:])
            if not numbers:
                # the page loaded but has no posts: private channel, or the owner disabled the public preview
                return [], [], f"{source['name']}: no public posts (private channel or web preview disabled)", False
        else:
            items, numbers = parse_rss((await _get(client, url)).content, source), []
        _cache[url] = (time.monotonic(), items, numbers)
        return items, numbers, None, False
    except Exception as exc:  # network, HTTP status, parsing: degrade per source, never invent articles
        if hit:  # a stale copy is better than nothing
            return hit[1], hit[2], f"{source['name']}: {type(exc).__name__} (cached)", False
        return [], [], f"{source['name']}: {type(exc).__name__}", False


async def fetch_all(sources: list[dict]) -> dict:
    """sources: dicts with id, name and (for RSS) url. Returns items plus per-source problems."""
    async with new_client() as client:
        results = await asyncio.gather(*(_load(client, s) for s in sources))
    items, errors, demo_ids, tg_numbers = [], [], [], {}
    for source, (got, numbers, error, is_demo) in zip(sources, results):
        items.extend(got)
        if numbers:
            tg_numbers[source["id"]] = numbers
        if error:
            errors.append(error)
        if is_demo:
            demo_ids.append(source["id"])
    return {"items": items, "errors": errors, "sample_sources": demo_ids, "tg_numbers": tg_numbers}
