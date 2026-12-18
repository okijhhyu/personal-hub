import secrets
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import adult_user
from ..models import DiceRoll, TarotDraw, User
from ..schemas import DiceIn, TarotDrawIn
from ..services import fun, horoscope, tarot
from ..services.zodiac import zodiac_of

router = APIRouter(tags=["entertainment"], prefix="/fun")
DISCLAIMER = {
    "en": "For entertainment only. Not advice and not a prediction.",
    "ru": "Только для развлечения. Не совет и не предсказание.",
}


@router.get("/daily")
def daily(user: User = Depends(adult_user)):
    return fun.daily(date.today(), user.language)


@router.get("/day")
def day_info(day: date = Query(alias="date"), user: User = Depends(adult_user)):
    """Horoscope and the daily mindset line ("установка") for the selected day. Entertainment only."""
    sign = zodiac_of(user.birth_date)
    return {
        "date": day,
        "disclaimer": DISCLAIMER[user.language],
        "horoscope": horoscope.horoscope(sign, day, user.language),
        "affirmation": horoscope.affirmation(sign, day, user.language),
    }


def _draw_out(draw: TarotDraw | None, language: str) -> dict | None:
    return None if draw is None else {"slot": draw.slot, **tarot.describe(draw.card_id, draw.reversed, language)}


@router.get("/tarot")
def tarot_state(day: date = Query(alias="date"), user: User = Depends(adult_user), db: Session = Depends(get_db)):
    """Face-down cards never reveal what is behind them. Only a stored draw is returned."""
    draw = db.scalar(select(TarotDraw).where(TarotDraw.user_id == user.id, TarotDraw.day == day))
    return {"date": day, "slots": tarot.SLOTS, "disclaimer": DISCLAIMER[user.language], "drawn": _draw_out(draw, user.language)}


@router.post("/tarot/draw")
def tarot_draw(body: TarotDrawIn, user: User = Depends(adult_user), db: Session = Depends(get_db)):
    """Rule: one card per day. A second request for the same day returns the stored card, it never re-draws."""
    existing = db.scalar(select(TarotDraw).where(TarotDraw.user_id == user.id, TarotDraw.day == body.day))
    if existing:
        return {"already_drawn": True, "drawn": _draw_out(existing, user.language)}
    card_id, reversed_ = tarot.layout(user.id, body.day)[body.slot]
    draw = TarotDraw(user_id=user.id, day=body.day, slot=body.slot, card_id=card_id, reversed=reversed_)
    db.add(draw)
    db.commit()
    return {"already_drawn": False, "drawn": _draw_out(draw, user.language)}


@router.post("/dice/roll")
def dice_roll(body: DiceIn, user: User = Depends(adult_user), db: Session = Depends(get_db)):
    """Rule: unlimited rolls, every roll is a fresh random result and is kept in the history."""
    roll = DiceRoll(user_id=user.id, sides=body.sides, result=secrets.randbelow(body.sides) + 1)
    db.add(roll)
    db.commit()
    return {"sides": roll.sides, "result": roll.result, "created_at": roll.created_at}


@router.get("/dice/history")
def dice_history(user: User = Depends(adult_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(DiceRoll).where(DiceRoll.user_id == user.id).order_by(DiceRoll.id.desc()).limit(10)).all()
    return [{"sides": r.sides, "result": r.result, "created_at": r.created_at} for r in rows]
