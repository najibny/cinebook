"""deps.py — الاعتماديات المشتركة للـ routers (جلسة قاعدة البيانات لكل طلب)."""

from typing import Iterator

from fastapi import Request
from sqlalchemy.orm import Session


def get_db(request: Request) -> Iterator[Session]:
    """
    يفتح جلسة قاعدة بيانات لكل طلب ويغلقها بعد انتهائه.
    مصنع الجلسات محفوظ في app.state (يُنشأ في create_app) فيمكن للاختبارات
    تشغيل تطبيق كامل على قاعدة بيانات مؤقتة.
    """
    session = request.app.state.session_factory()
    try:
        yield session
    finally:
        session.close()
