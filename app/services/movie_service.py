"""
movie_service.py — قواعد عمل الأفلام.

القواعد (مأخوذة من data_store.py في v0.2 ومطوّرة):
  - العنوان مطلوب ويُقصّ من المسافات.                      (v0.2: "Movie title is required.")
  - لا يُسمح بعنوانين متطابقين مهما اختلفت حالة الأحرف.   (v0.2: Avatar = avatar)
  - النوع اختياري؛ إذا تُرك فارغاً يصبح "Unspecified".      (v0.2: نفس القيمة)
  - المدة رقم صحيح بين الحد الأدنى والأقصى في config.py.   (جديدة)
  - مسارات الصور اختيارية ويجب أن تكون نسبية وآمنة.         (جديدة)
"""

from datetime import datetime
from typing import List, Optional

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.artwork import validate_asset_path
import re
from uuid import uuid4

from app.config import settings
from app.models import Movie
from app.models.showtime import Showtime
from app.services import catalog_service
from app.services.errors import ConflictError, InvalidDataError, NotFoundError
from app.timeutils import now_local


def _optional_text(value: Optional[str], field: str, max_length: int) -> Optional[str]:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    if len(cleaned) > max_length:
        raise InvalidDataError(f"{field} must be at most {max_length} characters.")
    return cleaned


def find_movie_by_title(session: Session, title: str) -> Optional[Movie]:
    """بحث عن فيلم بالعنوان بدون حساسية لحالة الأحرف (يعمل أيضاً للأحرف غير الإنجليزية)."""
    key = title.strip().casefold()
    for movie in session.scalars(select(Movie)):
        if movie.title.casefold() == key:
            return movie
    return None


def create_movie(
    session: Session,
    *,
    title: str,
    duration_minutes: int,
    genre: Optional[str] = None,
    description: Optional[str] = None,
    age_rating: Optional[str] = None,
    poster_path: Optional[str] = None,
    backdrop_path: Optional[str] = None,
    now: Optional[datetime] = None,
) -> Movie:
    title = (title or "").strip()
    if not title:
        raise InvalidDataError("Movie title is required.")
    if len(title) > settings.max_title_length:
        raise InvalidDataError(f"Movie title must be at most {settings.max_title_length} characters.")

    genre = _optional_text(genre, "Genre", 60) or settings.default_genre
    description = _optional_text(description, "Description", 5000)
    age_rating = _optional_text(age_rating, "Age rating", 10)

    if (
        isinstance(duration_minutes, bool)
        or not isinstance(duration_minutes, int)
        or not settings.min_movie_duration_minutes <= duration_minutes <= settings.max_movie_duration_minutes
    ):
        raise InvalidDataError(
            "Duration must be a whole number of minutes between "
            f"{settings.min_movie_duration_minutes} and {settings.max_movie_duration_minutes}."
        )

    try:
        poster_path = validate_asset_path(poster_path)
        backdrop_path = validate_asset_path(backdrop_path)
    except ValueError as exc:
        raise InvalidDataError(f"Artwork path {exc}.") from exc

    if find_movie_by_title(session, title) is not None:
        raise ConflictError(f"Movie '{title}' already exists.")

    movie = Movie(
        title=title,
        genre=genre,
        description=description,
        duration_minutes=duration_minutes,
        age_rating=age_rating,
        poster_path=poster_path,
        backdrop_path=backdrop_path,
        created_at=now or now_local(),
    )
    session.add(movie)
    try:
        session.commit()
    except IntegrityError:  # خط الدفاع الثاني: الفهرس الفريد في القاعدة
        session.rollback()
        raise ConflictError(f"Movie '{title}' already exists.")
    return movie


def get_movie(session: Session, movie_id: int) -> Movie:
    movie = session.get(Movie, movie_id)
    if movie is None:
        raise NotFoundError("Movie not found.")
    return movie


def list_movies(session: Session, *, archived: Optional[bool] = False) -> List[Movie]:
    """archived: False = active films, True = archived only, None = all."""
    statement = select(Movie).order_by(func.lower(Movie.title), Movie.id)
    if archived is not None:
        statement = statement.where(Movie.archived_at.is_not(None) if archived else Movie.archived_at.is_(None))
    return list(session.scalars(statement))


def save_movie(session: Session, movie: Optional[Movie], values: dict, images: dict, image_root) -> Movie:
    """إضافة أو تعديل من لوحة الإدارة. الصور الجديدة تُحفظ بأسماء فريدة ولا تستبدل القديمة."""
    title = values.get("title", "")
    if not title or len(title) > settings.max_title_length:
        raise InvalidDataError("Enter an English title (200 characters at most).")
    other = find_movie_by_title(session, title)
    if other is not None and other is not movie:
        raise ConflictError(f"Movie '{title}' already exists.")
    try:
        minutes = int(values.get("duration_minutes", ""))
    except ValueError:
        minutes = 0
    if not settings.min_movie_duration_minutes <= minutes <= settings.max_movie_duration_minutes:
        raise InvalidDataError("Duration must be between 1 and 600 minutes.")
    limits = {"title_ar": 200, "description": 5000, "description_ar": 5000,
              "age_rating": 10, "director": 120, "cast_names": 1000}
    data = {k: _optional_text(values.get(k), k, n) for k, n in limits.items()}
    data.update(title=title, duration_minutes=minutes,
                genre=_optional_text(values.get("genre"), "Genre", 60) or settings.default_genre)
    for kind, image in images.items():
        if image is not None:
            name = f"{kind}s/upload-{uuid4().hex}.jpg"
            (image_root / name).parent.mkdir(parents=True, exist_ok=True)
            image.thumbnail((2400, 2400))
            image.save(image_root / name, "JPEG", quality=88)
            data[f"{kind}_path"] = name
    for key in ("focus_d", "focus_m"):
        value = values.get(key, "")
        data[key] = value if re.fullmatch(r"(100|\d{1,2})% (100|\d{1,2})%", value) else None
    for key in ("zoom_d", "zoom_m"):
        value = values.get(key, "")
        data[key] = min(200, max(100, int(value))) if value.isdecimal() else None
    # Untouched defaults stay empty, so saving a movie does not pin positioning it never had.
    if movie is not None:
        for key, kind in (("focus_d", "desktop"), ("focus_m", "mobile")):
            if getattr(movie, key) is None and data[key] == movie.focus(kind):
                data[key] = None
        for key in ("zoom_d", "zoom_m"):
            if getattr(movie, key) is None and data[key] == 100:
                data[key] = None
    # Featuring adds to the list on screen; it never replaces it. A new film is featured only if ticked.
    wanted = bool(values.get("featured")) and (movie is None or movie.archived_at is None)
    if movie is None or (wanted and movie.featured_order is None):
        pinned = catalog_service.pin_featured(session, now_local())
    else:
        pinned = []
    order = values.get("featured_order", "")
    if not wanted:
        data["featured_order"] = None
    elif order.isdecimal() and len(order) < 5:
        data["featured_order"] = int(order)
    else:
        current = [m.featured_order for m in session.scalars(select(Movie)) if m.featured_order is not None]
        data["featured_order"] = (movie.featured_order if movie is not None and movie.featured_order is not None
                                  else max(current + [m.featured_order for m in pinned], default=0) + 1)
    if movie is None:
        movie = Movie(created_at=now_local())
        session.add(movie)
    for key, value in data.items():
        setattr(movie, key, value)
    session.commit()
    return movie


def removal_impact(session: Session, movie: Movie) -> dict:
    """What depends on this film, shown before removing it."""
    showtimes = list(session.scalars(select(Showtime).where(Showtime.movie_id == movie.id)))
    now = now_local()
    bookings = [b for s in showtimes for b in s.bookings] if showtimes else []
    return {"showtimes": len(showtimes), "bookings": len(bookings),
            "upcoming": sum(1 for s in showtimes if s.status == "scheduled" and s.starts_at > now)}


def delete_movie(session: Session, movie: Movie) -> None:
    """Only for a film nothing refers to. Image files are left on disk."""
    if session.scalar(select(Showtime.id).where(Showtime.movie_id == movie.id).limit(1)):
        raise ConflictError("This film has showtimes or bookings, so it can only be archived.")
    session.delete(movie)
    session.commit()


def set_archived(session: Session, movie: Movie, archived: bool) -> None:
    movie.archived_at = now_local() if archived else None
    if archived:
        movie.featured_order = None
    session.commit()
