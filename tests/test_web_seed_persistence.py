"""اختبارات البيانات التجريبية (قابلية التكرار) واستمرارية البيانات في ملف SQLite."""

import sys
import unittest
from datetime import datetime
from pathlib import Path

import web_support  # noqa: F401
from web_support import BackendTestCase

from sqlalchemy import func, select

from app.database import create_db_engine, create_session_factory, init_db
from app.models import Booking, BookingStatus, CinemaRoom, Movie, ReservedSeat, Showtime
from app.services import booking_service, movie_service, showtime_service

from scripts.seed_demo import seed_demo_data

SEED_NOW = datetime(2030, 1, 10, 15, 0)    # الساعة 15:00: عروض ما قبل ذلك اليوم تُتخطّى


def counts(session):
    return {
        "movies": session.scalar(select(func.count(Movie.id))),
        "rooms": session.scalar(select(func.count(CinemaRoom.id))),
        "showtimes": session.scalar(select(func.count(Showtime.id))),
        "bookings": session.scalar(select(func.count(Booking.id))),
        "seats": session.scalar(select(func.count(ReservedSeat.id))),
    }


class TestSeedData(BackendTestCase):

    def test_seed_creates_a_rich_demo_dataset(self):
        report = seed_demo_data(self.session, now=SEED_NOW)
        total = counts(self.session)
        self.assertGreaterEqual(total["movies"], 8)
        self.assertGreaterEqual(total["rooms"], 3)
        self.assertGreater(total["showtimes"], 10)
        self.assertGreater(total["bookings"], 3)
        self.assertEqual(report.bookings_cancelled, 1)
        genres = {m.genre for m in movie_service.list_movies(self.session)}
        self.assertGreaterEqual(len(genres), 5)
        movie = movie_service.list_movies(self.session)[0]
        self.assertTrue(movie.description and movie.poster_path and movie.backdrop_path)

    def test_seeded_showtimes_are_all_in_the_future(self):
        seed_demo_data(self.session, now=SEED_NOW)
        showtimes = showtime_service.list_showtimes(self.session)
        self.assertTrue(all(s.starts_at > SEED_NOW for s in showtimes))

    def test_seed_has_a_mix_of_occupied_and_available_seats(self):
        seed_demo_data(self.session, now=SEED_NOW)
        showtimes = showtime_service.list_showtimes(self.session)
        self.assertTrue(any(s.reserved_count > 0 and s.available_count > 0 for s in showtimes))
        self.assertTrue(any(s.reserved_count == 0 for s in showtimes))

    def test_seed_includes_a_cancelled_booking_with_history(self):
        seed_demo_data(self.session, now=SEED_NOW)
        cancelled = booking_service.list_bookings(self.session, status="cancelled")
        self.assertEqual(len(cancelled), 1)
        self.assertTrue(cancelled[0].seat_labels)
        self.assertTrue(all(seat.released_at is not None for seat in cancelled[0].seats))

    def test_seed_is_repeatable_without_duplicates(self):
        """19) تكرار البيانات التجريبية لا ينشئ سجلات مكررة."""
        seed_demo_data(self.session, now=SEED_NOW)
        before = counts(self.session)
        second = seed_demo_data(self.session, now=SEED_NOW)
        self.assertEqual(counts(self.session), before)
        self.assertEqual(
            (second.movies_created, second.rooms_created, second.showtimes_created,
             second.bookings_created, second.bookings_cancelled),
            (0, 0, 0, 0, 0),
        )
        seed_demo_data(self.session, now=SEED_NOW)       # ثالثة للتأكد
        self.assertEqual(counts(self.session), before)

    def test_seed_does_not_erase_existing_data(self):
        mine = self.make_movie("My Own Film", 90)
        room = self.make_room("My Room")
        showtime = self.make_showtime(mine, room, datetime(2030, 1, 20, 12, 0))
        booking = self.book(showtime, ["A1"], now=SEED_NOW)
        seed_demo_data(self.session, now=SEED_NOW)
        self.assertIsNotNone(movie_service.find_movie_by_title(self.session, "My Own Film"))
        self.session.refresh(booking)
        self.assertEqual(booking.status, BookingStatus.CONFIRMED.value)
        self.assertEqual(booking.seat_labels, ["A1"])


class TestPersistence(BackendTestCase):

    def test_data_survives_closing_and_reopening_the_database(self):
        """20) الاستمرارية: البيانات تبقى بعد إغلاق الاتصال وإعادة فتح الملف (محاكاة إعادة تشغيل التطبيق)."""
        movie = self.make_movie("Persistent Film", 100)
        room = self.make_room("Room P")
        showtime = self.make_showtime(movie, room)
        booking = self.book(showtime, ["A1", "A2"])
        reference = booking.booking_reference
        self.session.close()
        self.engine.dispose()                                   # "إغلاق التطبيق"

        engine2 = create_db_engine(self.database_url)           # "تشغيل جديد" على نفس الملف
        self.addCleanup(engine2.dispose)
        init_db(engine2)                                        # لا يمسح البيانات الموجودة
        with create_session_factory(engine2)() as session2:
            self.assertEqual([m.title for m in movie_service.list_movies(session2)], ["Persistent Film"])
            reloaded = booking_service.list_bookings(session2)
            self.assertEqual(len(reloaded), 1)
            self.assertEqual(reloaded[0].booking_reference, reference)
            self.assertEqual(reloaded[0].seat_labels, ["A1", "A2"])
            self.assertEqual(reloaded[0].total_cents, 3000)

    def test_database_file_is_created_on_disk(self):
        self.assertTrue((Path(self.tmpdir) / "test.db").is_file())

    def test_init_db_is_idempotent(self):
        self.make_movie("Keep Me", 100)
        init_db(self.engine)
        init_db(self.engine)
        self.assertEqual(len(movie_service.list_movies(self.session)), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
