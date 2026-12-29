"""
models/movie.py — جدول الأفلام.

العلاقات:  Movie 1 ──── N Showtime   (الفيلم الواحد له عدة عروض)
قاعدة عدم تكرار العنوان (بغض النظر عن حالة الأحرف) تُفحص في الخدمة، وتُدعَّم بفهرس فريد
على lower(title) في قاعدة البيانات كخط دفاع ثانٍ (يعمل للأحرف الإنجليزية).
"""

from datetime import datetime
from typing import Optional

from sqlalchemy import CheckConstraint, DateTime, Index, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.i18n import lang
from app.artwork import artwork_focus
from app.database import Base
from app.timeutils import now_local


class Movie(Base):
    __tablename__ = "movies"
    __table_args__ = (
        CheckConstraint("duration_minutes > 0", name="ck_movies_duration_positive"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    genre: Mapped[str] = mapped_column(String(60))
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    duration_minutes: Mapped[int]
    age_rating: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    # مسارات نسبية داخل app/static/images/ (انظر app/artwork.py). اختيارية.
    poster_path: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    backdrop_path: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    title_ar: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    description_ar: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    director: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    cast_names: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    focus_d: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    focus_m: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    zoom_d: Mapped[Optional[int]] = mapped_column(nullable=True)
    zoom_m: Mapped[Optional[int]] = mapped_column(nullable=True)
    featured_order: Mapped[Optional[int]] = mapped_column(nullable=True)
    release_year: Mapped[Optional[int]] = mapped_column(nullable=True)
    director_ar: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    cast_names_ar: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # Archived films are hidden from customers; their showtimes and bookings are kept.
    archived_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now_local)

    @property
    def display_title(self) -> str:
        return (lang.get() == "ar" and self.title_ar) or self.title

    @property
    def display_description(self) -> Optional[str]:
        return (lang.get() == "ar" and self.description_ar) or self.description

    @property
    def display_director(self) -> Optional[str]:
        return (lang.get() == "ar" and self.director_ar) or self.director

    @property
    def display_cast(self) -> Optional[str]:
        return (lang.get() == "ar" and self.cast_names_ar) or self.cast_names

    def zoom(self, kind: str) -> float:
        return ((self.zoom_d if kind == "desktop" else self.zoom_m) or 100) / 100

    def focus(self, kind: str) -> str:
        saved = self.focus_d if kind == "desktop" else self.focus_m
        return saved or artwork_focus(self.backdrop_path, kind)

    showtimes: Mapped[list["Showtime"]] = relationship(back_populates="movie")  # noqa: F821


Index("uq_movies_title_nocase", func.lower(Movie.title), unique=True)
