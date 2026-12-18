from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .db import get_db
from .models import User
from .security import decode_token
from .services.age_gate import MIN_AGE, access_status

bearer = HTTPBearer(auto_error=False)


def current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    user_id = decode_token(creds.credentials) if creds else None
    user = db.get(User, user_id) if user_id else None
    if not user:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated")
    return user


def adult_user(user: User = Depends(current_user)) -> User:
    """Dependency for every route that returns news or entertainment. The frontend hides the sections, this enforces it."""
    status_ = access_status(user.birth_date)
    if status_ != "ok":
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail={"code": status_, "min_age": MIN_AGE})
    return user
