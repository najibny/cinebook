"""
room_service.py — قواعد عمل صالات العرض.

القواعد:
  - الاسم مطلوب ولا يتكرر (بغض النظر عن حالة الأحرف).  [قاعدة سلامة بيانات موثّقة]
  - النوع واحد من: Standard, VIP, IMAX.
  - الأبعاد أعداد صحيحة: الصفوف من 1 إلى max_rows (26)، والمقاعد في الصف من 1 إلى max_seats_per_row (30).
  - أسماء المقاعد تُولَّد من الأبعاد (A1 ... ) عبر app/seats.py.
"""

from datetime import datetime
from typing import List, Optional, Union

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.models import CinemaRoom, RoomType
from app.seats import generate_seat_labels
from app.services.errors import ConflictError, InvalidDataError, NotFoundError
from app.timeutils import now_local


def _parse_room_type(value: Union[str, RoomType]) -> RoomType:
    if isinstance(value, RoomType):
        return value
    if isinstance(value, str):
        for room_type in RoomType:
            if room_type.value.casefold() == value.strip().casefold():
                return room_type
    allowed = ", ".join(room_type.value for room_type in RoomType)
    raise InvalidDataError(f"Room type must be one of: {allowed}.")


def _check_dimension(value: object, field: str, maximum: int) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= maximum:
        raise InvalidDataError(f"{field} must be a whole number between 1 and {maximum}.")


def find_room_by_name(session: Session, name: str) -> Optional[CinemaRoom]:
    key = name.strip().casefold()
    for room in session.scalars(select(CinemaRoom)):
        if room.name.casefold() == key:
            return room
    return None


def create_room(
    session: Session,
    *,
    name: str,
    row_count: int,
    seats_per_row: int,
    room_type: Union[str, RoomType] = RoomType.STANDARD,
    now: Optional[datetime] = None,
) -> CinemaRoom:
    name = (name or "").strip()
    if not name:
        raise InvalidDataError("Room name is required.")
    if len(name) > 80:
        raise InvalidDataError("Room name must be at most 80 characters.")

    parsed_type = _parse_room_type(room_type)
    _check_dimension(row_count, "Row count", settings.max_rows)
    _check_dimension(seats_per_row, "Seats per row", settings.max_seats_per_row)

    if find_room_by_name(session, name) is not None:
        raise ConflictError(f"Room '{name}' already exists.")

    room = CinemaRoom(
        name=name,
        room_type=parsed_type.value,
        row_count=row_count,
        seats_per_row=seats_per_row,
        created_at=now or now_local(),
    )
    session.add(room)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise ConflictError(f"Room '{name}' already exists.")
    return room


def get_room(session: Session, room_id: int) -> CinemaRoom:
    room = session.get(CinemaRoom, room_id)
    if room is None:
        raise NotFoundError("Room not found.")
    return room


def list_rooms(session: Session) -> List[CinemaRoom]:
    return list(session.scalars(select(CinemaRoom).order_by(func.lower(CinemaRoom.name), CinemaRoom.id)))


def room_seat_labels(room: CinemaRoom) -> List[str]:
    """كل أسماء مقاعد الصالة بالترتيب (A1, A2, ... )."""
    return generate_seat_labels(room.row_count, room.seats_per_row)
