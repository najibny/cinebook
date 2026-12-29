"""
database.py — إعداد قاعدة البيانات (SQLAlchemy + SQLite).

المسؤولية: إنشاء المحرك (engine) وجلسات العمل (sessions) وتهيئة الجداول.
لا توجد هنا أي قواعد عمل.

نقاط مهمة:
- SQLite لا تفعّل المفاتيح الأجنبية (Foreign Keys) افتراضياً، لذلك نفعّلها يدوياً
  عند كل اتصال عبر PRAGMA foreign_keys=ON. بدون هذا لن تمنع القاعدة ربط حجز بعرض غير موجود.
- الدوال تستقبل رابط قاعدة البيانات كمعامل، فنستطيع في الاختبارات استخدام قاعدة
  مؤقتة معزولة بدل قاعدة التطبيق الحقيقية.
"""

import shutil
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional

from sqlalchemy import Engine, create_engine, event, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings


class Base(DeclarativeBase):
    """الصنف الأب لكل النماذج (الجداول)."""


def create_db_engine(database_url: Optional[str] = None) -> Engine:
    engine = create_engine(
        database_url or settings.database_url,
        # FastAPI ينفّذ الطلبات في خيوط (threads) مختلفة، فنسمح بذلك لـ SQLite
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def _enable_foreign_keys(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    return engine


def create_session_factory(engine: Engine) -> "sessionmaker[Session]":
    # autoflush=False: لا نرسل التغييرات للقاعدة إلا عند commit/flush صريح (سلوك أوضح للطلاب)
    return sessionmaker(bind=engine, autoflush=False)


def init_db(engine: Engine) -> None:
    """ينشئ المجلد والجداول إن لم تكن موجودة (آمن عند التكرار ولا يمسح البيانات)."""
    import app.models  # noqa: F401  (استيراد النماذج يسجّلها داخل Base.metadata)

    database = engine.url.database
    if engine.url.get_backend_name() == "sqlite" and database and database != ":memory:":
        Path(database).parent.mkdir(parents=True, exist_ok=True)
    _backup_before_upgrade(engine)
    new_menu = not inspect(engine).has_table("snacks")
    Base.metadata.create_all(engine)
    # Additive upgrades only: new nullable columns, never a delete or rewrite.
    existing = {c["name"] for c in inspect(engine).get_columns("movies")}
    booking_columns = {c["name"] for c in inspect(engine).get_columns("bookings")}
    with engine.begin() as conn:
        for name in ("checked_in_at", "snacks_collected_at"):
            if name not in booking_columns:
                conn.execute(text(f"ALTER TABLE bookings ADD COLUMN {name} DATETIME"))
        for name in ("title_ar", "description_ar", "director", "cast_names", "focus_d", "focus_m", "featured_order", "zoom_d", "zoom_m"):
            if name not in existing:
                conn.execute(text(f"ALTER TABLE movies ADD COLUMN {name} {'INTEGER' if name in ('featured_order', 'zoom_d', 'zoom_m') else 'TEXT'}"))
        for name, kind in (("release_year", "INTEGER"), ("director_ar", "TEXT"), ("cast_names_ar", "TEXT")):
            if name not in existing:
                conn.execute(text(f"ALTER TABLE movies ADD COLUMN {name} {kind}"))
        if "archived_at" not in existing:
            conn.execute(text("ALTER TABLE movies ADD COLUMN archived_at DATETIME"))
    if new_menu:
        _add_demo_menu(engine)


def _add_demo_menu(engine: Engine) -> None:
    """Demonstration items, added once when the menu table is first created. Editable afterwards."""
    from app.models import Snack

    with Session(engine) as session:
        session.add_all([
            Snack(name_en="Popcorn", name_ar="فشار", price_cents=600, icon="popcorn"),
            Snack(name_en="Pepsi", name_ar="بيبسي", price_cents=350, icon="cup"),
            Snack(name_en="Water", name_ar="ماء", price_cents=200, icon="cup"),
            Snack(name_en="Nachos", name_ar="ناتشوز", price_cents=550, icon="popcorn"),
        ])
        session.commit()


def _backup_before_upgrade(engine: Engine) -> None:
    """Before changing an existing database, copy it (and the artwork) to data/backups/."""
    database = engine.url.database
    if engine.url.get_backend_name() != "sqlite" or not database or not Path(database).is_file():
        return
    inspector = inspect(engine)
    if not inspector.has_table("bookings"):
        return
    columns = {c["name"] for table in ("bookings", "movies") for c in inspector.get_columns(table)}
    if inspector.has_table("snacks") and {"checked_in_at", "snacks_collected_at", "archived_at", "release_year"} <= columns:
        return
    folder = Path(database).parent / "backups"
    folder.mkdir(exist_ok=True)
    stamp = f"{datetime.now():%Y%m%d_%H%M%S}"
    source = sqlite3.connect(database)
    copy = sqlite3.connect(folder / f"{Path(database).stem}_before_upgrade_{stamp}.db")
    try:
        source.backup(copy)
    finally:
        source.close()
        copy.close()
    images = settings.static_dir / settings.images_subdir
    if images.is_dir():
        shutil.make_archive(str(folder / f"artwork_before_upgrade_{stamp}"), "zip", images)
