"""
models — جداول قاعدة البيانات (طبقة البيانات).

استيراد كل النماذج هنا ضروري ليعرفها SQLAlchemy قبل إنشاء الجداول.

مخطط العلاقات المختصر:
    Movie ─1───N─ Showtime ─N───1─ CinemaRoom
                     │1
                     ├──N─ Booking ─1───N─ ReservedSeat
                     └──N─────────────────┘ (ReservedSeat يرتبط بالعرض والحجز)
"""

from app.models.movie import Movie
from app.models.room import CinemaRoom, RoomType
from app.models.showtime import Showtime, ShowtimeStatus
from app.models.booking import Booking, BookingStatus, ReservedSeat
from app.models.snack import BookingSnack, Snack

__all__ = [
    "Movie",
    "CinemaRoom",
    "RoomType",
    "Showtime",
    "ShowtimeStatus",
    "Booking",
    "BookingStatus",
    "ReservedSeat",
    "Snack",
    "BookingSnack",
]
