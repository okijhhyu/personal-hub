import uuid
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import current_user
from ..models import Event, EventException, User
from ..schemas import (BirthdayOut, CalendarOut, ClearDaysIn, DeleteOut, EventCreate, EventOut, EventUpdate,
                       HolidayOut, OccurrenceOut)
from ..services import recurrence
from ..services.holidays_svc import holidays_between

router = APIRouter(tags=["calendar"])
MAX_RANGE_DAYS = 400


def _own_event(db: Session, user: User, event_id: int) -> Event:
    event = db.get(Event, event_id)
    if not event or event.user_id != user.id:
        raise HTTPException(404, "Event not found")
    return event


def _birthdays(user: User, start: date, end: date) -> list[BirthdayOut]:
    out = []
    for year in range(start.year, end.year + 1):
        try:
            day = user.birth_date.replace(year=year)
        except ValueError:  # Feb 29 in a non-leap year -> Feb 28
            day = date(year, 2, 28)
        if start <= day <= end and year >= user.birth_date.year:
            out.append(BirthdayOut(date=day, age=year - user.birth_date.year))
    return out


@router.get("/calendar", response_model=CalendarOut)
def get_calendar(
    start: date = Query(alias="from"),
    end: date = Query(alias="to"),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    if end < start or (end - start).days > MAX_RANGE_DAYS:
        raise HTTPException(422, f"Range must be 0..{MAX_RANGE_DAYS} days")
    events = db.scalars(select(Event).where(Event.user_id == user.id, Event.start_date <= end)).all()
    occ = []
    for ev in events:
        for day in recurrence.occurrences(ev, start, end):
            occ.append(OccurrenceOut(
                event_id=ev.id, date=day, title=ev.title, notes=ev.notes, color=ev.color, all_day=ev.all_day,
                start_time=ev.start_time, end_time=ev.end_time, recurring=recurrence.is_recurring(ev), group_id=ev.group_id,
            ))
    occ.sort(key=lambda o: (o.date, o.start_time or "", o.title.lower()))
    return CalendarOut(
        occurrences=occ,
        holidays=[HolidayOut(**h) for h in holidays_between(user.country, start, end, user.language)],
        birthdays=_birthdays(user, start, end),
    )


@router.post("/events", response_model=list[EventOut], status_code=201)
def create_events(body: EventCreate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    days = sorted(set(body.dates)) if body.dates else [body.start_date]
    group = str(uuid.uuid4()) if len(days) > 1 else None
    fields = body.model_dump(exclude={"dates", "start_date"})
    created = []
    for day in days:
        ev = Event(user_id=user.id, start_date=day, group_id=group, **fields)
        db.add(ev)
        created.append(ev)
    db.commit()
    return created


@router.get("/events/{event_id}", response_model=EventOut)
def get_event(event_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return _own_event(db, user, event_id)


@router.patch("/events/{event_id}", response_model=EventOut)
def update_event(event_id: int, body: EventUpdate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Edits the whole series."""
    ev = _own_event(db, user, event_id)
    data = body.model_dump(exclude_unset=True)
    for key, value in data.items():
        setattr(ev, key, value)
    if ev.count and ev.until:
        raise HTTPException(422, "Use either count or until")
    if ev.all_day:
        ev.start_time = ev.end_time = None
    db.commit()
    return ev


@router.delete("/events/{event_id}", response_model=DeleteOut)
def delete_event(
    event_id: int,
    mode: str = Query("all", pattern="^(this|this_and_following|all)$"),
    day: date | None = Query(default=None, alias="date"),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    """mode=this: remove one date; this_and_following: end the series before `date`; all: remove the series."""
    ev = _own_event(db, user, event_id)
    if mode == "all" or not recurrence.is_recurring(ev):
        db.delete(ev)
        db.commit()
        return DeleteOut(deleted="series")
    if day is None:
        raise HTTPException(422, "date is required for this mode")
    if day not in recurrence.occurrences(ev, day, day):
        raise HTTPException(404, "No occurrence on that date")
    if mode == "this":
        ev.exceptions.append(EventException(day=day))
        result = "occurrence"
    else:
        if recurrence.cut_series_from(ev, day):
            db.delete(ev)
        result = "following"
    db.commit()
    return DeleteOut(deleted=result)


@router.post("/calendar/clear-days")
def clear_days(body: ClearDaysIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Multi-select delete: remove every occurrence that falls on the chosen dates (series stay intact)."""
    lo, hi = min(body.dates), max(body.dates)
    chosen = set(body.dates)
    removed = 0
    for ev in db.scalars(select(Event).where(Event.user_id == user.id, Event.start_date <= hi)).all():
        for day in recurrence.occurrences(ev, lo, hi):
            if day not in chosen:
                continue
            removed += 1
            if recurrence.is_recurring(ev):
                ev.exceptions.append(EventException(day=day))
            else:
                db.delete(ev)
    db.commit()
    return {"removed": removed}
