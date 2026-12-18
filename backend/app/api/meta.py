from fastapi import APIRouter

from ..services.catalog import SOURCES, TOPICS
from ..services.holidays_svc import supported_countries

router = APIRouter(tags=["meta"])


@router.get("/health")
def health():
    return {"status": "ok"}


@router.get("/meta/catalog")
def catalog():
    """Everything the registration form needs."""
    return {"topics": TOPICS, "sources": SOURCES, "countries": supported_countries()}
