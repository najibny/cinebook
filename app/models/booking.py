"""
models/booking.py — جدولا الحجوزات والمقاعد المحجوزة.

العلاقات:
    Booking 1 ──── N ReservedSeat      (الحجز الواحد قد يشمل عدة مقاعد)
    Booking N ──── 1 Showtime          ReservedSeat N ──── 1 Showtime

------------------------------------------------------------------
قرار التصميم المهم: كيف نمنع حجز المقعد مرتين ثم نسمح بإعادة حجزه بعد الإلغاء؟
------------------------------------------------------------------
نحتفظ بصفوف ReservedSeat حتى بعد الإلغاء (لأجل التاريخ وعرض تفاصيل الحجز الملغى)،
ونستخدم العمود released_at:
    released_at = NULL     ← المقعد محجوز فعلاً (حجز فعّال)
    released_at = <وقت>    ← المقعد حُرِّر بسبب الإلغاء (سجل تاريخي فقط)

وعلى الجدول **فهرس فريد جزئي** (Partial Unique Index):
    UNIQUE (showtime_id, seat_label)  WHERE released_at IS NULL
أي أن القاعدة نفسها ترفض وجود حجزين فعّالين لنفس المقعد في نفس العرض، لكنها تسمح
بوجود صفوف قديمة محرَّرة بنفس المقعد. فحتى لو فشل فحص الخدمة بسبب طلبين متزامنين،
يبقى الضمان النهائي في قاعدة البيانات.

الأسعار: نخزّن سعر كل مقعد وقت الحجز (price_cents) والمجموع (total_cents)،
فلا يتغير مجموع حجز قديم إذا غُيِّر سعر العرض لاحقاً.
"""

import enum
from datetime import datetime
from typing import List, Optional

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.seats import seat_sort_key
from app.timeutils import now_local


class BookingStatus(str, enum.Enum):
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"


class Booking(Base):
    __tablename__ = "bookings"
    __table_args__ = (
        CheckConstraint("total_cents >= 0", name="ck_bookings_total_nonnegative"),
        CheckConstraint("status IN ('confirmed', 'cancelled')", name="ck_bookings_status_valid"),
        # الحجز الملغى فقط هو الذي له وقت إلغاء
        CheckConstraint(
            "(status = 'cancelled') = (cancelled_at IS NOT NULL)",
            name="ck_bookings_cancelled_at_matches_status",
        ),
        Index("ix_bookings_showtime", "showtime_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    booking_reference: Mapped[str] = mapped_column(String(20), unique=True)  # مثل CB-7K2M9Q
    customer_name: Mapped[str] = mapped_column(String(100))
    showtime_id: Mapped[int] = mapped_column(ForeignKey("showtimes.id"))
    total_cents: Mapped[int]
    status: Mapped[str] = mapped_column(String(20), default=BookingStatus.CONFIRMED.value)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now_local)
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    # Admission is separate from the booking status: checking in never changes `status`.
    checked_in_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    snacks_collected_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    snacks: Mapped[List["BookingSnack"]] = relationship(order_by="BookingSnack.id", cascade="all, delete-orphan")

    @property
    def snack_cents(self) -> int:
        return sum(line.line_cents for line in self.snacks)

    showtime: Mapped["Showtime"] = relationship(back_populates="bookings")  # noqa: F821
    seats: Mapped[list["ReservedSeat"]] = relationship(
        back_populates="booking", cascade="all, delete-orphan", order_by="ReservedSeat.id"
    )

    @property
    def movie_title(self) -> str:
        return self.showtime.movie.title

    @property
    def room_name(self) -> str:
        return self.showtime.room.name

    @property
    def showtime_starts_at(self) -> datetime:
        return self.showtime.starts_at

    @property
    def seat_count(self) -> int:
        return len(self.seats)

    @property
    def seat_labels(self) -> list[str]:
        """كل مقاعد الحجز (حتى المحرَّرة بعد الإلغاء) بترتيب طبيعي."""
        return sorted((seat.seat_label for seat in self.seats), key=seat_sort_key)


class ReservedSeat(Base):
    __tablename__ = "reserved_seats"
    __table_args__ = (
        CheckConstraint("price_cents > 0", name="ck_reserved_seats_price_positive"),
        Index(
            "ux_reserved_seats_active_seat",
            "showtime_id",
            "seat_label",
            unique=True,
            sqlite_where=text("released_at IS NULL"),
        ),
        Index("ix_reserved_seats_booking", "booking_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    booking_id: Mapped[int] = mapped_column(ForeignKey("bookings.id"))
    # showtime_id مكرر هنا عمداً (يمكن معرفته من الحجز) ليستطيع الفهرس الفريد حماية المقعد.
    # تضمن الخدمة دائماً أنه يساوي booking.showtime_id.
    showtime_id: Mapped[int] = mapped_column(ForeignKey("showtimes.id"))
    seat_label: Mapped[str] = mapped_column(String(4))
    price_cents: Mapped[int]  # سعر المقعد وقت الحجز (لا يتغير لاحقاً)
    released_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    booking: Mapped["Booking"] = relationship(back_populates="seats")
    showtime: Mapped["Showtime"] = relationship(back_populates="reserved_seats")  # noqa: F821
