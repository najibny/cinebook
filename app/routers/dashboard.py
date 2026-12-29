"""routers/dashboard.py — GET /api/dashboard (بيانات الصفحة الرئيسية المستقبلية)"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.routers.deps import get_db
from app.schemas.dashboard import DashboardRead
from app.services import stats_service

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("", response_model=DashboardRead)
def get_dashboard(db: Session = Depends(get_db)):
    data = stats_service.get_dashboard(db)
    # تحويل صريح: لا نترك FastAPI يحوّل الـ dataclass لأنه يحتوي كائنات قاعدة بيانات
    return DashboardRead.model_validate(data, from_attributes=True)
