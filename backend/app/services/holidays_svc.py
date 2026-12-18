from datetime import date
from functools import lru_cache

import holidays as hol


@lru_cache(maxsize=1)
def supported_countries() -> list[str]:
    return sorted(hol.list_supported_countries(include_aliases=False).keys())


def _pick_language(country: str, language: str) -> str | None:
    """The UI language if the holidays library has it for this country, otherwise English, otherwise local names."""
    supported = getattr(getattr(hol, country, None), "supported_languages", ())
    for candidate in (language, "en_US"):
        if candidate in supported:
            return candidate
    return None


def holidays_between(country: str, start: date, end: date, language: str) -> list[dict]:
    years = range(start.year, end.year + 1)
    lang = _pick_language(country, language)
    table = hol.country_holidays(country, years=years, language=lang) if lang else hol.country_holidays(country, years=years)
    return [{"date": d, "name": n} for d, n in sorted(table.items()) if start <= d <= end]
