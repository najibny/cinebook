"""
models/room.py — جدول صالات العرض.

لا نخزّن المقاعد في جدول مستقل. الصالة تعرّف أبعادها (row_count × seats_per_row)
والمقاعد تُشتق منها بقاعدة التسمية الموجودة في app/seats.py (A1, A2, ... B1 ...).
العلاقات:  CinemaRoom 1 ──── N Showtime
"""

import enum
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.timeutils import now_local


class RoomType(str, enum.Enum):
    STANDARD = "Standard"
    VIP = "VIP"
    IMAX = "IMAX"


_ROOM_TYPES_SQL = ", ".join(f"'{room_type.value}'" for room_type in RoomType)


class CinemaRoom(Base):
    __tablename__ = "cinema_rooms"
    __table_args__ = (
        CheckConstraint("row_count > 0", name="ck_rooms_rows_positive"),
        CheckConstraint("seats_per_row > 0", name="ck_rooms_seats_positive"),
        CheckConstraint(f"room_type IN ({_ROOM_TYPES_SQL})", name="ck_rooms_type_valid"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    room_type: Mapped[str] = mapped_column(String(20), default=RoomType.STANDARD.value)
    row_count: Mapped[int]
    seats_per_row: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now_local)

    showtimes: Mapped[list["Showtime"]] = relationship(back_populates="room")  # noqa: F821

    @property
    def total_seats(self) -> int:
        return self.row_count * self.seats_per_row


Index("uq_cinema_rooms_name_nocase", func.lower(CinemaRoom.name), unique=True)
