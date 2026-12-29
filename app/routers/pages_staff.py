"""
pages_staff.py — هياكل مساحات عمل الموظفين (معاينة للتخطيط فقط في Phase 3).

/reception       الاستقبال: يعرض عروض اليوم الحقيقية، وبقية الميزات موسومة "Planned".
/administration  الإدارة: يعرض مؤشرات حقيقية من stats_service، وبقية الميزات موسومة "Planned".
لا تُعرض أي ميزة غير منفّذة كأنها تعمل.
"""

from datetime import timedelta
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app import auth
from app.routers.deps import get_db
from app.routers.pages_booking import same_origin
from app.services import booking_service, showtime_service, snack_service, stats_service
from app.services.errors import ServiceError
from app.templating import render
from app.timeutils import now_local

router = APIRouter(include_in_schema=False)


def login_page(request, role, error="", status=200):
    role = role if role in auth.ROLES else auth.ADMIN
    response = render(request, "staff_login.html", role=role, error=error, status_code=status,
                      page_url=f"/staff/login?role={role}")
    response.headers["Cache-Control"] = "no-store"
    return response


@router.get("/staff/login")
def staff_login(request: Request, role: str = auth.ADMIN):
    return login_page(request, role)


@router.post("/staff/login")
def sign_in(request: Request, role: str = Form(""), username: str = Form(""), password: str = Form("")):
    same_origin(request)
    config = request.app.state.auth
    if config is None:
        return login_page(request, role, "Staff sign-in is not configured. See the README.", 503)
    if not auth.check_credentials(config, role, username, password):
        return login_page(request, role, "Incorrect username or password.", 401)
    response = RedirectResponse(f"/{role}", status_code=303)   # role is one of auth.ROLES here
    auth.start_session(request, response, role)
    return response


@router.post("/staff/logout")
def sign_out(request: Request):
    same_origin(request)
    role = auth.current_role(request) or auth.ADMIN
    response = RedirectResponse(f"/staff/login?role={role}", status_code=303)
    auth.end_session(request, response)
    return response


@router.get("/reception")
def reception(request: Request, showtime: int = 0, ref: str = "", done: int = 0, db: Session = Depends(get_db)):
    return reception_page(request, db, showtime, ref, done=bool(done))


def reception_page(request, db, showtime_id=0, ref="", *, done=False, status=200):
    now = now_local()
    day = now.replace(hour=0, minute=0, second=0)
    todays = [s for s in showtime_service.list_showtimes(db)
              if s.status == "scheduled" and day <= s.starts_at < day + timedelta(days=1)]
    selected = next((s for s in todays if s.id == showtime_id), None)
    bookings = booking_service.list_bookings(db, showtime_id=selected.id) if selected else []
    found = booking_service.find_by_reference(db, ref) if ref.strip() else None
    counts = {}
    for s in todays:
        confirmed = [b for b in booking_service.list_bookings(db, showtime_id=s.id) if b.status == "confirmed"]
        counts[s.id] = (len(confirmed), sum(1 for b in confirmed if b.checked_in_at))
    day_bookings = [b for s in todays for b in booking_service.list_bookings(db, showtime_id=s.id)]
    live = [b for b in day_bookings if b.status == "confirmed"]
    stats = [("Bookings today", len(live)), ("Seats booked today", sum(b.seat_count for b in live)),
             ("Checked in today", sum(1 for b in live if b.checked_in_at)),
             ("Upcoming showtimes", sum(1 for s in todays if s.starts_at > now))]
    return render(
        request, "reception/index.html", day_bookings=day_bookings, stats=stats, now=now,
        soon=now + timedelta(minutes=15), keys={b.id: booking_service.ticket_key(b) for b in day_bookings}, active="reception", workspace="reception", today=now.date(),
        status_code=status, todays=todays, counts=counts,
        page_url="/reception?" + urlencode({"ref": ref.strip(), "showtime": showtime_id}), selected=selected, bookings=bookings, ref=ref.strip(),
        found=found, state=booking_service.admission_state(found, now) if found else "",
        collectable=bool(found) and snack_service.can_collect(found, now),
        key=booking_service.ticket_key(found) if found else "", done=done and bool(found and found.checked_in_at),
    )


@router.post("/reception/collect-snacks")
def collect_snacks(request: Request, reference: str = Form(""), showtime: int = Form(0), db: Session = Depends(get_db)):
    same_origin(request)
    booking = booking_service.find_by_reference(db, reference)
    if booking is None:
        return reception_page(request, db, showtime, reference, status=404)
    try:
        snack_service.collect(db, booking)
    except ServiceError:
        db.rollback()
        return reception_page(request, db, showtime, reference, status=409)
    query = urlencode({"ref": booking.booking_reference, "showtime": showtime})
    return RedirectResponse(f"/reception?{query}#result", status_code=303)


@router.post("/reception/check-in")
def check_in(request: Request, reference: str = Form(""), showtime: int = Form(0), db: Session = Depends(get_db)):
    same_origin(request)
    try:
        booking = booking_service.check_in(db, reference)
    except ServiceError as exc:
        db.rollback()
        return reception_page(request, db, showtime, reference, status=404 if exc.code == "not_found" else 409)
    query = urlencode({"ref": booking.booking_reference, "showtime": showtime, "done": 1})
    return RedirectResponse(f"/reception?{query}#result", status_code=303)


@router.get("/administration")
def administration(request: Request, db: Session = Depends(get_db)):
    now = now_local()
    return render(
        request, "administration/index.html", active="administration", workspace="administration",
        today=now.date(), data=stats_service.get_dashboard(db, now=now, upcoming_limit=100000),
    )
