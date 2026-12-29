"""routers/showtimes.py — العروض وخريطة المقاعد"""

from typing import List, Optional

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.routers.deps import get_db
from app.schemas.showtime import SeatMapRead, ShowtimeCreate, ShowtimeRead
from app.services import showtime_service

router = APIRouter(prefix="/api/showtimes", tags=["showtimes"])


@router.get("", response_model=List[ShowtimeRead])
def list_showtimes(
    movie_id: Optional[int] = None,
    room_id: Optional[int] = None,
    upcoming_only: bool = False,
    db: Session = Depends(get_db),
):
    return showtime_service.list_showtimes(
        db, movie_id=movie_id, room_id=room_id, upcoming_only=upcoming_only
    )


@router.post("", response_model=ShowtimeRead, status_code=201)
def create_showtime(payload: ShowtimeCreate, db: Session = Depends(get_db)):
    return showtime_service.create_showtime(db, **payload.model_dump())


@router.get("/{showtime_id}/seats", response_model=SeatMapRead)
def get_showtime_seats(showtime_id: int, db: Session = Depends(get_db)):
    """المقاعد المتاحة والمحجوزة لعرض معيّن."""
    return showtime_service.get_seat_map(db, showtime_id)
