"""اختبارات العروض: الإنشاء، حساب وقت الانشغال، التعارض، وخريطة المقاعد."""

import unittest
from datetime import datetime, timedelta, timezone

import web_support  # noqa: F401
from web_support import NOW, SHOW_START, BackendTestCase

from app.config import settings
from app.models import ShowtimeStatus
from app.services import showtime_service
from app.services.errors import ConflictError, InvalidDataError, NotFoundError
from app.timeutils import app_timezone


class TestCreateShowtime(BackendTestCase):
    def setUp(self):
        super().setUp()
        self.movie = self.make_movie("Film 100", 100)
        self.room = self.make_room("Room A")

    def test_create_valid_showtime(self):
        """6) إنشاء عرض."""
        showtime = self.make_showtime(self.movie, self.room, SHOW_START, 1500)
        self.assertIsNotNone(showtime.id)
        self.assertEqual(showtime.status, ShowtimeStatus.SCHEDULED.value)
        self.assertEqual(showtime.ticket_price_cents, 1500)
        self.assertEqual(showtime.movie_title, "Film 100")
        self.assertEqual(showtime.room_name, "Room A")

    def test_occupied_time_includes_movie_duration_and_cleaning(self):
        showtime = self.make_showtime(self.movie, self.room, SHOW_START)
        self.assertEqual(showtime.ends_at, SHOW_START + timedelta(minutes=100))
        self.assertEqual(
            showtime.occupied_until,
            SHOW_START + timedelta(minutes=100 + settings.cleaning_interval_minutes),
        )
        self.assertEqual(showtime.occupied_until, datetime(2030, 6, 16, 19, 55))

    def test_unknown_movie_or_room_rejected(self):
        with self.assertRaises(NotFoundError):
            showtime_service.create_showtime(
                self.session, movie_id=999, room_id=self.room.id, starts_at=SHOW_START, ticket_price_cents=1000)
        with self.assertRaises(NotFoundError):
            showtime_service.create_showtime(
                self.session, movie_id=self.movie.id, room_id=999, starts_at=SHOW_START, ticket_price_cents=1000)

    def test_invalid_price_rejected(self):
        for bad in [0, -1, "10", None, True, 10.5]:
            with self.subTest(price=repr(bad)):
                with self.assertRaises(InvalidDataError):
                    self.make_showtime(self.movie, self.room, SHOW_START, bad)

    def test_invalid_start_time_rejected(self):
        with self.assertRaises(InvalidDataError):
            self.make_showtime(self.movie, self.room, "2030-06-16 18:00")

    def test_timezone_aware_input_is_converted_to_app_time(self):
        aware = datetime(2030, 6, 16, 16, 0, tzinfo=timezone.utc)
        expected = aware.astimezone(app_timezone()).replace(tzinfo=None)
        showtime = self.make_showtime(self.movie, self.room, aware)
        self.assertEqual(showtime.starts_at, expected)


class TestShowtimeConflicts(BackendTestCase):
    """موجود عرض 18:00 لفيلم 100 دقيقة ← الصالة مشغولة حتى 19:55 (بعد التنظيف 15 دقيقة)."""

    def setUp(self):
        super().setUp()
        self.movie = self.make_movie("Film 100", 100)
        self.room = self.make_room("Room A")
        self.other_room = self.make_room("Room B")
        self.existing = self.make_showtime(self.movie, self.room, datetime(2030, 6, 16, 18, 0))

    def try_create(self, starts_at, room=None, movie=None):
        return self.make_showtime(movie or self.movie, room or self.room, starts_at)

    def test_overlapping_showtimes_in_same_room_are_rejected(self):
        """7) رفض العروض المتداخلة."""
        for start in [
            datetime(2030, 6, 16, 18, 0),    # نفس الوقت
            datetime(2030, 6, 16, 19, 0),    # أثناء العرض
            datetime(2030, 6, 16, 17, 0),    # عرض جديد ينتهي (18:55) بعد بداية الموجود
            datetime(2030, 6, 16, 19, 40),   # بعد نهاية الفيلم 19:40 لكن أثناء التنظيف
            datetime(2030, 6, 16, 19, 54),   # قبل نهاية التنظيف بدقيقة
        ]:
            with self.subTest(start=start):
                with self.assertRaises(ConflictError):
                    self.try_create(start)

    def test_conflict_message_mentions_the_blocking_showtime(self):
        with self.assertRaises(ConflictError) as ctx:
            self.try_create(datetime(2030, 6, 16, 19, 0))
        self.assertIn("Film 100", ctx.exception.message)
        self.assertIn("19:55", ctx.exception.message)

    def test_showtime_starting_exactly_when_cleaning_ends_is_allowed(self):
        showtime = self.try_create(datetime(2030, 6, 16, 19, 55))
        self.assertIsNotNone(showtime.id)

    def test_showtime_ending_exactly_when_next_begins_is_allowed(self):
        # جديد 16:05 → ينتهي إشغاله 18:00 بالضبط (100 + 15 دقيقة) وهذا لا يتعارض مع بداية 18:00
        showtime = self.try_create(datetime(2030, 6, 16, 16, 5))
        self.assertIsNotNone(showtime.id)
        with self.assertRaises(ConflictError):
            self.try_create(datetime(2030, 6, 16, 16, 6))

    def test_overlapping_showtimes_in_different_rooms_are_allowed(self):
        """8) صالة أخرى في نفس الوقت مسموحة."""
        showtime = self.try_create(datetime(2030, 6, 16, 18, 0), room=self.other_room)
        self.assertIsNotNone(showtime.id)

    def test_cancelled_showtimes_are_ignored(self):
        self.existing.status = ShowtimeStatus.CANCELLED.value
        self.session.commit()
        showtime = self.try_create(datetime(2030, 6, 16, 18, 30))
        self.assertIsNotNone(showtime.id)

    def test_very_long_earlier_showtime_still_blocks(self):
        """عرض طويل جداً (600 دقيقة) بدأ صباحاً يجب أن يمنع عرضاً مسائياً في نفس الصالة."""
        long_movie = self.make_movie("Marathon", settings.max_movie_duration_minutes)
        long_room = self.make_room("Room C")
        self.make_showtime(long_movie, long_room, datetime(2030, 6, 16, 8, 0))   # مشغولة حتى 18:15
        with self.assertRaises(ConflictError):
            self.make_showtime(self.movie, long_room, datetime(2030, 6, 16, 17, 0))
        self.assertIsNotNone(self.make_showtime(self.movie, long_room, datetime(2030, 6, 16, 18, 15)).id)

    def test_new_showtime_must_not_run_into_a_later_one(self):
        # الموجود 18:00. عرض جديد 16:30 يشغل الصالة حتى 18:25 فيتعارض.
        with self.assertRaises(ConflictError):
            self.try_create(datetime(2030, 6, 16, 16, 30))


class TestShowtimeQueries(BackendTestCase):
    def setUp(self):
        super().setUp()
        self.movie_a = self.make_movie("A Film", 90)
        self.movie_b = self.make_movie("B Film", 90)
        self.room1 = self.make_room("Room 1")
        self.room2 = self.make_room("Room 2")
        self.s_past = self.make_showtime(self.movie_a, self.room1, datetime(2030, 6, 14, 18, 0))
        self.s_a1 = self.make_showtime(self.movie_a, self.room1, datetime(2030, 6, 16, 18, 0))
        self.s_b2 = self.make_showtime(self.movie_b, self.room2, datetime(2030, 6, 16, 20, 0))

    def ids(self, items):
        return [s.id for s in items]

    def test_list_is_sorted_and_filterable(self):
        everything = showtime_service.list_showtimes(self.session)
        self.assertEqual(self.ids(everything), [self.s_past.id, self.s_a1.id, self.s_b2.id])
        by_movie = showtime_service.list_showtimes(self.session, movie_id=self.movie_b.id)
        self.assertEqual(self.ids(by_movie), [self.s_b2.id])
        by_room = showtime_service.list_showtimes(self.session, room_id=self.room1.id)
        self.assertEqual(self.ids(by_room), [self.s_past.id, self.s_a1.id])

    def test_upcoming_only_excludes_started_showtimes(self):
        upcoming = showtime_service.list_showtimes(self.session, upcoming_only=True, now=NOW)
        self.assertEqual(self.ids(upcoming), [self.s_a1.id, self.s_b2.id])


class TestSeatMap(BackendTestCase):
    def setUp(self):
        super().setUp()
        self.movie = self.make_movie("Film", 100)
        self.room = self.make_room("Room A", rows=3, per_row=4)   # 12 مقعداً
        self.showtime = self.make_showtime(self.movie, self.room)

    def test_new_showtime_has_all_seats_available(self):
        seat_map = showtime_service.get_seat_map(self.session, self.showtime.id)
        self.assertEqual((seat_map.total_seats, seat_map.reserved_count, seat_map.available_count), (12, 0, 12))
        self.assertEqual(len(seat_map.seats), 12)
        self.assertTrue(all(seat.status == "available" for seat in seat_map.seats))

    def test_reserved_seats_are_reported(self):
        self.book(self.showtime, ["A1", "B3"])
        seat_map = showtime_service.get_seat_map(self.session, self.showtime.id)
        self.assertEqual(seat_map.reserved_labels, ["A1", "B3"])
        self.assertEqual(seat_map.reserved_count, 2)
        self.assertEqual(seat_map.available_count, 10)
        self.assertNotIn("A1", seat_map.available_labels)
        statuses = {seat.label: seat.status for seat in seat_map.seats}
        self.assertEqual((statuses["A1"], statuses["A2"], statuses["B3"]), ("reserved", "available", "reserved"))

    def test_unknown_showtime(self):
        with self.assertRaises(NotFoundError):
            showtime_service.get_seat_map(self.session, 12345)


if __name__ == "__main__":
    unittest.main(verbosity=2)
