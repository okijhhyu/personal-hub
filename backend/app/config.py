"""Application settings. Environment variables win; a `.env` file fills in whatever is not set."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv() -> None:
    """Tiny .env reader (KEY=VALUE, # comments, optional quotes, CRLF). Looks in backend/ and in the project root."""
    for path in (BASE_DIR / ".env", BASE_DIR.parent / ".env"):
        if not path.is_file():
            continue
        for raw in path.read_text(encoding="utf-8-sig").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            value = value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1]
            os.environ.setdefault(key.strip(), value)


_load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR / 'data' / 'app.db'}")
SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-secret-change-me-in-production-0123456789")
TOKEN_TTL_DAYS = int(os.getenv("TOKEN_TTL_DAYS", "7"))

# NEWS_OFFLINE=1 -> never touch the network, serve bundled sample articles (always labelled DEMO).
NEWS_OFFLINE = os.getenv("NEWS_OFFLINE", "0") == "1"
# The feed refreshes every 5 minutes, so source data must not be cached longer than that.
NEWS_CACHE_SECONDS = min(int(os.getenv("NEWS_CACHE_SECONDS", "240")), 270)
NEWS_HTTP_TIMEOUT = float(os.getenv("NEWS_HTTP_TIMEOUT", "8"))

CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",") if o.strip()]
SAMPLE_DIR = BASE_DIR / "sample_data"

# Optional proxy for outgoing news requests, e.g. http://127.0.0.1:7890 or socks5://127.0.0.1:1080.
NEWS_PROXY = os.getenv("NEWS_PROXY") or None
