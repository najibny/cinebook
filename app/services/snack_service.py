"""Snack menu rules and counter collection."""
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Dict, List, Optional

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models import Booking, BookingSnack, Snack
from app.models.booking import BookingStatus
from app.services.errors import ConflictError, InvalidDataError
from app.timeutils import now_local

MAX_QUANTITY = 10
ICONS = ("popcorn", "cup")


def list_snacks(session: Session, *, available_only: bool = False) -> List[Snack]:
    statement = select(Snack).order_by(Snack.id)
    if available_only:
        statement = statement.where(Snack.available.is_(True))
    return list(session.scalars(statement))


def save_snack(session: Session, snack: Optional[Snack], *, name_en: str, name_ar: str,
               price: str, icon: str, available: bool) -> Snack:
    name_en, name_ar = " ".join(name_en.split()), " ".join(name_ar.split())
    if not name_en or not name_ar or len(name_en) > 60 or len(name_ar) > 60:
        raise InvalidDataError("Enter an English and an Arabic name (60 characters at most).")
    try:
        cents = Decimal(price.strip()) * 100
        if not cents.is_finite() or cents != int(cents) or not 1 <= cents <= 100_000:
            raise InvalidOperation
    except (InvalidOperation, ValueError):
        raise InvalidDataError("Enter a price between 0.01 and 1000.00.")
    if snack is None:
        snack = Snack()
        session.add(snack)
    snack.name_en, snack.name_ar, snack.price_cents = name_en, name_ar, int(cents)
    snack.icon = icon if icon in ICONS else ICONS[0]
    snack.available = available
    session.commit()
    return snack


def order_lines(session: Session, quantities: Dict[int, int]) -> List[BookingSnack]:
    """Turn {snack id: quantity} into booking lines at today's prices."""
    lines = []
    for snack_id, quantity in sorted(quantities.items()):
        if quantity == 0:
            continue
        if not 0 < quantity <= MAX_QUANTITY:
            raise InvalidDataError("Invalid snack quantity.", "snack_quantity")
        snack = session.get(Snack, snack_id)
        if snack is None or not snack.available:
            raise ConflictError("A selected snack is no longer available.", "snack_unavailable")
        lines.append(BookingSnack(snack_id=snack.id, name_en=snack.name_en, name_ar=snack.name_ar,
                                  unit_price_cents=snack.price_cents, quantity=quantity))
    return lines


def can_collect(booking: Booking, now: Optional[datetime] = None) -> bool:
    now = now or now_local()
    return bool(
        booking.snacks
        and booking.status == BookingStatus.CONFIRMED.value
        and booking.snacks_collected_at is None
        and booking.showtime.status == "scheduled"
        and booking.showtime.starts_at.date() <= now.date()
        and now < booking.showtime.ends_at
    )


def collect(session: Session, booking: Booking, now: Optional[datetime] = None) -> None:
    """Mark the snacks handed over, once. Admission check-in is separate and unaffected."""
    now = now or now_local()
    if not can_collect(booking, now):
        raise ConflictError("These snacks cannot be marked as collected.", "snacks_not_collectable")
    changed = session.execute(
        update(Booking)
        .where(Booking.id == booking.id, Booking.status == BookingStatus.CONFIRMED.value,
               Booking.snacks_collected_at.is_(None))
        .values(snacks_collected_at=now)
    ).rowcount
    session.commit()
    session.refresh(booking)
    if not changed:
        raise ConflictError("These snacks were already collected.", "snacks_not_collectable")
