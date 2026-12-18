"""Expanding recurring events into concrete dates, and the three delete modes."""
from datetime import date, datetime, time, timedelta

from dateutil.rrule import DAILY, MONTHLY, WEEKLY, YEARLY, rrule

from ..models import Event

_FREQ = {"daily": DAILY, "weekly": WEEKLY, "monthly": MONTHLY, "yearly": YEARLY}


def occurrences(event: Event, start: date, end: date) -> list[date]:
    """Dates of `event` inside [start, end], with deleted occurrences removed."""
    removed = {e.day for e in event.exceptions}
    if event.freq == "none":
        days = [event.start_date] if start <= event.start_date <= end else []
    else:
        kwargs: dict = {
            "freq": _FREQ[event.freq],
            "interval": event.interval,
            "dtstart": datetime.combine(event.start_date, time.min),
        }
        if event.freq == "weekly" and event.byweekday:
            kwargs["byweekday"] = sorted(event.byweekday)
        if event.count:
            kwargs["count"] = event.count
        elif event.until:
            kwargs["until"] = datetime.combine(event.until, time.max)
        rule = rrule(**kwargs)
        days = [d.date() for d in rule.between(datetime.combine(start, time.min), datetime.combine(end, time.max), inc=True)]
    return [d for d in days if d not in removed]


def is_recurring(event: Event) -> bool:
    return event.freq != "none"


def cut_series_from(event: Event, day: date) -> bool:
    """'This and following': end the series the day before `day`.

    Returns True when nothing of the series is left and the event should be deleted.
    """
    if day <= event.start_date:
        return True
    event.until = day - timedelta(days=1)
    event.count = None  # count and until are mutually exclusive
    event.exceptions[:] = [e for e in event.exceptions if e.day < day]
    return False
