"""Archive of fetched articles and cursor-based paging through them in personalised order.

Ranking. The visible score is  topic_weight x source_weight x language_factor x 0.5^(age/24h).
Taking the logarithm gives a sort key that does not depend on "now":

    key = ln(topic_weight x source_weight x language_factor) + ln(2) x published_hours / 24

so the order of articles does not change just because time passes, and a cursor (key, id) stays valid between requests.
Every source has one constant offset (its weights), which lets the database walk each source newest-first and the
pages merge the sources (k-way merge). No fetched article is ever left out because of a global limit.
"""
import base64
import json
import math
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import exists, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..config import NEWS_OFFLINE
from ..models import Article, HiddenArticle, SourceState, TelegramChannel, User
from . import adaptation
from .catalog import SOURCES
from .news_fetcher import fetch_all, fetch_telegram_page, new_client

LN2 = math.log(2)
HALF = adaptation.PARAMS["freshness_half_life_hours"]
MARGIN = 10          # rows fetched beyond the page, to absorb ties at the cursor boundary
MAX_EXTEND = 6       # archive pages read from Telegram per source per request


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def naive(dt: datetime) -> datetime:
    return dt.astimezone(timezone.utc).replace(tzinfo=None) if dt.tzinfo else dt


def aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def epoch_hours(dt: datetime) -> float:
    return aware(dt).timestamp() / 3600


@dataclass
class Ctx:
    """One source as one user sees it: its topic, language and the user's current weights."""
    id: str
    name: str
    topic: str
    url: str | None
    lang: str | None
    tw: float
    sw: float
    lf: float

    @property
    def is_tg(self) -> bool:
        return self.id.startswith("tg:")

    @property
    def offset(self) -> float:
        return math.log(self.tw * self.sw * self.lf)

    def key(self, published: datetime) -> float:
        return self.offset + LN2 * epoch_hours(published) / HALF


@dataclass
class Cursor:
    key: float
    id: str
    as_of: datetime

    def encode(self) -> str:
        raw = json.dumps({"k": self.key, "i": self.id, "a": aware(self.as_of).timestamp()}).encode()
        return base64.urlsafe_b64encode(raw).decode().rstrip("=")

    @staticmethod
    def decode(text: str) -> "Cursor":
        try:
            data = json.loads(base64.urlsafe_b64decode(text + "=" * (-len(text) % 4)))
            return Cursor(float(data["k"]), str(data["i"]), datetime.fromtimestamp(float(data["a"]), timezone.utc))
        except (ValueError, KeyError, TypeError, OverflowError, OSError) as exc:
            raise ValueError("invalid cursor") from exc


def build_contexts(db: Session, user: User, topic: str | None, as_of: datetime) -> list[Ctx]:
    weights = adaptation.load_weights(db, user, now=as_of)
    w = adaptation.weight_of
    mismatch = adaptation.PARAMS["language_mismatch_factor"]
    ctxs = []
    for s in SOURCES:
        if s["id"] in user.source_ids and s["topic"] in user.topics and (not topic or s["topic"] == topic):
            lf = 1.0 if s["lang"] == user.language else mismatch
            ctxs.append(Ctx(s["id"], s["name"], s["topic"], s["url"], s["lang"], w(weights, "topic", s["topic"]), w(weights, "source", s["id"]), lf))
    for c in db.scalars(select(TelegramChannel).where(TelegramChannel.user_id == user.id).order_by(TelegramChannel.id)):
        sid = f"tg:{c.username}"
        if c.topic in user.topics and (not topic or c.topic == topic):
            ctxs.append(Ctx(sid, f"@{c.username}", c.topic, None, None, w(weights, "topic", c.topic), w(weights, "source", sid), 1.0))
    return ctxs


# ---------------------------------------------------------------- archive writes
def store_items(db: Session, items: list[dict], demo: bool, backfill: bool = False) -> int:
    """Save articles that are not in the archive yet. The id is the canonical URL, so the same story never appears twice.

    `backfill` is for old posts read from deep in a channel's history: their created_at is their publication date, so they
    can never be mistaken for a news item that has just appeared (see `updates`).
    """
    if not items:
        return 0
    ids = list({i["id"] for i in items})
    existing: set[str] = set()
    for k in range(0, len(ids), 500):
        existing |= set(db.scalars(select(Article.id).where(Article.id.in_(ids[k:k + 500]))))
    now = naive(now_utc())
    rows, seen = [], set()
    for i in items:
        if i["id"] in existing or i["id"] in seen:
            continue
        seen.add(i["id"])
        rows.append(Article(id=i["id"], source_id=i["source_id"], title=i["title"][:300], url=i["url"][:1000], summary=i["summary"][:500],
                            published=naive(i["published"]), ext_id=i.get("ext_id"), demo=demo,
                            created_at=min(naive(i["published"]), now) if backfill else now))
    db.add_all(rows)
    try:
        db.commit()
    except IntegrityError:  # another request stored the same article between our check and the insert
        db.rollback()
        for r in rows:
            try:
                db.add(r)
                db.commit()
            except IntegrityError:
                db.rollback()
    return len(rows)


def _note_oldest(db: Session, source_id: str, numbers: list[int]) -> None:
    state = db.get(SourceState, source_id) or SourceState(source_id=source_id, oldest_ext_id=None, exhausted=False)
    low = min(numbers)
    if state.oldest_ext_id is None or low < state.oldest_ext_id:
        state.oldest_ext_id = low
    if low <= 1:
        state.exhausted = True
    db.add(state)
    db.commit()


async def sync_latest(db: Session, ctxs: list[Ctx]) -> tuple[list[str], list[str]]:
    """Fetch the newest articles of every source into the archive. Returns (errors, demo source ids)."""
    sources = [{"id": c.id, "name": c.name, "url": c.url} for c in ctxs]
    fetched = await fetch_all(sources)
    store_items(db, fetched["items"], NEWS_OFFLINE)
    for sid, numbers in fetched["tg_numbers"].items():
        _note_oldest(db, sid, numbers)
    return fetched["errors"], fetched["sample_sources"]


async def extend_channel(db: Session, client, source_id: str, errors: list[str]) -> bool:
    """Read one older page of a Telegram channel into the archive. False when there is nothing older or it failed."""
    state = db.get(SourceState, source_id)
    if NEWS_OFFLINE or state is None or state.exhausted or state.oldest_ext_id is None:
        return False
    try:
        items, numbers = await fetch_telegram_page(client, source_id[3:], before=state.oldest_ext_id)
    except Exception as exc:
        errors.append(f"@{source_id[3:]}: {type(exc).__name__}")
        return False
    if not numbers or min(numbers) >= state.oldest_ext_id:
        state.exhausted = True
        db.commit()
        return False
    store_items(db, items, False, backfill=True)
    state.oldest_ext_id = min(numbers)
    if state.oldest_ext_id <= 1:
        state.exhausted = True
    db.commit()
    return True


# ---------------------------------------------------------------- reading
def _not_hidden(user: User):
    return ~exists().where(HiddenArticle.user_id == user.id, HiddenArticle.article_id == Article.id)


def query_rows(db: Session, user: User, ctx: Ctx, cursor: Cursor | None, want: int) -> list[Article]:
    q = select(Article).where(Article.source_id == ctx.id, Article.demo == NEWS_OFFLINE, _not_hidden(user))
    if cursor:
        limit_hours = (cursor.key - ctx.offset) * HALF / LN2  # only articles published at or before this can rank below the cursor
        if limit_hours < 0:
            return []
        try:
            q = q.where(Article.published <= naive(datetime.fromtimestamp(limit_hours * 3600 + 1, timezone.utc)))
        except (OverflowError, OSError, ValueError):
            pass  # absurdly large bound: no restriction
    rows = db.scalars(q.order_by(Article.published.desc(), Article.id.desc()).limit(want)).all()
    if cursor:
        rows = [r for r in rows if (ctx.key(r.published), r.id) < (cursor.key, cursor.id)]
    return rows


def to_out(row: Article, ctx: Ctx, as_of: datetime) -> dict:
    fresh = adaptation.freshness(row.published, as_of)
    return {
        "id": row.id, "title": row.title, "url": row.url, "summary": row.summary, "published": aware(row.published),
        "source_id": ctx.id, "source_name": ctx.name, "topic": ctx.topic, "demo": row.demo,
        "score": round(ctx.tw * ctx.sw * ctx.lf * fresh, 6), "topic_weight": round(ctx.tw, 3), "source_weight": round(ctx.sw, 3),
        "freshness": round(fresh, 4), "language_factor": ctx.lf,
    }


async def page(db: Session, user: User, ctxs: list[Ctx], limit: int, cursor: Cursor | None, as_of: datetime, errors: list[str]) -> tuple[list[dict], bool, str | None]:
    """One page in personalised order. Returns (items, has_more, next_cursor)."""
    need = limit + 1
    want = need + (MARGIN if cursor else 0)
    cands: list[tuple[float, str, Article, Ctx]] = []
    failed_before = len(errors)
    async with new_client() as client:
        for ctx in ctxs:
            for _ in range(MAX_EXTEND):
                rows = query_rows(db, user, ctx, cursor, want)
                if len(rows) >= want or not ctx.is_tg or not await extend_channel(db, client, ctx.id, errors):
                    break
            cands += [(ctx.key(r.published), r.id, r, ctx) for r in rows]
    cands.sort(key=lambda c: (c[0], c[1]), reverse=True)
    chosen = cands[:limit]
    has_more = len(cands) > limit or len(errors) > failed_before  # a failed archive read can be retried with "Show more"
    if chosen:
        last = chosen[-1]
        nxt = Cursor(last[0], last[1], as_of).encode()
    else:
        nxt = None
    return [to_out(r, ctx, as_of) for _, _, r, ctx in chosen], has_more, nxt


def updates(db: Session, user: User, ctxs: list[Ctx], since: datetime, as_of: datetime, limit: int = 300) -> list[dict]:
    """Articles that appeared in the sources after `since`, whatever their rank, in personalised order.

    "Appeared" means first stored after `since` (created_at). Backfilled history has created_at = publication date and
    the first page reports a server_time taken after its own refresh, so neither shows up here as news.
    """
    by_id = {c.id: c for c in ctxs}
    if not by_id:
        return []
    q = (select(Article).where(Article.source_id.in_(list(by_id)), Article.demo == NEWS_OFFLINE, Article.created_at >= naive(since), _not_hidden(user))
         .order_by(Article.created_at.desc()).limit(limit))
    rows = db.scalars(q).all()
    rows.sort(key=lambda r: (by_id[r.source_id].key(r.published), r.id), reverse=True)
    return [to_out(r, by_id[r.source_id], as_of) for r in rows]
