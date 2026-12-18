import json
from datetime import date

from ..config import SAMPLE_DIR


def daily(day: date, language: str) -> dict:
    data = json.loads((SAMPLE_DIR / "fun.json").read_text(encoding="utf-8"))
    pool = data.get(language) or data["en"]
    return {
        "fact": pool["facts"][day.toordinal() % len(pool["facts"])],
        "tip": pool["tips"][(day.toordinal() * 7) % len(pool["tips"])],
    }
