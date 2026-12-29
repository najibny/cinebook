"""Snack menu, and the lines saved with each booking."""
from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Snack(Base):
    __tablename__ = "snacks"
    id: Mapped[int] = mapped_column(primary_key=True)
    name_en: Mapped[str] = mapped_column(String(60))
    name_ar: Mapped[str] = mapped_column(String(60))
    price_cents: Mapped[int]
    icon: Mapped[str] = mapped_column(String(20), default="popcorn")  # popcorn | cup
    available: Mapped[bool] = mapped_column(Boolean, default=True)


class BookingSnack(Base):
    """Names and price are copied at booking time, so later menu edits never change history."""
    __tablename__ = "booking_snacks"
    __table_args__ = (CheckConstraint("quantity > 0"), CheckConstraint("unit_price_cents >= 0"))
    id: Mapped[int] = mapped_column(primary_key=True)
    booking_id: Mapped[int] = mapped_column(ForeignKey("bookings.id"), index=True)
    snack_id: Mapped[Optional[int]] = mapped_column(ForeignKey("snacks.id"), nullable=True)
    name_en: Mapped[str] = mapped_column(String(60))
    name_ar: Mapped[str] = mapped_column(String(60))
    unit_price_cents: Mapped[int]
    quantity: Mapped[int]

    @property
    def line_cents(self) -> int:
        return self.unit_price_cents * self.quantity
