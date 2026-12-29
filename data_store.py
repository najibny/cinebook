"""
data_store.py
-------------
طبقة البيانات + قواعد التحقق (Validation).

فكرة هندسية (Separation of Concerns):
- هذا الملف لا يعرف شيئاً عن الواجهة الرسومية.
- كل دالة "كتابة" ترجع (success, message) لتعرض الواجهة الرسالة كما هي.
- لاحقاً يمكن استبدال القوائم بملف JSON أو قاعدة بيانات دون تعديل الواجهات.
"""

from typing import List, Tuple

# القوائم المؤقتة (في الذاكرة فقط) - تُفقد عند إغلاق البرنامج
_movies: List[dict] = []
_bookings: List[dict] = []

MAX_SEATS_PER_BOOKING = 10
DEFAULT_GENRE = "Unspecified"


# ---------- الأفلام ----------
def add_movie(title: str, genre: str) -> Tuple[bool, str]:
    title = title.strip()
    genre = genre.strip() or DEFAULT_GENRE

    if not title:
        return False, "Movie title is required."
    if any(m["title"].lower() == title.lower() for m in _movies):
        return False, f"Movie '{title}' already exists."

    _movies.append({"title": title, "genre": genre})
    return True, f"Movie '{title}' added successfully."


def get_movies() -> List[dict]:
    # نرجع نسخة حتى لا تعدّل الواجهات القائمة الأصلية مباشرة
    return list(_movies)


def get_movie_titles() -> List[str]:
    return [m["title"] for m in _movies]


# ---------- الحجوزات ----------
def add_booking(customer: str, movie_title: str, seats_text: str) -> Tuple[bool, str]:
    customer = customer.strip()
    movie_title = movie_title.strip()
    seats_text = seats_text.strip()

    if not customer:
        return False, "Customer name is required."
    if movie_title not in get_movie_titles():
        return False, "Please choose a movie from the list."
    if not seats_text.isdigit():
        return False, "Number of seats must be a whole number."

    seats = int(seats_text)
    if not 1 <= seats <= MAX_SEATS_PER_BOOKING:
        return False, f"Seats must be between 1 and {MAX_SEATS_PER_BOOKING}."

    _bookings.append({"customer": customer, "movie": movie_title, "seats": seats})
    return True, f"Booking for {customer} added successfully."


def get_bookings() -> List[dict]:
    return list(_bookings)
