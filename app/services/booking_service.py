"""
booking_service.py — الحجز والإلغاء (أهم قواعد العمل في المشروع).

==================== مسار الحجز (create_booking) ====================
 1. التحقق من اسم الزبون (مطلوب).                                    ← من v0.2
 2. تنظيف أسماء المقاعد (' b12 ' ← 'B12') والتأكد أن القائمة غير فارغة.
 3. رفض المقاعد المكررة داخل نفس الطلب.
 4. رفض أكثر من الحد الأقصى (10 مقاعد).                              ← من v0.2
 5. التأكد أن العرض موجود وفعّال (غير ملغى) ويبدأ في المستقبل.
 6. التأكد أن كل مقعد صحيح الشكل وموجود في أبعاد الصالة.
 7. رفض أي مقعد محجوز فعلاً.
 8. حساب المجموع بالسنت: عدد المقاعد × سعر التذكرة، وتثبيت السعر في الحجز.
 9. حفظ الحجز + كل مقاعده في معاملة (transaction) واحدة ← إمّا الكل أو لا شيء.
    وإذا سبقك زبون آخر لنفس المقعد في اللحظة نفسها، يرفض الفهرس الفريد في القاعدة
    الحفظ فنُرجع رسالة "المقعد محجوز" ولا يُحفظ أي شيء.

==================== مسار الإلغاء (cancel_booking) ====================
 1. الحجز موجود؟  2. ليس ملغى مسبقاً؟ (الإلغاء المكرر يُرفض برسالة واضحة)
 3. الوقت الحالي ≤ (بداية العرض − مهلة الإلغاء، ساعتان افتراضياً)؟
 4. نغيّر الحالة إلى cancelled ونسجّل cancelled_at،
    ونضع released_at على كل مقاعد الحجز فتصبح متاحة للآخرين.
    سجل الحجز والمقاعد يبقى كاملاً للتاريخ.
"""

import hashlib
import secrets
from datetime import datetime, timedelta
from typing import Iterable, List, Optional, Set

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.config import settings
from app.models import Booking, BookingStatus, ReservedSeat, Showtime, ShowtimeStatus
from app.seats import is_valid_for_room, normalize_label, seat_sort_key
from app.services import snack_service
from app.services.errors import ConflictError, InvalidDataError, NotFoundError
from app.timeutils import now_local

# أحرف مقروءة: بدون 0/O و1/I/L لتفادي الالتباس عند قراءة الرقم بصوت عالٍ
_REFERENCE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


def _generate_reference(session: Session) -> str:
    """رقم حجز مقروء مثل CB-7K2M9Q (فريد؛ نعيد المحاولة إن تكرر)."""
    for _ in range(10):
        reference = "CB-" + "".join(secrets.choice(_REFERENCE_ALPHABET) for _ in range(6))
        exists = session.scalar(select(Booking.id).where(Booking.booking_reference == reference))
        if exists is None:
            return reference
    raise ConflictError("Could not generate a booking reference. Please try again.")


def _find_taken_seats(session: Session, showtime_id: int, labels: Iterable[str]) -> Set[str]:
    """المقاعد (من القائمة) التي لها حجز فعّال حالياً في هذا العرض."""
    return set(
        session.scalars(
            select(ReservedSeat.seat_label).where(
                ReservedSeat.showtime_id == showtime_id,
                ReservedSeat.released_at.is_(None),
                ReservedSeat.seat_label.in_(list(labels)),
            )
        )
    )


def _normalize_seat_labels(seat_labels: List[str]) -> List[str]:
    if isinstance(seat_labels, (str, bytes)) or not isinstance(seat_labels, (list, tuple)):
        raise InvalidDataError("Seat labels must be a list.")
    if not all(isinstance(label, str) for label in seat_labels):
        raise InvalidDataError("Each seat label must be text, for example 'A1'.")
    labels = [normalize_label(label) for label in seat_labels]
    if not labels:
        raise InvalidDataError("Select at least one seat.", "no_seats")
    duplicates = sorted({label for label in labels if labels.count(label) > 1}, key=seat_sort_key)
    if duplicates:
        raise InvalidDataError(f"Duplicate seats in the request: {', '.join(duplicates)}.")
    if len(labels) > settings.max_seats_per_booking:
        raise InvalidDataError(f"A booking can include at most {settings.max_seats_per_booking} seats.", "too_many")
    return labels


def create_booking(
    session: Session,
    *,
    showtime_id: int,
    customer_name: str,
    seat_labels: List[str],
    now: Optional[datetime] = None,
    snacks: Optional[dict] = None,
) -> Booking:
    now = now or now_local()

    # --- 1..4: تحقق لا يحتاج قاعدة البيانات ---
    customer = (customer_name or "").strip()
    if not customer:
        raise InvalidDataError("Customer name is required.", "name_required")
    if len(customer) > settings.max_name_length:
        raise InvalidDataError(f"Customer name must be at most {settings.max_name_length} characters.", "name_long")
    labels = _normalize_seat_labels(seat_labels)

    # --- 5: العرض ---
    showtime = session.get(Showtime, showtime_id)
    if showtime is None:
        raise NotFoundError("Showtime not found.")
    if showtime.status != ShowtimeStatus.SCHEDULED.value:
        raise ConflictError("This showtime has been cancelled and cannot be booked.", "show_cancelled")
    if showtime.movie.archived_at is not None:
        raise ConflictError("This film is no longer on sale.", "show_cancelled")
    if showtime.starts_at <= now:
        raise ConflictError("Bookings are only allowed for future showtimes.", "show_past")

    # --- 6: المقاعد ضمن أبعاد الصالة ---
    room = showtime.room
    invalid = [l for l in labels if not is_valid_for_room(l, room.row_count, room.seats_per_row)]
    if invalid:
        raise InvalidDataError(f"Invalid seat(s) for room '{room.name}': {', '.join(invalid)}.")

    # --- 7: المقاعد المحجوزة ---
    taken = _find_taken_seats(session, showtime.id, labels)
    if taken:
        raise ConflictError(f"Seats already reserved: {', '.join(sorted(taken, key=seat_sort_key))}.",
                            "seats_taken", ", ".join(sorted(taken, key=seat_sort_key)))

    # --- 8 و 9: السعر والحفظ الذري ---
    price = showtime.ticket_price_cents
    lines = snack_service.order_lines(session, snacks or {})

    booking = Booking(
        booking_reference=_generate_reference(session),
        customer_name=customer,
        showtime_id=showtime.id,
        total_cents=price * len(labels) + sum(line.line_cents for line in lines),
        snacks=lines,
        status=BookingStatus.CONFIRMED.value,
        created_at=now,
    )
    for label in sorted(labels, key=seat_sort_key):
        booking.seats.append(ReservedSeat(showtime_id=showtime.id, seat_label=label, price_cents=price))
    session.add(booking)

    showtime_id_value = showtime.id
    try:
        session.commit()  # الحجز ومقاعده يُحفظان معاً أو لا يُحفظ شيء
    except IntegrityError:
        session.rollback()
        taken_now = _find_taken_seats(session, showtime_id_value, labels)
        if taken_now:
            raise ConflictError(
                f"Seats already reserved: {', '.join(sorted(taken_now, key=seat_sort_key))}.",
                "seats_taken", ", ".join(sorted(taken_now, key=seat_sort_key)),
            )
        raise ConflictError("The booking could not be saved. Please try again.")
    return booking


def get_booking(session: Session, booking_id: int) -> Booking:
    booking = session.get(Booking, booking_id)
    if booking is None:
        raise NotFoundError("Booking not found.")
    return booking


def list_bookings(
    session: Session,
    *,
    status: Optional[str] = None,
    showtime_id: Optional[int] = None,
) -> List[Booking]:
    statement = (
        select(Booking)
        .options(
            selectinload(Booking.seats),
            selectinload(Booking.showtime).selectinload(Showtime.movie),
            selectinload(Booking.showtime).selectinload(Showtime.room),
        )
        .order_by(Booking.created_at.desc(), Booking.id.desc())
    )
    if status is not None:
        allowed = [s.value for s in BookingStatus]
        if status not in allowed:
            raise InvalidDataError(f"Status must be one of: {', '.join(allowed)}.")
        statement = statement.where(Booking.status == status)
    if showtime_id is not None:
        statement = statement.where(Booking.showtime_id == showtime_id)
    return list(session.scalars(statement))


def cancellation_deadline(booking: Booking) -> datetime:
    return booking.showtime.starts_at - timedelta(hours=settings.cancellation_deadline_hours)


def can_cancel(booking: Booking, now: Optional[datetime] = None) -> bool:
    return (
        booking.status == BookingStatus.CONFIRMED.value
        and booking.checked_in_at is None
        and booking.snacks_collected_at is None
        and (now or now_local()) <= cancellation_deadline(booking)
    )


def cancel_booking(session: Session, booking_id: int, now: Optional[datetime] = None) -> Booking:
    now = now or now_local()
    booking = get_booking(session, booking_id)

    if booking.status == BookingStatus.CANCELLED.value:
        raise ConflictError(f"Booking {booking.booking_reference} is already cancelled.", "already_cancelled")
    if booking.checked_in_at is not None or booking.snacks_collected_at is not None:
        raise ConflictError("A checked-in booking or one with collected snacks cannot be cancelled.", "used")

    deadline = cancellation_deadline(booking)
    if now > deadline:
        raise ConflictError(
            f"Cancellation is only allowed up to {settings.cancellation_deadline_hours} hours "
            f"before the showtime (deadline was {deadline:%Y-%m-%d %H:%M}).",
            "too_late",
        )

    # Conditional update: a check-in that happened in the meantime wins.
    changed = session.execute(
        update(Booking)
        .where(Booking.id == booking.id, Booking.status == BookingStatus.CONFIRMED.value,
               Booking.checked_in_at.is_(None), Booking.snacks_collected_at.is_(None))
        .values(status=BookingStatus.CANCELLED.value, cancelled_at=now)
    ).rowcount
    if not changed:
        session.rollback()
        raise ConflictError("This booking has just changed. Please reload.", "changed")
    for seat in booking.seats:
        if seat.released_at is None:
            seat.released_at = now  # يحرّر المقعد للحجز من جديد، ويبقى السجل للتاريخ
    session.commit()
    return booking


# ---------------------------------------------------------------------------
# Lookup and admission
# ---------------------------------------------------------------------------
def normalize_reference(raw: str) -> str:
    """'cb 7k2m9q', 'CB7K2M9Q' and '7K2M9Q' all become 'CB-7K2M9Q'."""
    compact = "".join(c for c in (raw or "").upper() if c.isalnum())
    if len(compact) == 8 and compact.startswith("CB"):
        compact = compact[2:]
    return f"CB-{compact}" if len(compact) == 6 else (raw or "").strip().upper()


def find_by_reference(session: Session, reference: str) -> Optional[Booking]:
    return session.scalar(
        select(Booking).where(Booking.booking_reference == normalize_reference(reference))
    )


def names_match(booking: Booking, name: str) -> bool:
    fold = lambda value: " ".join((value or "").split()).casefold()  # noqa: E731
    return fold(booking.customer_name) == fold(name)


def ticket_key(booking: Booking) -> str:
    """Opens the ticket page. Derivable only from the reference together with the customer name."""
    raw = f"{booking.booking_reference}|{' '.join(booking.customer_name.split()).casefold()}"
    return hashlib.sha256(raw.encode()).hexdigest()[:20]


def admission_state(booking: Booking, now: Optional[datetime] = None) -> str:
    """ready | checked_in | cancelled | show_cancelled | other_day | ended"""
    now = now or now_local()
    showtime = booking.showtime
    if booking.status == BookingStatus.CANCELLED.value:
        return "cancelled"
    if booking.checked_in_at is not None:
        return "checked_in"
    if showtime.status != ShowtimeStatus.SCHEDULED.value:
        return "show_cancelled"
    if now >= showtime.ends_at:
        return "ended"
    if showtime.starts_at.date() > now.date():
        return "other_day"
    return "ready"


def check_in(session: Session, reference: str, now: Optional[datetime] = None) -> Booking:
    now = now or now_local()
    booking = find_by_reference(session, reference)
    if booking is None:
        raise NotFoundError("Booking not found.", "not_found")
    state = admission_state(booking, now)
    if state != "ready":
        raise ConflictError(f"Booking cannot be checked in ({state}).", state)
    changed = session.execute(
        update(Booking)
        .where(Booking.id == booking.id, Booking.status == BookingStatus.CONFIRMED.value,
               Booking.checked_in_at.is_(None))
        .values(checked_in_at=now)
    ).rowcount
    session.commit()
    session.refresh(booking)
    if not changed:
        state = admission_state(booking, now)
        raise ConflictError("Booking was already used.", state)
    return booking
