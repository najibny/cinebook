"""schemas/dashboard.py — بيانات لوحة القيادة (تعريف كل مؤشر في services/stats_service.py)."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict

from app.schemas.booking import BookingRead
from app.schemas.movie import MovieRead
from app.schemas.showtime import ShowtimeRead


class DashboardStatsRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    total_movies: int
    todays_showtimes: int
    total_bookings: int
    confirmed_bookings: int
    cancelled_bookings: int
    active_reserved_seats: int
    revenue_cents: int
    currency: str


class FeaturedMovieRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    movie: MovieRead
    upcoming_showtimes: int
    active_reserved_seats: int
    next_starts_at: datetime


class DashboardRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    stats: DashboardStatsRead
    featured_movie: Optional[FeaturedMovieRead]
    upcoming_showtimes: List[ShowtimeRead]
    recent_bookings: List[BookingRead]
