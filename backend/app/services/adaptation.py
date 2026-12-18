"""News personalisation.

Every user starts with weight 1.0 for each topic and source. Feedback moves the weights,
unused weights decay back to 1.0, and the article score multiplies the pieces together.
"""
from datetime import datetime, timezone

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..models import AdaptationEvent, HiddenArticle, User, Weight, utcnow

PARAMS = {
    "initial_weight": 1.0,
    "min_weight": 0.2,
    "max_weight": 3.0,
    "decay_per_day": 0.97,           # distance from 1.0 shrinks by 3% per day
    "freshness_half_life_hours": 24,  # an article loses half of its score every 24h
    "language_mismatch_factor": 0.7,  # profile signal: sources in another language than the UI language
    "deltas": {
        "click": {"topic": 0.10, "source": 0.05},
        "interesting": {"topic": 0.30, "source": 0.15},
        "not_interesting": {"topic": -0.20, "source": -0.30},
    },
}


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _effective(row: Weight, now: datetime) -> float:
    days = max((now - _aware(row.updated_at)).total_seconds() / 86400, 0)
    base = PARAMS["initial_weight"]
    return base + (row.value - base) * PARAMS["decay_per_day"] ** days


def load_weights(db: Session, user: User, now: datetime | None = None) -> dict[str, dict[str, float]]:
    """Weights as of `now` (decay is applied up to that moment). A pagination cursor pins `now` so a list stays consistent."""
    now = now or utcnow()
    out: dict[str, dict[str, float]] = {"topic": {}, "source": {}}
    for row in db.scalars(select(Weight).where(Weight.user_id == user.id)):
        out[row.kind][row.key] = _effective(row, now)
    return out


def weight_of(weights: dict[str, dict[str, float]], kind: str, key: str) -> float:
    return weights[kind].get(key, PARAMS["initial_weight"])


def freshness(published: datetime, now: datetime | None = None) -> float:
    now = now or utcnow()
    hours = max((now - _aware(published)).total_seconds() / 3600, 0)
    return 0.5 ** (hours / PARAMS["freshness_half_life_hours"])


def apply_feedback(db: Session, user: User, *, action: str, article_id: str, title: str, topic: str, source_id: str) -> dict:
    now = utcnow()
    current = load_weights(db, user)
    applied: dict[str, float] = {}
    for kind, key in (("topic", topic), ("source", source_id)):
        old = weight_of(current, kind, key)
        new = min(max(old + PARAMS["deltas"][action][kind], PARAMS["min_weight"]), PARAMS["max_weight"])
        applied[kind] = round(new - old, 3)
        row = db.scalar(select(Weight).where(Weight.user_id == user.id, Weight.kind == kind, Weight.key == key))
        if row:
            row.value, row.updated_at = new, now
        else:
            db.add(Weight(user_id=user.id, kind=kind, key=key, value=new, updated_at=now))
    if action == "not_interesting" and not db.scalar(select(HiddenArticle).where(HiddenArticle.user_id == user.id, HiddenArticle.article_id == article_id)):
        db.add(HiddenArticle(user_id=user.id, article_id=article_id))
    db.add(AdaptationEvent(user_id=user.id, action=action, article_id=article_id, title=title[:300], topic=topic, source_key=source_id, deltas=applied, created_at=now))
    db.commit()
    return applied


def reset(db: Session, user: User) -> None:
    for model in (Weight, AdaptationEvent, HiddenArticle):
        db.execute(delete(model).where(model.user_id == user.id))
    db.commit()
