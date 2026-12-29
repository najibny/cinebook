"""إدارة العروض والصالات (بلا تسجيل دخول بعد: للتشغيل المحلي فقط)."""
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.room import CinemaRoom, RoomType
from app.models.showtime import Showtime
from app.routers.deps import get_db
from app.services import movie_service, room_service, showtime_service
from app.services.errors import ServiceError
from app.templating import render
from app.timeutils import now_local

router = APIRouter(include_in_schema=False)
URL = "/administration/showtimes"


def page(request, db, movie=0, error=None, editing=None, template="schedule"):
    return render(request, f"administration/{template}.html", editing=editing, status_code=422 if error else 200,
                  error=error, room_types=[r.value for r in RoomType], chosen=movie, movies=movie_service.list_movies(db), all_movies=movie_service.list_movies(db, archived=None),
                  rooms=room_service.list_rooms(db), now=now_local(), **listing(request, db))


def listing(request, db):
    """Filtered schedule for the list, grouped by date. Filters come from the address."""
    query = request.query_params
    filters = {"when": query.get("when", "upcoming"), "day": query.get("day", ""),
               "f_room": query.get("f_room", ""), "f_movie": query.get("f_movie", "")}
    today = now_local().replace(hour=0, minute=0, second=0, microsecond=0)
    statement = select(Showtime)
    try:
        day = datetime.fromisoformat(filters["day"]) if filters["day"] else None
    except ValueError:
        day, filters["day"] = None, ""
    if day:
        statement = statement.where(Showtime.starts_at >= day, Showtime.starts_at < day + timedelta(days=1))
    elif filters["when"] == "upcoming":
        statement = statement.where(Showtime.starts_at >= today)
    elif filters["when"] == "past":
        statement = statement.where(Showtime.starts_at < today)
    if filters["f_room"].isdigit():
        statement = statement.where(Showtime.room_id == int(filters["f_room"]))
    if filters["f_movie"].isdigit():
        statement = statement.where(Showtime.movie_id == int(filters["f_movie"]))
    order = Showtime.starts_at.desc() if filters["when"] == "past" and not day else Showtime.starts_at
    found = db.scalars(statement.order_by(order).limit(201)).all()
    groups = {}
    for item in found[:200]:
        groups.setdefault(item.starts_at.date(), []).append(item)
    return {"filters": filters, "groups": groups, "truncated": len(found) > 200}


@router.get(URL)
def show(request: Request, movie: int = 0, edit: int = 0, db: Session = Depends(get_db)):
    return page(request, db, movie, editing=db.get(Showtime, edit) if edit else None)


@router.get("/administration/rooms")
def rooms_page(request: Request, db: Session = Depends(get_db)):
    return page(request, db, template="rooms")


@router.post("/administration/rooms")
@router.post(URL)
async def save(request: Request, db: Session = Depends(get_db)):
    origin = request.headers.get("origin")
    if origin and urlsplit(origin).netloc != request.headers.get("host"):
        raise HTTPException(403)
    form = await request.form()
    tpl = "rooms" if request.url.path.endswith("rooms") else "schedule"
    try:
        action = form.get("action")
        if action == "edit":
            old = showtime_service.get_showtime(db, int(form["id"]))
            movie = movie_service.get_movie(db, int(form["movie"]))
            if movie.archived_at is not None:
                return page(request, db, error="Restore this film before adding showtimes.", template=tpl)
            room = db.get(CinemaRoom, int(form["room"]))
            start = datetime.fromisoformat(form["starts_at"])
            cents = int(Decimal(form["price"]) * 100)
            if old.status != "scheduled" or old.available_count < old.total_seats:
                return page(request, db, error="A showtime with bookings or a cancelled one cannot be edited.", template=tpl)
            if room is None or cents <= 0:
                raise ValueError
            old.status = "cancelled"  # يُستثنى العرض نفسه من فحص التعارض
            db.flush()
            if showtime_service.find_conflicting_showtime(db, room.id, *showtime_service.occupied_window(start, movie.duration_minutes)):
                db.rollback()
                return page(request, db, error="The room is not free at that time.", template=tpl)
            old.status = "scheduled"
            old.movie, old.room, old.starts_at, old.ticket_price_cents = movie, room, start, cents
            db.commit()
        elif action == "room":
            room_service.create_room(db, name=form["name"], row_count=int(form["rows"]),
                                     seats_per_row=int(form["seats"]), room_type=form["type"])
        elif action == "edit_room":
            room = db.get(CinemaRoom, int(form["id"]))
            name, rows, seats = form["name"].strip(), int(form["rows"]), int(form["seats"])
            if room is None or not name or len(name) > 80 or not (1 <= rows <= 26 and 1 <= seats <= 40):
                raise ValueError
            if any(r.id != room.id and r.name.casefold() == name.casefold() for r in room_service.list_rooms(db)):
                return page(request, db, error="Room name already exists.", template=tpl)
            if (rows, seats) != (room.row_count, room.seats_per_row) and db.scalar(
                    select(Showtime.id).where(Showtime.room_id == room.id).limit(1)):
                return page(request, db, error="A room with showtimes cannot change its seat layout.", template=tpl)
            room.name, room.row_count, room.seats_per_row = name, rows, seats
            room.room_type = RoomType(form["type"]).value
            db.commit()
        elif action == "cancel":
            showtime = showtime_service.get_showtime(db, int(form["id"]))
            if showtime.available_count < showtime.total_seats:
                return page(request, db, error="This showtime has bookings and cannot be cancelled here.", template=tpl)
            showtime.status = "cancelled"
            db.commit()
        else:
            price = Decimal(form["price"])
            showtime_service.create_showtime(
                db, movie_id=int(form["movie"]), room_id=int(form["room"]),
                starts_at=datetime.fromisoformat(form["starts_at"]),
                ticket_price_cents=int(price * 100))
    except ServiceError as exc:
        return page(request, db, error=exc.message, template=tpl)
    except (KeyError, ValueError, OverflowError, InvalidOperation):
        return page(request, db, error="Enter a valid date, time and price." if form.get("action") is None else "Check the room values.", template=tpl)
    return RedirectResponse(request.url.path, status_code=303)
