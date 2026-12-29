"""schemas/movie.py — بيانات الأفلام عبر الـ API."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, computed_field

from app.artwork import resolve_static_url


class MovieCreate(BaseModel):
    title: str
    duration_minutes: int
    genre: Optional[str] = None
    description: Optional[str] = None
    age_rating: Optional[str] = None
    poster_path: Optional[str] = None
    backdrop_path: Optional[str] = None


class MovieRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    genre: str
    description: Optional[str]
    duration_minutes: int
    age_rating: Optional[str]
    poster_path: Optional[str]
    backdrop_path: Optional[str]
    created_at: datetime

    @computed_field  # رابط الملصق إن كان الملف موجوداً فعلاً، وإلا None (تعرض الواجهة صورة بديلة)
    @property
    def poster_url(self) -> Optional[str]:
        return resolve_static_url(self.poster_path)

    @computed_field
    @property
    def backdrop_url(self) -> Optional[str]:
        return resolve_static_url(self.backdrop_path)
