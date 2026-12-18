from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import current_user
from ..models import User
from ..schemas import LoginIn, ProfileUpdate, RegisterIn, TokenOut, UserOut
from ..security import create_token, hash_password, verify_password
from ..services.age_gate import MIN_AGE, access_status
from ..services.catalog import SOURCES, TOPICS
from ..services.holidays_svc import supported_countries

router = APIRouter(tags=["auth"])


@router.post("/auth/register", response_model=TokenOut, status_code=201)
def register(body: RegisterIn, db: Session = Depends(get_db)):
    if body.country not in supported_countries():
        raise HTTPException(422, "Unsupported country")
    if db.scalar(select(User).where(User.email == body.email.lower())):
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")
    user = User(
        email=body.email.lower(), password_hash=hash_password(body.password), name=body.name,
        birth_date=body.birth_date, country=body.country, language=body.language,
        topics=list(body.topics), source_ids=list(body.source_ids),
    )
    db.add(user)
    db.commit()
    return TokenOut(access_token=create_token(user.id), user=UserOut.model_validate(user))


@router.post("/auth/login", response_model=TokenOut)
def login(body: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong email or password")
    return TokenOut(access_token=create_token(user.id), user=UserOut.model_validate(user))


@router.get("/profile", response_model=UserOut)
def get_profile(user: User = Depends(current_user)):
    return user


@router.patch("/profile", response_model=UserOut)
def update_profile(body: ProfileUpdate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    data = body.model_dump(exclude_unset=True)
    if "country" in data and data["country"] is not None:
        data["country"] = data["country"].upper()
        if data["country"] not in supported_countries():
            raise HTTPException(422, "Unsupported country")
    status_ = access_status(data.get("birth_date") or user.birth_date)  # the date being saved decides, so changing it recalculates access
    if status_ != "ok" and (data.get("topics") is not None or data.get("source_ids") is not None):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail={"code": status_, "min_age": MIN_AGE})
    for key, value in data.items():
        if value is not None:
            setattr(user, key, list(value) if isinstance(value, list) else value)
    if status_ == "ok" and not user.topics:  # just became eligible and never chose interests: start with everything, editable
        user.topics = list(TOPICS)
        user.source_ids = [s["id"] for s in SOURCES]
    db.commit()
    return user
