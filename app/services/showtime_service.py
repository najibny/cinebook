"""
showtime_service.py — قواعد عمل العروض (الجدولة) وخريطة المقاعد.

قاعدة التعارض (الأهم في هذا الملف):
  لكل عرض "نافذة انشغال" = [وقت البداية ، وقت البداية + مدة الفيلم + فاصل التنظيف).
  عرضان في **نفس الصالة** يتعارضان إذا تقاطعت نافذتاهما:
        بداية_الجديد < نهاية_القديم   و   بداية_القديم < نهاية_الجديد
  - المقارنة بعلامة "أصغر تماماً"، فالعرض الذي يبدأ لحظة انتهاء نافذة السابق مقبول.
  - صالتان مختلفتان لا تتعارضان أبداً.
  - العروض الملغاة (cancelled) تُتجاهل في الفحص.
  - لا نمنع إنشاء عرض في الماضي (قرار موثّق)؛ المنع يخص الحجز فقط.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.config import settings
from app.models import CinemaRoom, Movie, ReservedSeat, Showtime, ShowtimeStatus
from app.seats import generate_seat_labels, row_letter, seat_sort_key
from app.services.errors import ConflictError, InvalidDataError, NotFoundError
from app.timeutils import now_local, to_local_naive


def occupied_window(starts_at: datetime, duration_minutes: int) -> tuple:
    """نافذة انشغال الصالة: (البداية، النهاية شاملة فاصل التنظيف)."""
    return starts_at, starts_at + timedelta(
        minutes=duration_minutes + settings.cleaning_interval_minutes
    )


def windows_overlap(start_a: datetime, end_a: datetime, start_b: datetime, end_b: datetime) -> bool:
    return start_a < end_b and start_b < end_a


def find_conflicting_showtime(
    session: Session, room_id: int, window_start: datetime, window_end: datetime
) -> Optional[Showtime]:
    """يرجع أول عرض فعّال في نفس الصالة تتقاطع نافذته مع النافذة المعطاة، أو None."""
    # أبعد عرض سابق ممكن أن يمتد إلى نافذتنا هو الذي بدأ قبل (أطول مدة + التنظيف)
    widest = timedelta(minutes=settings.max_movie_duration_minutes + settings.cleaning_interval_minutes)
    candidates = session.scalars(
        select(Showtime)
        .options(selectinload(Showtime.movie))
        .where(
            Showtime.room_id == room_id,
            Showtime.status == ShowtimeStatus.SCHEDULED.value,
            Showtime.starts_at < window_end,
            Showtime.starts_at > window_start - widest,
        )
    ).all()
    for other in candidates:
        if windows_overlap(window_start, window_end, other.starts_at, other.occupied_until):
            return other
    return None


def create_showtime(
    session: Session,
    *,
    movie_id: int,
    room_id: int,
    starts_at: datetime,
    ticket_price_cents: int,
) -> Showtime:
    if not isinstance(starts_at, datetime):
        raise InvalidDataError("Start time must be a valid date and time.")
    starts_at = to_local_naive(starts_at).replace(microsecond=0)

    if (
        isinstance(ticket_price_cents, bool)
        or not isinstance(ticket_price_cents, int)
        or ticket_price_cents <= 0
    ):
        raise InvalidDataError("Ticket price must be a positive whole number of cents.")

    movie = session.get(Movie, movie_id)
    if movie is None:
        raise NotFoundError("Movie not found.")
    if movie.archived_at is not None:
        raise ConflictError("Restore this film before adding showtimes.")
    room = session.get(CinemaRoom, room_id)
    if room is None:
        raise NotFoundError("Room not found.")

    window_start, window_end = occupied_window(starts_at, movie.duration_minutes)
    other = find_conflicting_showtime(session, room.id, window_start, window_end)
    if other is not None:
        raise ConflictError(
            f"Room '{room.name}' is not free at that time: '{other.movie.title}' occupies it from "
            f"{other.starts_at:%Y-%m-%d %H:%M} until {other.occupied_until:%Y-%m-%d %H:%M} "
            f"(including {settings.cleaning_interval_minutes} minutes of cleaning)."
        )

    showtime = Showtime(
        movie_id=movie.id,
        room_id=room.id,
        starts_at=starts_at,
        ticket_price_cents=ticket_price_cents,
        status=ShowtimeStatus.SCHEDULED.value,
    )
    session.add(showtime)
    session.commit()
    return showtime


def get_showtime(session: Session, showtime_id: int) -> Showtime:
    showtime = session.get(Showtime, showtime_id)
    if showtime is None:
        raise NotFoundError("Showtime not found.")
    return showtime


def list_showtimes(
    session: Session,
    *,
    movie_id: Optional[int] = None,
    room_id: Optional[int] = None,
    upcoming_only: bool = False,
    now: Optional[datetime] = None,
) -> List[Showtime]:
    statement = (
        select(Showtime)
        .options(
            selectinload(Showtime.movie),
            selectinload(Showtime.room),
            selectinload(Showtime.reserved_seats),
        )
        .order_by(Showtime.starts_at, Showtime.id)
    )
    if movie_id is not None:
        statement = statement.where(Showtime.movie_id == movie_id)
    if room_id is not None:
        statement = statement.where(Showtime.room_id == room_id)
    if upcoming_only:
        statement = statement.where(Showtime.starts_at > (now or now_local()),
                                    Showtime.status == ShowtimeStatus.SCHEDULED.value,
                                    Showtime.movie.has(Movie.archived_at.is_(None)))
    return list(session.scalars(statement))


# ---------------------------------------------------------------------------
# خريطة المقاعد (متاح / محجوز) — تغذّي واجهة اختيار المقاعد في المرحلة 5
# ---------------------------------------------------------------------------
@dataclass
class SeatInfo:
    label: str
    row: str
    number: int
    status: str  # "available" أو "reserved"


@dataclass
class SeatMap:
    showtime_id: int
    room_id: int
    room_name: str
    row_count: int
    seats_per_row: int
    total_seats: int
    reserved_count: int
    available_count: int
    reserved_labels: List[str]
    available_labels: List[str]
    seats: List[SeatInfo]


def get_seat_map(session: Session, showtime_id: int) -> SeatMap:
    showtime = get_showtime(session, showtime_id)
    room = showtime.room
    reserved = set(
        session.scalars(
            select(ReservedSeat.seat_label).where(
                ReservedSeat.showtime_id == showtime.id, ReservedSeat.released_at.is_(None)
            )
        )
    )
    seats: List[SeatInfo] = []
    for row in range(room.row_count):
        for number in range(1, room.seats_per_row + 1):
            label = f"{row_letter(row)}{number}"
            seats.append(SeatInfo(label, row_letter(row), number, "reserved" if label in reserved else "available"))

    all_labels = generate_seat_labels(room.row_count, room.seats_per_row)
    return SeatMap(
        showtime_id=showtime.id,
        room_id=room.id,
        room_name=room.name,
        row_count=room.row_count,
        seats_per_row=room.seats_per_row,
        total_seats=len(all_labels),
        reserved_count=len(reserved),
        available_count=len(all_labels) - len(reserved),
        reserved_labels=sorted(reserved, key=seat_sort_key),
        available_labels=[label for label in all_labels if label not in reserved],
        seats=seats,
    )
