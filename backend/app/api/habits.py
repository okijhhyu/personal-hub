from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import current_user
from ..models import Habit, HabitLog, User
from ..schemas import HabitIn, HabitOut, ToggleIn

router = APIRouter(tags=["habits"], prefix="/habits")


def _out(habit: Habit) -> HabitOut:
    done = {log.day for log in habit.logs}
    today = date.today()
    cursor = today if today in done else today - timedelta(days=1)  # an unfinished today does not break the streak
    streak = 0
    while cursor in done:
        streak += 1
        cursor -= timedelta(days=1)
    recent = sorted(d for d in done if d >= today - timedelta(days=119))
    return HabitOut(id=habit.id, name=habit.name, color=habit.color, streak=streak, total_done=len(done), done_dates=recent)


def _own(db: Session, user: User, habit_id: int) -> Habit:
    habit = db.get(Habit, habit_id)
    if not habit or habit.user_id != user.id:
        raise HTTPException(404, "Habit not found")
    return habit


@router.get("", response_model=list[HabitOut])
def list_habits(user: User = Depends(current_user), db: Session = Depends(get_db)):
    habits = db.query(Habit).filter(Habit.user_id == user.id).order_by(Habit.id).all()
    return [_out(h) for h in habits]


@router.post("", response_model=HabitOut, status_code=201)
def create_habit(body: HabitIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    habit = Habit(user_id=user.id, name=body.name.strip(), color=body.color)
    db.add(habit)
    db.commit()
    return _out(habit)


@router.post("/{habit_id}/toggle", response_model=HabitOut)
def toggle(habit_id: int, body: ToggleIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    habit = _own(db, user, habit_id)
    day = body.day or date.today()
    if day > date.today():
        raise HTTPException(422, "Cannot mark a future day")
    existing = next((log for log in habit.logs if log.day == day), None)
    if existing:
        habit.logs.remove(existing)
    else:
        habit.logs.append(HabitLog(day=day))
    db.commit()
    return _out(habit)


@router.delete("/{habit_id}", status_code=204)
def delete_habit(habit_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.delete(_own(db, user, habit_id))
    db.commit()
