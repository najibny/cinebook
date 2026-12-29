"""health.py — فحص صحة التطبيق والاتصال بقاعدة البيانات."""

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import settings
from app.routers.deps import get_db

router = APIRouter(tags=["system"])


@router.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))  # يثبت أن الاتصال بقاعدة البيانات يعمل
    return {
        "status": "ok",
        "app": settings.app_name,
        "version": settings.app_version,
        "timezone": settings.timezone,
        "currency": settings.currency,
    }
