"""Customer booking pages: seat selection, digital ticket, find booking, cancellation."""
from typing import List, Optional
from urllib.parse import urlsplit

import segno
from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.config import settings
from app.routers.deps import get_db
from app.services import booking_service, showtime_service, snack_service
from app.services.errors import NotFoundError, ServiceError
from app.templating import render
from app.timeutils import now_local

router = APIRouter(include_in_schema=False)


def same_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if origin and urlsplit(origin).netloc != request.headers.get("host"):
        raise HTTPException(403)


def booking_page(request, db, showtime_id, *, error=None, name="", chosen=(), quantities=None, status=200):
    now = now_local()
    try:
        showtime = showtime_service.get_showtime(db, showtime_id)
    except NotFoundError:
        raise HTTPException(404)
    bookable = showtime.status == "scheduled" and showtime.starts_at > now and showtime.movie.archived_at is None
    others = showtime_service.list_showtimes(db, movie_id=showtime.movie_id, upcoming_only=True, now=now)
    seat_map = showtime_service.get_seat_map(db, showtime.id) if bookable else None
    free = set(seat_map.available_labels) if seat_map else set()
    by_day = {}
    for option in others:
        by_day.setdefault(option.starts_at.date(), []).append(option)
    days = [(day, next((s for s in items if s.available_count), items[0])) for day, items in by_day.items()]
    selected_day = showtime.starts_at.date() if showtime.starts_at.date() in by_day else next(iter(by_day), None)
    return render(
        request, "cinema/book.html", days=days, selected_day=selected_day, times=by_day.get(selected_day, []),
        page_url=f"/book/{showtime_id}", active="showtimes", status_code=status, today=now.date(),
        showtime=showtime, options=others, seat_map=seat_map, bookable=bookable,
        error=error, name=name, preselected=[x for x in chosen if x in free],
        max_seats=settings.max_seats_per_booking,
        snacks=snack_service.list_snacks(db, available_only=True), quantities=quantities or {},
        max_quantity=snack_service.MAX_QUANTITY,
    )


@router.get("/preview/seat-map")
def old_preview(showtime: Optional[int] = None):
    """The former preview address now opens real booking."""
    return RedirectResponse(f"/book/{showtime}" if showtime else "/book", status_code=303)


@router.get("/book")
def book_next(db: Session = Depends(get_db)):
    upcoming = showtime_service.list_showtimes(db, upcoming_only=True, now=now_local())
    first = next((s for s in upcoming if s.available_count > 0), None)
    return RedirectResponse(f"/book/{first.id}" if first else "/showtimes", status_code=303)


@router.get("/book/{showtime_id}")
def book(showtime_id: int, request: Request, db: Session = Depends(get_db)):
    return booking_page(request, db, showtime_id)


@router.post("/book/{showtime_id}")
def confirm(showtime_id: int, request: Request, customer_name: str = Form(""),
            seat: List[str] = Form(default=[]),
            snack_id: List[int] = Form(default=[]), snack_qty: List[str] = Form(default=[]), db: Session = Depends(get_db)):
    same_origin(request)
    quantities = {i: int(q) if q.isdecimal() and len(q) < 4 else 0 for i, q in zip(snack_id, snack_qty)}
    try:
        booking = booking_service.create_booking(
            db, showtime_id=showtime_id, customer_name=customer_name, seat_labels=seat, snacks=quantities)
    except ServiceError as exc:
        db.rollback()
        return booking_page(request, db, showtime_id, error=exc, name=customer_name, chosen=seat,
                            quantities=quantities, status=409 if exc.code.startswith(("seats", "show", "snack_un")) else 422)
    return RedirectResponse(
        f"/tickets/{booking.booking_reference}?key={booking_service.ticket_key(booking)}&new=1",
        status_code=303)


def owned_booking(db, reference, key):
    booking = booking_service.find_by_reference(db, reference)
    if booking is None or key != booking_service.ticket_key(booking):
        raise HTTPException(404)
    return booking


def ticket_page(request, db, booking, *, error=None, status=200):
    code = segno.make_qr(booking.booking_reference, error="m")
    qr = code.svg_inline(scale=6, border=4, dark="#000", light="#fff", omitsize=True)
    qr_rows = ["".join("1" if dot else "0" for dot in row) for row in code.matrix]
    return render(
        request, "cinema/ticket.html", active="my-booking", status_code=status, today=now_local().date(),
        booking=booking, showtime=booking.showtime, movie=booking.showtime.movie, qr=qr, qr_rows=qr_rows, error=error,
        page_url=f"/tickets/{booking.booking_reference}?key={booking_service.ticket_key(booking)}",
        key=booking_service.ticket_key(booking), is_new="new" in request.query_params,
        cancellable=booking_service.can_cancel(booking),
        deadline=booking_service.cancellation_deadline(booking),
    )


@router.get("/tickets/{reference}")
def ticket(reference: str, request: Request, key: str = "", db: Session = Depends(get_db)):
    return ticket_page(request, db, owned_booking(db, reference, key))


@router.post("/tickets/{reference}/cancel")
def cancel(reference: str, request: Request, key: str = Form(""), db: Session = Depends(get_db)):
    same_origin(request)
    booking = owned_booking(db, reference, key)
    try:
        booking_service.cancel_booking(db, booking.id)
    except ServiceError as exc:
        db.rollback()
        return ticket_page(request, db, booking, error=exc, status=409)
    return RedirectResponse(f"/tickets/{booking.booking_reference}?key={key}", status_code=303)


@router.get("/my-booking")
def find_form(request: Request):
    return render(request, "cinema/find_booking.html", active="my-booking", reference="", name="", missing=False)


@router.post("/my-booking")
def find(request: Request, reference: str = Form(""), customer_name: str = Form(""),
         db: Session = Depends(get_db)):
    same_origin(request)
    booking = booking_service.find_by_reference(db, reference)
    if booking is None or not booking_service.names_match(booking, customer_name):
        return render(request, "cinema/find_booking.html", active="my-booking", status_code=404,
                      reference=reference, name=customer_name, missing=True, page_url="/my-booking")
    return RedirectResponse(
        f"/tickets/{booking.booking_reference}?key={booking_service.ticket_key(booking)}", status_code=303)
