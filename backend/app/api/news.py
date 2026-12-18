from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import adult_user
from ..models import TelegramChannel, User
from ..schemas import FeedbackIn, NewsOut, TelegramIn, TelegramOut
from ..services import adaptation, news_store
from ..services.news_store import Cursor

router = APIRouter(tags=["news"])
MAX_CHANNELS = 10
PAGE_SIZE_MAX = 50  # size of ONE page. There is no limit on how many pages can be read.


@router.get("/news", response_model=NewsOut)
async def get_news(
    topic: str | None = Query(default=None),
    limit: int = Query(20, ge=1, le=PAGE_SIZE_MAX),
    cursor: str | None = Query(default=None, description="next_cursor of the previous page"),
    user: User = Depends(adult_user),
    db: Session = Depends(get_db),
):
    """A page of news in personalised order. Without `cursor` it is the first page and the sources are refreshed first."""
    server_time = news_store.now_utc()
    try:
        cur = Cursor.decode(cursor) if cursor else None
    except ValueError:
        raise HTTPException(400, "Invalid cursor")
    as_of = cur.as_of if cur else server_time  # the whole list is scored at one moment, so pages never overlap or skip
    ctxs = news_store.build_contexts(db, user, topic, as_of)
    errors: list[str] = []
    demo: list[str] = []
    if not cur:
        errors, demo = await news_store.sync_latest(db, ctxs)
        server_time = news_store.now_utc()  # after the refresh: what it just stored is part of this list, not an "update"
    items, has_more, next_cursor = await news_store.page(db, user, ctxs, limit, cur, as_of, errors)
    return NewsOut(items=items, errors=errors, sample_sources=demo, next_cursor=next_cursor or cursor, has_more=has_more, server_time=server_time)


@router.get("/news/updates", response_model=NewsOut)
async def news_updates(
    since: datetime = Query(description="server_time of the previous response"),
    topic: str | None = Query(default=None),
    user: User = Depends(adult_user),
    db: Session = Depends(get_db),
):
    """Refresh the sources and return only what is new since `since`. The client puts these on top of its list."""
    server_time = news_store.now_utc()  # taken before the refresh: anything stored meanwhile is returned again next time and de-duplicated
    ctxs = news_store.build_contexts(db, user, topic, server_time)
    errors, demo = await news_store.sync_latest(db, ctxs)
    items = news_store.updates(db, user, ctxs, since, server_time)
    return NewsOut(items=items, errors=errors, sample_sources=demo, server_time=server_time)


@router.post("/news/feedback")
def feedback(body: FeedbackIn, user: User = Depends(adult_user), db: Session = Depends(get_db)):
    applied = adaptation.apply_feedback(
        db, user, action=body.action, article_id=body.article_id, title=body.title, topic=body.topic, source_id=body.source_id,
    )
    return {"applied": applied}


@router.get("/telegram", response_model=list[TelegramOut])
def list_channels(user: User = Depends(adult_user), db: Session = Depends(get_db)):
    return db.scalars(select(TelegramChannel).where(TelegramChannel.user_id == user.id).order_by(TelegramChannel.id)).all()


@router.post("/telegram", response_model=TelegramOut, status_code=201)
def add_channel(body: TelegramIn, user: User = Depends(adult_user), db: Session = Depends(get_db)):
    existing = db.scalars(select(TelegramChannel).where(TelegramChannel.user_id == user.id)).all()
    if len(existing) >= MAX_CHANNELS:
        raise HTTPException(422, f"At most {MAX_CHANNELS} channels")
    if any(c.username.lower() == body.username.lower() for c in existing):
        raise HTTPException(409, "Channel already added")
    channel = TelegramChannel(user_id=user.id, username=body.username, topic=body.topic)
    db.add(channel)
    db.commit()
    return channel


@router.delete("/telegram/{channel_id}", status_code=204)
def delete_channel(channel_id: int, user: User = Depends(adult_user), db: Session = Depends(get_db)):
    channel = db.get(TelegramChannel, channel_id)
    if not channel or channel.user_id != user.id:
        raise HTTPException(404, "Channel not found")
    db.delete(channel)
    db.commit()
