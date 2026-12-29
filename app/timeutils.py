"""
timeutils.py — التعامل مع الوقت في مكان واحد.

القرار الهندسي: نخزّن كل التواريخ "محلية بدون معلومات منطقة زمنية" (naive local time)
بحسب المنطقة الزمنية المضبوطة في config.py. سبب القرار: السينما موقع واحد بمنطقة زمنية
واحدة، وهذا يبسّط المقارنات (مثل: هل بدأ العرض؟ ما عروض اليوم؟) ويجعل الكود أسهل للشرح.
"""

from datetime import datetime
from functools import lru_cache
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.config import settings


@lru_cache(maxsize=1)
def app_timezone() -> ZoneInfo:
    try:
        return ZoneInfo(settings.timezone)
    except ZoneInfoNotFoundError as exc:  # يحدث على ويندوز إذا لم تُثبَّت حزمة tzdata
        raise RuntimeError(
            f"Time zone '{settings.timezone}' was not found. "
            "Run: pip install -r requirements.txt (it installs 'tzdata')."
        ) from exc


def now_local() -> datetime:
    """الوقت الحالي في منطقة التطبيق، بدون tzinfo وبدون أجزاء من الثانية."""
    return datetime.now(app_timezone()).replace(tzinfo=None, microsecond=0)


def to_local_naive(value: datetime) -> datetime:
    """
    يحوّل أي تاريخ قادم من العميل إلى وقت محلي بدون منطقة زمنية.
    - إذا كان بلا منطقة زمنية نعتبره محلياً أصلاً.
    - إذا كان فيه منطقة (مثل ...Z أو +03:00) نحوّله إلى منطقة التطبيق.
    """
    if value.tzinfo is None:
        return value
    return value.astimezone(app_timezone()).replace(tzinfo=None)
