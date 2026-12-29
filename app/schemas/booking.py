"""schemas/booking.py — الحجوزات عبر الـ API."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict

from app.models import BookingStatus


class BookingCreate(BaseModel):
    showtime_id: int
    customer_name: str
    seat_labels: List[str]   # مثال: ["A1", "A2"]


class ReservedSeatRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    seat_label: str
    price_cents: int
    released_at: Optional[datetime]  # None = المقعد ما زال محجوزاً


class BookingRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    booking_reference: str
    customer_name: str
    showtime_id: int
    movie_title: str
    room_name: str
    showtime_starts_at: datetime
    total_cents: int
    status: BookingStatus
    created_at: datetime
    cancelled_at: Optional[datetime]
    checked_in_at: Optional[datetime] = None
    seat_count: int
    seat_labels: List[str]
    seats: List[ReservedSeatRead]
