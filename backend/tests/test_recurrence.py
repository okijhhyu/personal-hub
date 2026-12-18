from datetime import date

from app.models import Event, EventException
from app.services import recurrence
from app.services.zodiac import age_on, zodiac_of


def ev(**kw):
    base = dict(id=1, title="x", start_date=date(2026, 1, 5), freq="none", interval=1, byweekday=None, until=None, count=None)
    base.update(kw)
    e = Event(**base)
    e.exceptions = []
    return e


def test_single():
    e = ev()
    assert recurrence.occurrences(e, date(2026, 1, 1), date(2026, 1, 31)) == [date(2026, 1, 5)]
    assert recurrence.occurrences(e, date(2026, 2, 1), date(2026, 2, 28)) == []


def test_weekly_with_weekdays_and_interval():
    e = ev(freq="weekly", interval=2, byweekday=[0, 2])  # Mon+Wed every 2nd week, starting Mon 5 Jan
    got = recurrence.occurrences(e, date(2026, 1, 1), date(2026, 1, 31))
    assert got == [date(2026, 1, 5), date(2026, 1, 7), date(2026, 1, 19), date(2026, 1, 21)]


def test_count_and_until():
    assert len(recurrence.occurrences(ev(freq="daily", count=3), date(2026, 1, 1), date(2026, 12, 31))) == 3
    got = recurrence.occurrences(ev(freq="daily", until=date(2026, 1, 7)), date(2026, 1, 1), date(2026, 12, 31))
    assert got[-1] == date(2026, 1, 7) and len(got) == 3


def test_window_after_start_still_counts_from_start():
    e = ev(freq="daily", count=5)  # 5..9 Jan
    assert recurrence.occurrences(e, date(2026, 1, 8), date(2026, 1, 31)) == [date(2026, 1, 8), date(2026, 1, 9)]


def test_exception_removes_one_date():
    e = ev(freq="daily", count=3)
    e.exceptions.append(EventException(day=date(2026, 1, 6)))
    assert recurrence.occurrences(e, date(2026, 1, 1), date(2026, 1, 31)) == [date(2026, 1, 5), date(2026, 1, 7)]


def test_cut_series_clears_count_and_later_exceptions():
    e = ev(freq="daily", count=10)
    e.exceptions += [EventException(day=date(2026, 1, 6)), EventException(day=date(2026, 1, 9))]
    assert recurrence.cut_series_from(e, date(2026, 1, 8)) is False
    assert e.until == date(2026, 1, 7) and e.count is None
    assert [x.day for x in e.exceptions] == [date(2026, 1, 6)]
    assert recurrence.occurrences(e, date(2026, 1, 1), date(2026, 12, 31)) == [date(2026, 1, 5), date(2026, 1, 7)]


def test_cut_from_first_day_means_delete_all():
    assert recurrence.cut_series_from(ev(freq="daily"), date(2026, 1, 5)) is True


def test_zodiac_and_age():
    assert zodiac_of(date(1995, 3, 25)) == "aries"
    assert zodiac_of(date(2000, 1, 19)) == "capricorn" and zodiac_of(date(2000, 1, 20)) == "aquarius"
    assert zodiac_of(date(2000, 12, 31)) == "capricorn" and zodiac_of(date(2000, 12, 21)) == "sagittarius"
    assert age_on(date(2000, 6, 15), date(2026, 6, 14)) == 25
    assert age_on(date(2000, 6, 15), date(2026, 6, 15)) == 26
