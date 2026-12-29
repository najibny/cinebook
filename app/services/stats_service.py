"""
stats_service.py — بيانات لوحة القيادة (Dashboard) من السجلات الحقيقية.

لا توجد أرقام ثابتة: كل قيمة تُحسب من قاعدة البيانات عند الطلب.

تعريف كل مؤشر:
  total_movies           عدد الأفلام المسجلة.
  todays_showtimes       عدد العروض الفعّالة (غير الملغاة) التي يقع وقت بدايتها في تاريخ اليوم المحلي
                         (سواء بدأت أم لم تبدأ بعد).
  total_bookings         كل الحجوزات التي أُنشئت يوماً (مؤكدة + ملغاة).
  confirmed_bookings     الحجوزات المؤكدة فقط.
  cancelled_bookings     الحجوزات الملغاة فقط.
  active_reserved_seats  المقاعد المحجوزة فعلياً (لم تُحرَّر) في عروض فعّالة لم تبدأ بعد.
  revenue_cents          مجموع total_cents للحجوزات **المؤكدة** فقط (الملغاة مستثناة) بالسنت.
  featured_movie         "الفيلم المميّز" = الفيلم الذي لديه أكبر عدد من المقاعد المحجوزة في عروضه
                         القادمة؛ وعند التساوي (أو عدم وجود حجوزات) الأقرب موعداً. لا يوجد حقل "مميز"
                         يدوي في هذه المرحلة؛ القيمة مشتقة من البيانات. None إذا لا توجد عروض قادمة.
  upcoming_showtimes     أقرب العروض الفعّالة القادمة (الحد الافتراضي 6).
  recent_bookings        آخر الحجوزات إنشاءً (مؤكدة أو ملغاة) (الحد الافتراضي 6).
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Dict, List, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.config import settings
from app.models import Booking, BookingStatus, Movie, ReservedSeat, Showtime, ShowtimeStatus
from app.timeutils import now_local


@dataclass
class DashboardStats:
    total_movies: int
    todays_showtimes: int
    total_bookings: int
    confirmed_bookings: int
    cancelled_bookings: int
    active_reserved_seats: int
    revenue_cents: int
    currency: str


@dataclass
class FeaturedMovieInfo:
    movie: Movie
    upcoming_showtimes: int
    active_reserved_seats: int
    next_starts_at: datetime


@dataclass
class DashboardData:
    stats: DashboardStats
    featured_movie: Optional[FeaturedMovieInfo]
    upcoming_showtimes: List[Showtime]
    recent_bookings: List[Booking]


def _upcoming_scheduled(session: Session, now: datetime) -> List[Showtime]:
    return list(
        session.scalars(
            select(Showtime)
            .options(
                selectinload(Showtime.movie),
                selectinload(Showtime.room),
                selectinload(Showtime.reserved_seats),
            )
            .where(Showtime.status == ShowtimeStatus.SCHEDULED.value, Showtime.starts_at > now)
            .order_by(Showtime.starts_at, Showtime.id)
        )
    )


def _pick_featured(upcoming: List[Showtime]) -> Optional[FeaturedMovieInfo]:
    per_movie: Dict[int, FeaturedMovieInfo] = {}
    for showtime in upcoming:
        info = per_movie.get(showtime.movie_id)
        if info is None:
            per_movie[showtime.movie_id] = FeaturedMovieInfo(
                movie=showtime.movie,
                upcoming_showtimes=1,
                active_reserved_seats=showtime.reserved_count,
                next_starts_at=showtime.starts_at,  # القائمة مرتبة، فأول ظهور هو الأقرب
            )
        else:
            info.upcoming_showtimes += 1
            info.active_reserved_seats += showtime.reserved_count
    if not per_movie:
        return None
    return min(
        per_movie.values(),
        key=lambda i: (-i.active_reserved_seats, i.next_starts_at, i.movie.title.casefold()),
    )


def get_dashboard(
    session: Session,
    *,
    now: Optional[datetime] = None,
    upcoming_limit: int = 6,
    recent_limit: int = 6,
) -> DashboardData:
    now = now or now_local()
    day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    day_end = day_start + timedelta(days=1)

    total_movies = session.scalar(select(func.count(Movie.id)).where(Movie.archived_at.is_(None))) or 0
    todays_showtimes = session.scalar(
        select(func.count(Showtime.id)).where(
            Showtime.status == ShowtimeStatus.SCHEDULED.value,
            Showtime.starts_at >= day_start,
            Showtime.starts_at < day_end,
        )
    ) or 0

    status_counts = dict(session.execute(select(Booking.status, func.count(Booking.id)).group_by(Booking.status)).all())
    confirmed = status_counts.get(BookingStatus.CONFIRMED.value, 0)
    cancelled = status_counts.get(BookingStatus.CANCELLED.value, 0)

    active_reserved = session.scalar(
        select(func.count(ReservedSeat.id))
        .join(Showtime, ReservedSeat.showtime_id == Showtime.id)
        .where(
            ReservedSeat.released_at.is_(None),
            Showtime.status == ShowtimeStatus.SCHEDULED.value,
            Showtime.starts_at > now,
        )
    ) or 0

    revenue = session.scalar(
        select(func.coalesce(func.sum(Booking.total_cents), 0)).where(
            Booking.status == BookingStatus.CONFIRMED.value
        )
    ) or 0

    upcoming = _upcoming_scheduled(session, now)
    recent = list(
        session.scalars(
            select(Booking)
            .options(
                selectinload(Booking.seats),
                selectinload(Booking.showtime).selectinload(Showtime.movie),
                selectinload(Booking.showtime).selectinload(Showtime.room),
            )
            .order_by(Booking.created_at.desc(), Booking.id.desc())
            .limit(recent_limit)
        )
    )

    return DashboardData(
        stats=DashboardStats(
            total_movies=total_movies,
            todays_showtimes=todays_showtimes,
            total_bookings=confirmed + cancelled,
            confirmed_bookings=confirmed,
            cancelled_bookings=cancelled,
            active_reserved_seats=active_reserved,
            revenue_cents=int(revenue),
            currency=settings.currency,
        ),
        featured_movie=_pick_featured(upcoming),
        upcoming_showtimes=upcoming[:upcoming_limit],
        recent_bookings=recent,
    )
