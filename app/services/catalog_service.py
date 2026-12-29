"""
catalog_service.py — بيانات صفحات الزبون (الرئيسية، الأفلام، التفاصيل، العروض).

المسؤولية: تجميع ما تحتاجه الصفحات من النماذج الموجودة (Movie, Showtime ...) دون أي قاعدة جديدة
للحجز. لا نكرر هنا قواعد الحجز؛ هذه الخدمة "قراءة فقط" تجهّز البيانات للعرض.

قرارات العرض (موثّقة):
  - "قيد العرض" (Now Showing) = فيلم له عرض فعّال واحد على الأقل لم يبدأ بعد.
  - ترتيب الأفلام: الأفلام ذات الملصق والخلفية الفعليين أولاً (لأن الأعمال الفنية محور التصميم)،
    والأعمال الموسومة بشارة تنبيه (Fan concept) بعد غيرها دائماً، ثم الأكثر مقاعد محجوزة في عروضها القادمة (نفس تعريف "الفيلم المميز" في stats_service)، ثم العنوان.
  - لا تُعرض أي أرقام إدارية (إيراد...) في صفحات الزبون.
"""

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Dict, List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.artwork import artwork_badge, resolve_static_url
from app.models import Movie, Showtime, ShowtimeStatus


@dataclass
class MovieListing:
    """فيلم + عروضه القادمة (مرتبة زمنياً)."""
    movie: Movie
    upcoming: List[Showtime] = field(default_factory=list)

    @property
    def next_showtime(self) -> Optional[Showtime]:
        return self.upcoming[0] if self.upcoming else None

    @property
    def upcoming_count(self) -> int:
        return len(self.upcoming)

    @property
    def from_price_cents(self) -> Optional[int]:
        return min((s.ticket_price_cents for s in self.upcoming), default=None)

    @property
    def reserved_seats(self) -> int:
        return sum(s.reserved_count for s in self.upcoming)

    @property
    def poster_url(self) -> Optional[str]:
        return resolve_static_url(self.movie.poster_path)

    @property
    def backdrop_url(self) -> Optional[str]:
        return resolve_static_url(self.movie.backdrop_path)

    @property
    def has_artwork(self) -> bool:
        return bool(self.poster_url and self.backdrop_url)


def _upcoming_by_movie(session: Session, now: datetime) -> Dict[int, List[Showtime]]:
    rows = session.scalars(
        select(Showtime)
        .options(
            selectinload(Showtime.movie),
            selectinload(Showtime.room),
            selectinload(Showtime.reserved_seats),
        )
        .where(Showtime.status == ShowtimeStatus.SCHEDULED.value, Showtime.starts_at > now,
               Showtime.movie.has(Movie.archived_at.is_(None)))
        .order_by(Showtime.starts_at, Showtime.id)
    )
    grouped: Dict[int, List[Showtime]] = {}
    for showtime in rows:
        grouped.setdefault(showtime.movie_id, []).append(showtime)
    return grouped


def get_catalog(
    session: Session,
    now: datetime,
    *,
    genre: Optional[str] = None,
    query: Optional[str] = None,
    only_showing: bool = False,
) -> List[MovieListing]:
    grouped = _upcoming_by_movie(session, now)
    listings = [MovieListing(m, grouped.get(m.id, [])) for m in session.scalars(select(Movie).where(Movie.archived_at.is_(None)))]

    if only_showing:
        listings = [l for l in listings if l.upcoming]
    if genre:
        wanted = genre.casefold()   # a film may have several genres: "Drama / Crime"
        listings = [l for l in listings
                    if wanted in (l.movie.genre.casefold(), *(g.casefold() for g in l.movie.genre.split(" / ")))]
    if query:
        needle = query.strip().casefold()
        listings = [l for l in listings
                    if needle in l.movie.title.casefold() or needle in (l.movie.title_ar or "").casefold()]

    listings.sort(
        key=lambda l: (
            0 if l.has_artwork else 1,
            # الأعمال الموسومة (مثل Fan concept) لا تتصدر أبداً: تأتي بعد الأفلام الأخرى مهما كان عدد الحجوزات
            1 if artwork_badge(l.movie.poster_path, l.movie.backdrop_path) else 0,
            0 if l.upcoming else 1,
            -l.reserved_seats,
            l.movie.title.casefold(),
        )
    )
    return listings


def hero_listings(listings: List[MovieListing], limit: int = 6) -> List[MovieListing]:
    """The administrator's featured list (any length); if nobody is featured, an automatic pick."""
    featured = sorted((x for x in listings if x.movie.featured_order is not None),
                      key=lambda x: (x.movie.featured_order, x.movie.id))
    if featured:
        return featured
    with_art = [l for l in listings if l.has_artwork]
    return (with_art or listings)[:limit]


def current_hero(session: Session, now: datetime) -> List[MovieListing]:
    """Exactly what the homepage carousel shows right now."""
    everything = get_catalog(session, now)
    if any(x.movie.featured_order is not None for x in everything):
        return hero_listings(everything)
    return hero_listings([x for x in everything if x.upcoming])


def pin_featured(session: Session, now: datetime) -> List[Movie]:
    """Turn what is on screen into a saved, numbered list, so that a change never replaces it."""
    movies = [x.movie for x in current_hero(session, now)]
    for position, movie in enumerate(movies, 1):
        movie.featured_order = position
    return movies


def change_featured(session: Session, now: datetime, movie: Movie, action: str) -> None:
    """add | remove | up | down"""
    movies = pin_featured(session, now)
    if action == "add" and movie not in movies and movie.archived_at is None:
        movies.append(movie)
    elif action == "remove" and movie in movies:
        movies.remove(movie)
        movie.featured_order = None
    elif action in ("up", "down") and movie in movies:
        i = movies.index(movie)
        j = i + (-1 if action == "up" else 1)
        if 0 <= j < len(movies):
            movies[i], movies[j] = movies[j], movies[i]
    for position, item in enumerate(movies, 1):
        item.featured_order = position
    session.commit()


def list_genres(session: Session) -> List[str]:
    return sorted({g for g in session.scalars(select(Movie.genre).where(Movie.archived_at.is_(None)))}, key=str.casefold)


def genre_chips(session: Session) -> List[str]:
    """Single genres for the public filter buttons."""
    return sorted({g for stored in list_genres(session) for g in stored.split(" / ")}, key=str.casefold)


def todays_showtimes(session: Session, now: datetime, limit: int = 8) -> List[Showtime]:
    """عروض اليوم التي لم تبدأ بعد."""
    day_end = now.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
    return list(
        session.scalars(
            select(Showtime)
            .options(
                selectinload(Showtime.movie),
                selectinload(Showtime.room),
                selectinload(Showtime.reserved_seats),
            )
            .where(
                Showtime.status == ShowtimeStatus.SCHEDULED.value,
                Showtime.starts_at > now,
                Showtime.starts_at < day_end,
                Showtime.movie.has(Movie.archived_at.is_(None)),
            )
            .order_by(Showtime.starts_at, Showtime.id)
            .limit(limit)
        )
    )


def schedule_by_day(
    session: Session, now: datetime, *, days: int = 7, movie_id: Optional[int] = None
) -> List[Tuple[date, List[Showtime]]]:
    """العروض القادمة مجمّعة حسب اليوم (للأيام السبعة القادمة افتراضياً)."""
    horizon = now.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=days)
    statement = (
        select(Showtime)
        .options(
            selectinload(Showtime.movie),
            selectinload(Showtime.room),
            selectinload(Showtime.reserved_seats),
        )
        .where(
            Showtime.movie.has(Movie.archived_at.is_(None)),
            Showtime.status == ShowtimeStatus.SCHEDULED.value,
            Showtime.starts_at > now,
            Showtime.starts_at < horizon,
        )
        .order_by(Showtime.starts_at, Showtime.id)
    )
    if movie_id is not None:
        statement = statement.where(Showtime.movie_id == movie_id)
    groups: Dict[date, List[Showtime]] = {}
    for showtime in session.scalars(statement):
        groups.setdefault(showtime.starts_at.date(), []).append(showtime)
    return sorted(groups.items())


def availability_state(showtime: Showtime) -> str:
    """sold_out | few | ok — عتبة 15% من سعة الصالة للتنبيه 'Almost full' (قرار عرض فقط)."""
    if showtime.available_count <= 0:
        return "sold_out"
    if showtime.available_count <= max(3, round(showtime.total_seats * 0.15)):
        return "few"
    return "ok"
