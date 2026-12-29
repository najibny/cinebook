"""routers/rooms.py — GET/POST /api/rooms"""

from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.routers.deps import get_db
from app.schemas.room import RoomCreate, RoomRead
from app.services import room_service

router = APIRouter(prefix="/api/rooms", tags=["rooms"])


@router.get("", response_model=List[RoomRead])
def list_rooms(db: Session = Depends(get_db)):
    return room_service.list_rooms(db)


@router.post("", response_model=RoomRead, status_code=201)
def create_room(payload: RoomCreate, db: Session = Depends(get_db)):
    return room_service.create_room(db, **payload.model_dump())
