"""
seed_showcase.py — امتداد البيانات التجريبية: أفلام الأعمال الفنية المرفقة (Phase 3).

التشغيل المباشر:   python -m scripts.seed_showcase
(وهو يُستدعى تلقائياً أيضاً من:  python -m scripts.seed_demo)

ما يضيفه:
  - ثلاثة سجلات أفلام تعرض الملصقات والخلفيات المحلية الموجودة في app/static/images:
      * Inception                 ← ملصق + خلفية مرفقان
      * The Prestige              ← ملصق مرفق + خلفية "مرشحة" (تطابق محتوى، المصدر غير مؤكد)
      * Spider-Man (Fan Concept)  ← أعمال معجبين غير رسمية؛ وصفها يوضح أنها ليست إصداراً رسمياً
  - صالة واحدة "Nova" وعروضاً للأيام السبعة القادمة، وبعض الحجوزات التجريبية (Inception أكثرها
    حجزاً فيصبح "الفيلم المميز" في الصفحة الرئيسية بحسب تعريف stats_service).

قواعد الأمان (تكرار آمن):
  - لا يعدّل ولا يحذف أي سجل موجود: إذا وُجد فيلم بنفس العنوان (حتى لو أنشأه المستخدم) يُتخطّى كما هو.
  - لا ينشئ عرضاً متعارضاً أو في الماضي، ولا ينشئ حجوزات إلا للعروض التي أنشأها هذا التشغيل نفسه.

البيانات الوصفية: مدد الأفلام وتصنيفاتها العمرية المذكورة لـ Inception وThe Prestige هي معلومات
منشورة عنهما (وملصق Inception يحمل PG-13). أما Spider-Man (Fan Concept) فمدته (120) قيمة
**مؤقتة** لأن حقل المدة إلزامي، وليس له تصنيف عمري. الأوصاف كتبتُها بصياغتي.
"""

import random
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from typing import Optional

from sqlalchemy.orm import Session

from app.database import create_db_engine, create_session_factory, init_db
from app.services import booking_service, movie_service, room_service, showtime_service
from app.services.errors import ConflictError
from app.timeutils import now_local
from scripts.seed_demo import DEMO_CUSTOMERS, _pick_group_seats

SHOWCASE_MOVIES = [
    dict(
        title="Inception", genre="Sci-Fi", duration_minutes=148, age_rating="PG-13",
        description="A skilled thief who steals secrets from inside people's dreams is offered a way to "
                    "erase his past: this time he must plant an idea instead of taking one.",
        poster_path="posters/inception.jpg", backdrop_path="backdrops/inception.jpg",
        groups=(3, 4, 5),
    ),
    dict(
        title="The Prestige", genre="Mystery", duration_minutes=130, age_rating="PG-13",
        description="Two rival stage magicians in Victorian London push each other toward ever more "
                    "dangerous illusions, in a feud that costs them far more than their act.",
        poster_path="posters/the-prestige.jpg", backdrop_path="backdrops/the-prestige.jpg",
        groups=(1, 2),
    ),
    dict(
        title="Spider-Man (Fan Concept)", genre="Action", duration_minutes=120, age_rating=None,
        description="Demonstration entry built around unofficial fan artwork. Not a verified film release; "
                    "runtime is a placeholder.",
        poster_path="posters/spider-man-fan-concept.jpg",
        backdrop_path="backdrops/spider-man-fan-concept.jpg",
        groups=(1, 2, 3),
    ),
]

# (الاسم، النوع، الصفوف، المقاعد في الصف، سعر التذكرة بالسنت)
SHOWCASE_ROOM = ("Nova", "Standard", 7, 10, 1400)
SLOTS = [time(11, 30), time(14, 45), time(18, 0), time(21, 15)]   # فاصل 3h15 يتسع لأطول فيلم (148+15)
DAYS_AHEAD = 7
BOOKING_DAYS = 2


@dataclass
class ShowcaseReport:
    movies_created: int = 0
    movies_existing: int = 0
    room_created: bool = False
    showtimes_created: int = 0
    showtimes_skipped: int = 0
    bookings_created: int = 0


def seed_showcase(session: Session, now: Optional[datetime] = None) -> ShowcaseReport:
    now = now or now_local()
    report = ShowcaseReport()

    movies = []
    for data in SHOWCASE_MOVIES:
        fields = {k: v for k, v in data.items() if k != "groups"}
        try:
            movie = movie_service.create_movie(session, now=now, **fields)
            report.movies_created += 1
        except ConflictError:       # موجود (ربما من المستخدم): لا نلمسه
            movie = movie_service.find_movie_by_title(session, data["title"])
            report.movies_existing += 1
        movies.append((movie, data["groups"]))

    name, room_type, rows, per_row, price = SHOWCASE_ROOM
    try:
        room = room_service.create_room(
            session, name=name, room_type=room_type, row_count=rows, seats_per_row=per_row, now=now)
        report.room_created = True
    except ConflictError:
        room = room_service.find_room_by_name(session, name)

    rng = random.Random(3030)
    for offset in range(DAYS_AHEAD):
        for slot_index, slot in enumerate(SLOTS):
            starts_at = datetime.combine(now.date() + timedelta(days=offset), slot)
            if starts_at <= now:
                report.showtimes_skipped += 1
                continue
            movie, groups = movies[(offset + slot_index) % len(movies)]
            try:
                showtime = showtime_service.create_showtime(
                    session, movie_id=movie.id, room_id=room.id,
                    starts_at=starts_at, ticket_price_cents=price)
            except ConflictError:
                report.showtimes_skipped += 1
                continue
            report.showtimes_created += 1
            if offset > BOOKING_DAYS:
                continue
            for _ in range(rng.choice(groups)):
                seats = _pick_group_seats(rng, room.row_count, room.seats_per_row, rng.choice([1, 2, 2, 3, 4]))
                try:
                    booking_service.create_booking(
                        session, showtime_id=showtime.id, customer_name=rng.choice(DEMO_CUSTOMERS),
                        seat_labels=seats, now=now)
                    report.bookings_created += 1
                except ConflictError:
                    continue
    return report


def main() -> None:
    engine = create_db_engine()
    init_db(engine)
    with create_session_factory(engine)() as session:
        report = seed_showcase(session)
    print_report(report)
    engine.dispose()


def print_report(report: ShowcaseReport) -> None:
    print("Showcase (artwork) seeding finished (existing data was NOT modified):")
    print(f"  movies    : {report.movies_created} created, {report.movies_existing} already existed")
    print(f"  room Nova : {'created' if report.room_created else 'already existed'}")
    print(f"  showtimes : {report.showtimes_created} created, {report.showtimes_skipped} skipped")
    print(f"  bookings  : {report.bookings_created} created")


if __name__ == "__main__":
    main()
