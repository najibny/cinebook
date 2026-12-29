"""
config.py — الإعدادات المركزية للتطبيق.

المسؤولية: مكان واحد فقط لكل الثوابت وقواعد العمل القابلة للضبط
(فاصل التنظيف، حد المقاعد، مهلة الإلغاء، العملة، المنطقة الزمنية، مسار قاعدة البيانات).
لو أردت تغيير قاعدة عمل لاحقاً تغيّرها هنا فقط ولا تبحث في بقية الملفات.

ما يمكن تغييره عبر متغيرات البيئة (اختياري):
    CINEBOOK_DB_PATH   مسار ملف SQLite    (الافتراضي: data/cinebook.db)
    CINEBOOK_TIMEZONE  المنطقة الزمنية     (الافتراضي: Europe/Amsterdam)
"""

import os
from dataclasses import dataclass, field
from pathlib import Path

# مجلد المشروع الرئيسي (الذي يحتوي app/ و tests/ و data/)
BASE_DIR = Path(__file__).resolve().parent.parent


def _default_db_path() -> Path:
    return Path(os.environ.get("CINEBOOK_DB_PATH", BASE_DIR / "data" / "cinebook.db"))


def _default_timezone() -> str:
    return os.environ.get("CINEBOOK_TIMEZONE", "Europe/Amsterdam")


@dataclass(frozen=True)
class Settings:
    app_name: str = "CineBook Studio"
    app_version: str = "1.0.0-phase2"

    # ---- قاعدة البيانات والملفات ----
    database_path: Path = field(default_factory=_default_db_path)
    static_dir: Path = BASE_DIR / "app" / "static"
    templates_dir: Path = BASE_DIR / "app" / "templates"   # قوالب Jinja2 (واجهة الويب)
    images_subdir: str = "images"  # صور الملصقات والخلفيات داخل static/

    # ---- الوقت ----
    # كل التواريخ في قاعدة البيانات "محلية بدون منطقة زمنية" (naive) وتخص هذه المنطقة.
    timezone: str = field(default_factory=_default_timezone)

    # ---- قواعد العمل الابتدائية (حسب متطلبات المشروع) ----
    currency: str = "USD"
    cleaning_interval_minutes: int = 15      # فاصل التنظيف بعد كل عرض
    max_seats_per_booking: int = 10          # (نفس قاعدة v0.2: من 1 إلى 10)
    cancellation_deadline_hours: int = 2     # آخر موعد للإلغاء قبل بداية العرض

    # ---- حدود التحقق من البيانات ----
    min_movie_duration_minutes: int = 1
    max_movie_duration_minutes: int = 600
    max_rows: int = 26                       # الصفوف A..Z
    max_seats_per_row: int = 30
    max_title_length: int = 200
    max_name_length: int = 100
    default_genre: str = "Unspecified"       # (نفس قيمة v0.2)

    @property
    def database_url(self) -> str:
        # as_posix() يعطي شرطات مائلة للأمام فيعمل نفس الرابط على ويندوز
        return f"sqlite:///{self.database_path.as_posix()}"


settings = Settings()
