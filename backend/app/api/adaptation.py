from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import adult_user
from ..models import AdaptationEvent, HiddenArticle, TelegramChannel, User
from ..services import adaptation
from ..services.catalog import SOURCE_BY_ID

router = APIRouter(tags=["adaptation"], prefix="/adaptation")


@router.get("")
def state(user: User = Depends(adult_user), db: Session = Depends(get_db)):
    weights = adaptation.load_weights(db, user)
    initial = adaptation.PARAMS["initial_weight"]
    channels = db.scalars(select(TelegramChannel).where(TelegramChannel.user_id == user.id)).all()

    def source_name(key: str) -> str:
        return SOURCE_BY_ID[key]["name"] if key in SOURCE_BY_ID else f"@{key[3:]}"

    source_keys = list(user.source_ids) + [f"tg:{c.username}" for c in channels]
    events = db.scalars(
        select(AdaptationEvent).where(AdaptationEvent.user_id == user.id).order_by(AdaptationEvent.id.desc()).limit(15)
    ).all()
    hidden = len(db.scalars(select(HiddenArticle).where(HiddenArticle.user_id == user.id)).all())
    return {
        "params": adaptation.PARAMS,
        "topics": [{"key": t, "weight": round(adaptation.weight_of(weights, "topic", t), 3), "initial": initial} for t in user.topics],
        "sources": [{"key": k, "name": source_name(k), "weight": round(adaptation.weight_of(weights, "source", k), 3), "initial": initial} for k in source_keys],
        "events": [
            {"id": e.id, "action": e.action, "title": e.title, "topic": e.topic, "source": source_name(e.source_key),
             "deltas": e.deltas, "created_at": e.created_at}
            for e in events
        ],
        "hidden_count": hidden,
    }


@router.post("/reset", status_code=204)
def reset(user: User = Depends(adult_user), db: Session = Depends(get_db)):
    adaptation.reset(db, user)
