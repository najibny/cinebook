"""schemas/showtime.py — العروض وخريطة المقاعد عبر الـ API."""

from datetime import datetime
from typing import List

from pydantic import BaseModel, ConfigDict

from app.models import ShowtimeStatus


class ShowtimeCreate(BaseModel):
    movie_id: int
    room_id: int
    starts_at: datetime       # بدون منطقة زمنية = وقت محلي للتطبيق
    ticket_price_cents: int   # السعر بالسنت (مثال: 1200 = 12.00 USD)


class ShowtimeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    movie_id: int
    movie_title: str
    room_id: int
    room_name: str
    starts_at: datetime
    ends_at: datetime          # نهاية الفيلم
    occupied_until: datetime   # نهاية انشغال الصالة (بعد التنظيف)
    ticket_price_cents: int
    status: ShowtimeStatus
    total_seats: int
    reserved_count: int
    available_count: int


class SeatInfoRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    label: str
    row: str
    number: int
    status: str  # available | reserved


class SeatMapRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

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
    seats: List[SeatInfoRead]
