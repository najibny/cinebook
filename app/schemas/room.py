"""schemas/room.py — بيانات الصالات عبر الـ API."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models import RoomType


class RoomCreate(BaseModel):
    name: str
    row_count: int
    seats_per_row: int
    room_type: str = RoomType.STANDARD.value  # نتحقق من القيمة في الخدمة لتكون الرسالة واضحة


class RoomRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    room_type: RoomType
    row_count: int
    seats_per_row: int
    total_seats: int
    created_at: datetime
