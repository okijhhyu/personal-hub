"""Age gate for news and entertainment. One place decides, every route and the profile use it."""
from datetime import date

from .zodiac import age_on

MIN_AGE = 12


def access_status(birth: date | None, today: date | None = None) -> str:
    """'ok' | 'age_restricted' | 'birth_date_required'.

    Age comes from the full birth date (month and day count), so someone who turns 12 tomorrow is still 11 today.
    A missing, future or implausible birth date gives no access until it is corrected.
    """
    today = today or date.today()
    if birth is None or birth > today or birth.year < 1900:
        return "birth_date_required"
    return "ok" if age_on(birth, today) >= MIN_AGE else "age_restricted"
