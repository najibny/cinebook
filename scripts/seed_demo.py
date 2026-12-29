"""
seed_demo.py — بيانات تجريبية للعرض أمام الدكتور (قابلة للتكرار بأمان).

التشغيل (من مجلد المشروع):   python -m scripts.seed_demo

ماذا ينشئ؟  9 أفلام خيالية بأنواع مختلفة، 3 صالات (Standard / VIP / IMAX)، وعروضاً للأيام
السبعة القادمة، وحجوزات تجريبية (منها حجز ملغى) لتظهر مقاعد محجوزة ومتاحة معاً.

قواعد التكرار (Idempotency):
  - لا يمسح أي بيانات موجودة أبداً.
  - الأفلام تُعرَّف بالعنوان، والصالات بالاسم: الموجود يُتخطّى.
  - العرض يُتخطّى إذا كان مجدولاً فعلاً أو يتعارض مع عرض موجود أو وقته مضى.
  - الحجوزات التجريبية تُنشأ **فقط للعروض التي أنشأها هذا التشغيل**؛ فلا تتكرر الحجوزات.
  - التواريخ نسبية لتاريخ اليوم؛ تشغيله في يوم لاحق يضيف عروض الأيام الجديدة دون تكرار القديمة.

ملاحظة: كل المحتوى خيالي لأغراض العرض. الصور المشار إليها بمسارات (posters/..., backdrops/...)
هي أسماء محجوزة للأعمال الفنية النهائية ولا توجد ملفاتها في هذه المرحلة (انظر app/static/README.md).
"""

import random
import re
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from typing import List, Optional, Tuple

from sqlalchemy.orm import Session

from app.database import create_db_engine, create_session_factory, init_db
from app.models import Booking, Showtime
from app.seats import row_letter
from app.services import booking_service, movie_service, room_service, showtime_service
from app.services.errors import ConflictError
from app.timeutils import now_local

DAYS_AHEAD = 7
BOOKING_DAYS = 2          # حجوزات تجريبية للأيام 0..2 فقط (الباقي فارغ بالكامل)

DEMO_MOVIES = [
    dict(title="Midnight Meridian", genre="Sci-Fi", duration_minutes=128, age_rating="PG-13",
         description="A deep-space cartographer discovers a signal that arrives hours before it is sent, "
                     "and must decide whether to answer it before the future answers her."),
    dict(title="The Last Lighthouse Keeper", genre="Drama", duration_minutes=112, age_rating="PG",
         description="On a storm-battered island, the final keeper of a dying lighthouse guards a promise "
                     "made to his daughter across forty winters."),
    dict(title="Crimson Alley", genre="Thriller", duration_minutes=104, age_rating="R",
         description="A night-shift paramedic meets the same stranger at three emergencies in one night, "
                     "and the city's quietest street becomes its most dangerous."),
    dict(title="Paper Kites", genre="Animation", duration_minutes=96, age_rating="G",
         description="Two siblings fold their wishes into paper kites and follow them across a hand-painted "
                     "sky to rescue a village that forgot how to dream."),
    dict(title="Velvet Horizon", genre="Romance", duration_minutes=118, age_rating="PG-13",
         description="Two rival pianists share one rehearsal hall in Vienna, a single midnight at a time, "
                     "until the music says what neither of them will."),
    dict(title="Echoes of the Deep", genre="Adventure", duration_minutes=135, age_rating="PG",
         description="A marine archaeologist and her estranged brother dive into a sunken city whose walls "
                     "remember every voice that ever echoed there."),
    dict(title="Neon Prophet", genre="Action", duration_minutes=121, age_rating="PG-13",
         description="In a rain-soaked megacity, a retired courier accepts one last delivery that every "
                     "syndicate wants stopped."),
    dict(title="Hollow Orchard", genre="Horror", duration_minutes=99, age_rating="R",
         description="A family inherits an orchard where the trees bear fruit all winter, and every harvest "
                     "asks for something in return."),
    dict(title="Laugh Track", genre="Comedy", duration_minutes=101, age_rating="PG-13",
         description="A washed-up sitcom writer is hired to save a live show whose audience laughter keeps "
                     "arriving one second too early."),
]

# (الاسم، النوع، الصفوف، المقاعد في الصف، سعر التذكرة بالسنت، مواعيد العروض اليومية)
DEMO_ROOMS = [
    ("Aurora", "Standard", 8, 12, 1200, [time(13, 30), time(16, 30), time(19, 30)]),
    ("Eclipse", "VIP", 5, 8, 1800, [time(14, 0), time(17, 0), time(20, 0)]),
    ("Zenith", "IMAX", 10, 16, 1600, [time(13, 0), time(16, 15), time(19, 30)]),
]

DEMO_CUSTOMERS = [
    "Layla Haddad", "Omar Khalil", "Sara Mansour", "Yusuf Karim", "Nora Aziz",
    "Adam Rahman", "Mina Farouk", "Lina Darwish", "Tariq Nasser", "Hana Saleh",
]


@dataclass
class SeedReport:
    movies_created: int = 0
    movies_existing: int = 0
    rooms_created: int = 0
    rooms_existing: int = 0
    showtimes_created: int = 0
    showtimes_skipped: int = 0
    bookings_created: int = 0
    bookings_cancelled: int = 0


def _slug(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")


def _ensure_movies(session: Session, report: SeedReport, now: datetime) -> dict:
    movies = {}
    for data in DEMO_MOVIES:
        slug = _slug(data["title"])
        try:
            movie = movie_service.create_movie(
                session, **data, now=now,
                poster_path=f"posters/{slug}.jpg", backdrop_path=f"backdrops/{slug}.jpg",
            )
            report.movies_created += 1
        except ConflictError:
            movie = movie_service.find_movie_by_title(session, data["title"])
            report.movies_existing += 1
        movies[data["title"]] = movie
    return movies


def _ensure_rooms(session: Session, report: SeedReport, now: datetime) -> list:
    rooms = []
    for name, room_type, rows, per_row, price, slots in DEMO_ROOMS:
        try:
            room = room_service.create_room(
                session, name=name, room_type=room_type, row_count=rows, seats_per_row=per_row, now=now
            )
            report.rooms_created += 1
        except ConflictError:
            room = room_service.find_room_by_name(session, name)
            report.rooms_existing += 1
        rooms.append((room, price, slots))
    return rooms


def _ensure_showtimes(session: Session, movies: dict, rooms: list, now: datetime, report: SeedReport):
    created: List[Tuple[int, Showtime]] = []
    titles = [m["title"] for m in DEMO_MOVIES]
    today = now.date()
    for offset in range(DAYS_AHEAD):
        for room_index, (room, price, slots) in enumerate(rooms):
            for slot_index, slot in enumerate(slots):
                starts_at = datetime.combine(today + timedelta(days=offset), slot)
                if starts_at <= now:               # لا نضيف عروضاً منتهية
                    report.showtimes_skipped += 1
                    continue
                title = titles[(offset * 5 + room_index * 3 + slot_index) % len(titles)]
                try:
                    showtime = showtime_service.create_showtime(
                        session, movie_id=movies[title].id, room_id=room.id,
                        starts_at=starts_at, ticket_price_cents=price,
                    )
                except ConflictError:              # موجود مسبقاً أو متعارض: نتخطاه
                    report.showtimes_skipped += 1
                    continue
                report.showtimes_created += 1
                created.append((offset, showtime))
    return created


def _pick_group_seats(rng: random.Random, row_count: int, seats_per_row: int, party: int) -> List[str]:
    """مقاعد متجاورة في صف واحد (كما يجلس الأصدقاء/العائلة)."""
    row = rng.randrange(row_count)
    start = rng.randint(1, seats_per_row - party + 1)
    return [f"{row_letter(row)}{number}" for number in range(start, start + party)]


def _create_demo_bookings(session: Session, created: list, now: datetime, report: SeedReport) -> None:
    rng = random.Random(2026)   # بذرة ثابتة ← نتائج قابلة للتوقع
    cancel_candidate: Optional[Booking] = None
    for offset, showtime in created:
        if offset > BOOKING_DAYS:
            continue
        room = showtime.room
        for _ in range(rng.choice([1, 2, 3])):
            seats = _pick_group_seats(rng, room.row_count, room.seats_per_row, rng.choice([1, 2, 2, 3, 4]))
            try:
                booking = booking_service.create_booking(
                    session, showtime_id=showtime.id, customer_name=rng.choice(DEMO_CUSTOMERS),
                    seat_labels=seats, now=now,
                )
            except ConflictError:                  # تداخل عشوائي مع حجز سابق: نتخطاه
                continue
            report.bookings_created += 1
            if cancel_candidate is None and offset >= 1:
                cancel_candidate = booking
    if cancel_candidate is not None:               # حجز ملغى واحد لإظهار سجل الإلغاء وتحرير المقاعد
        booking_service.cancel_booking(session, cancel_candidate.id, now=now)
        report.bookings_cancelled += 1


def seed_demo_data(session: Session, now: Optional[datetime] = None) -> SeedReport:
    now = now or now_local()
    report = SeedReport()
    movies = _ensure_movies(session, report, now)
    rooms = _ensure_rooms(session, report, now)
    created = _ensure_showtimes(session, movies, rooms, now, report)
    _create_demo_bookings(session, created, now, report)
    return report


def main() -> None:
    engine = create_db_engine()
    init_db(engine)
    with create_session_factory(engine)() as session:
        report = seed_demo_data(session)
    print("Demo data seeding finished (existing data was NOT erased):")
    print(f"  movies    : {report.movies_created} created, {report.movies_existing} already existed")
    print(f"  rooms     : {report.rooms_created} created, {report.rooms_existing} already existed")
    print(f"  showtimes : {report.showtimes_created} created, {report.showtimes_skipped} skipped")
    print(f"  bookings  : {report.bookings_created} created, {report.bookings_cancelled} cancelled (demo of cancellation)")
    # امتداد Phase 3: أفلام الأعمال الفنية المرفقة (استيراد متأخر لتفادي الاستيراد الدائري)
    from scripts.seed_showcase import print_report, seed_showcase

    with create_session_factory(engine)() as session:
        print_report(seed_showcase(session))
    engine.dispose()


if __name__ == "__main__":
    main()
