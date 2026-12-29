"""
templating.py — إعداد قوالب Jinja2 ودوال التنسيق المشتركة للواجهة.

المسؤولية: كل ما يخص "كيف تُعرض البيانات" (سعر بالدولار، مدة بالساعات، تسمية اليوم)
في مكان واحد، حتى لا تحتوي القوالب على منطق. أما "قواعد الحجز" فمكانها services/ فقط.
"""

import time as _time
from datetime import date, datetime
from typing import Any, Dict, Optional

from fastapi import Request
from fastapi.responses import HTMLResponse
from starlette.datastructures import URL
from fastapi.templating import Jinja2Templates

from app.artwork import artwork_badge, artwork_focus, resolve_static_url
from app.i18n import lang, localize, phrase, t
from app.config import settings
from app.services.catalog_service import MovieListing, availability_state

templates = Jinja2Templates(directory=str(settings.templates_dir))

_CURRENCY_SYMBOLS = {"USD": "$", "EUR": "€", "GBP": "£"}
_ASSET_VERSION = str(int(_time.time()))   # يمنع تخزين CSS/JS القديم في المتصفح أثناء التطوير


def money(cents: Optional[int]) -> str:
    if cents is None:
        return "—"
    symbol = _CURRENCY_SYMBOLS.get(settings.currency)
    amount = f"{cents / 100:,.2f}"
    return f"{symbol}{amount}" if symbol else f"{settings.currency} {amount}"


def duration(minutes: Optional[int]) -> str:
    if not minutes:
        return ""
    hours, rest = divmod(minutes, 60)
    return f"{hours}h {rest:02d}m" if hours else f"{rest}m"


def time_label(value: datetime) -> str:
    return f"{value:%H:%M}"


def day_label(value: date, today: date, *, short: bool = False) -> str:
    if isinstance(value, datetime):
        value = value.date()
    delta = (value - today).days
    if delta == 0:
        return "Today"
    if delta == 1:
        return "Tomorrow"
    return f"{value:%a} {value.day} {value:%b}" if not short else f"{value:%a %d}"


templates.env.filters.update(money=money, duration=duration, time_label=time_label, day_label=day_label)
templates.env.globals.update(
    static=lambda path: f"/static/{path}",   # مسار نسبي (لا يعتمد على ترويسة Host)
    settings=settings,
    artwork_url=resolve_static_url,
    artwork_focus=artwork_focus,
    artwork_badge=artwork_badge,
    availability_state=availability_state,
    t=t,
    get_lang=lang.get,
    asset_v=_ASSET_VERSION,
)


def render(request: Request, template: str, *, active: str = "", status_code: int = 200, **context: Any) -> HTMLResponse:
    context.setdefault("active", active)
    here = URL(context.get("page_url") or (request.url.path + (f"?{request.url.query}" if request.url.query else "")))
    there = here.include_query_params(lang="en" if lang.get() == "ar" else "ar")
    context["lang_url"] = f"{there.path}?{there.query}"
    response = templates.TemplateResponse(request, template, context, status_code=status_code)
    if lang.get() == "ar":
        response = HTMLResponse(localize(response.body.decode()), status_code=status_code)
    return response


def hero_payload(listing: MovieListing, today: date) -> Dict[str, Any]:
    """بيانات فيلم الـ Hero بصيغة JSON يستخدمها hero.js عند تبديل الفيلم (كلها من قاعدة البيانات)."""
    movie = listing.movie
    nxt = listing.next_showtime
    next_info = None
    if nxt is not None:
        next_info = {
            "when": f"{day_label(nxt.starts_at, today)} · {time_label(nxt.starts_at)}",
            "room": nxt.room.name,
            "price": money(nxt.ticket_price_cents),
            "seats": nxt.available_count,
            "more": max(listing.upcoming_count - 1, 0),
        }
    if next_info:
        next_info["when"] = phrase(next_info["when"])
    return {
        "id": movie.id,
        "title": movie.display_title,
        "genre": phrase(movie.genre),
        "duration": phrase(duration(movie.duration_minutes)),
        "age": movie.age_rating,
        "description": movie.display_description,
        "backdrop": listing.backdrop_url,
        "poster": listing.poster_url,
        "zoomDesktop": movie.zoom("desktop"),
        "zoomMobile": movie.zoom("mobile"),
        "focusDesktop": movie.focus("desktop"),
        "focusMobile": movie.focus("mobile"),
        "badge": artwork_badge(movie.poster_path, movie.backdrop_path),
        "detailsUrl": f"/movies/{movie.id}",
        "bookUrl": f"/movies/{movie.id}#showtimes",
        "next": next_info,
        "bookable": any(s.available_count > 0 for s in listing.upcoming),
        "palette": movie.id % 4,
    }
