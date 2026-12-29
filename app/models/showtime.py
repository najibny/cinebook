"""
models/showtime.py — جدول العروض (فيلم + صالة + وقت + سعر).

العلاقات:
    Showtime N ──── 1 Movie          Showtime N ──── 1 CinemaRoom
    Showtime 1 ──── N Booking        Showtime 1 ──── N ReservedSeat

الوقت المحجوز للصالة (Occupied time):
    يبدأ عند starts_at وينتهي بعد:  مدة الفيلم + فاصل التنظيف (من config.py)
    مثال: عرض 18:00 لفيلم 100 دقيقة وتنظيف 15 دقيقة ← الصالة مشغولة حتى 19:55.
    لا نخزّن وقت النهاية؛ نحسبه من مدة الفيلم، فلا يحدث تناقض بين البيانات.

status:  scheduled = عرض فعّال   |   cancelled = عرض ملغى
(العروض الملغاة لا تُحجز ولا تُعدّ في التعارض ولا تظهر في إحصاءات الـ Dashboard).
"""

import enum
from datetime import datetime, timedelta

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.config import settings
from app.database import Base


class ShowtimeStatus(str, enum.Enum):
    SCHEDULED = "scheduled"
    CANCELLED = "cancelled"


class Showtime(Base):
    __tablename__ = "showtimes"
    __table_args__ = (
        CheckConstraint("ticket_price_cents > 0", name="ck_showtimes_price_positive"),
        CheckConstraint("status IN ('scheduled', 'cancelled')", name="ck_showtimes_status_valid"),
        Index("ix_showtimes_room_starts", "room_id", "starts_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    movie_id: Mapped[int] = mapped_column(ForeignKey("movies.id"))
    room_id: Mapped[int] = mapped_column(ForeignKey("cinema_rooms.id"))
    starts_at: Mapped[datetime] = mapped_column(DateTime)
    ticket_price_cents: Mapped[int]  # السعر بالسنت (عدد صحيح) لتفادي أخطاء الأعداد العشرية
    status: Mapped[str] = mapped_column(String(20), default=ShowtimeStatus.SCHEDULED.value)

    movie: Mapped["Movie"] = relationship(back_populates="showtimes")  # noqa: F821
    room: Mapped["CinemaRoom"] = relationship(back_populates="showtimes")  # noqa: F821
    bookings: Mapped[list["Booking"]] = relationship(back_populates="showtime")  # noqa: F821
    reserved_seats: Mapped[list["ReservedSeat"]] = relationship(back_populates="showtime")  # noqa: F821

    # ---- خصائص محسوبة (تُقرأ من الـ API مباشرة) ----
    @property
    def movie_title(self) -> str:
        return self.movie.title

    @property
    def room_name(self) -> str:
        return self.room.name

    @property
    def ends_at(self) -> datetime:
        """نهاية الفيلم نفسه."""
        return self.starts_at + timedelta(minutes=self.movie.duration_minutes)

    @property
    def occupied_until(self) -> datetime:
        """نهاية انشغال الصالة = نهاية الفيلم + فاصل التنظيف."""
        return self.ends_at + timedelta(minutes=settings.cleaning_interval_minutes)

    @property
    def total_seats(self) -> int:
        return self.room.total_seats

    @property
    def reserved_count(self) -> int:
        """عدد المقاعد المحجوزة فعلياً (التي لم تُحرَّر بالإلغاء)."""
        return sum(1 for seat in self.reserved_seats if seat.released_at is None)

    @property
    def available_count(self) -> int:
        return self.total_seats - self.reserved_count
