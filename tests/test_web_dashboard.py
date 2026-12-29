"""اختبارات بيانات لوحة القيادة: كل رقم يُشتق من السجلات، والملغاة مستثناة من الإيراد."""

import unittest
from datetime import datetime, timedelta

import web_support  # noqa: F401
from web_support import NOW, BackendTestCase

from app.models import ShowtimeStatus
from app.services import booking_service, stats_service


class TestDashboardEmpty(BackendTestCase):
    def test_empty_database_gives_zeros_and_no_featured_movie(self):
        data = stats_service.get_dashboard(self.session, now=NOW)
        stats = data.stats
        self.assertEqual(
            (stats.total_movies, stats.todays_showtimes, stats.total_bookings, stats.confirmed_bookings,
             stats.cancelled_bookings, stats.active_reserved_seats, stats.revenue_cents),
            (0, 0, 0, 0, 0, 0, 0),
        )
        self.assertEqual(stats.currency, "USD")
        self.assertIsNone(data.featured_movie)
        self.assertEqual((data.upcoming_showtimes, data.recent_bookings), ([], []))


class TestDashboardWithData(BackendTestCase):
    def setUp(self):
        super().setUp()
        self.alpha = self.make_movie("Alpha", 100)
        self.beta = self.make_movie("Beta", 100)
        self.room = self.make_room("Room A", rows=5, per_row=8)
        self.past_today = self.make_showtime(self.alpha, self.room, datetime(2030, 6, 15, 9, 0), 1000)
        self.evening = self.make_showtime(self.alpha, self.room, datetime(2030, 6, 15, 18, 0), 1000)
        self.tomorrow = self.make_showtime(self.beta, self.room, datetime(2030, 6, 16, 18, 0), 1000)

        t = lambda minutes: NOW + timedelta(minutes=minutes)
        self.b1 = self.book(self.past_today, ["A1", "A2"], now=datetime(2030, 6, 15, 8, 0))   # 2000 (عرض انتهى)
        self.b2 = self.book(self.evening, ["A1"], now=t(0))                                    # 1000
        self.b3 = self.book(self.tomorrow, ["A1", "A2", "A3"], now=t(5))                       # 3000
        self.b4 = self.book(self.tomorrow, ["B1"], now=t(10))                                  # 1000 ثم يُلغى
        booking_service.cancel_booking(self.session, self.b4.id, now=t(20))

    def dashboard(self):
        return stats_service.get_dashboard(self.session, now=NOW)

    def test_counts_come_from_records(self):
        stats = self.dashboard().stats
        self.assertEqual(stats.total_movies, 2)
        self.assertEqual(stats.todays_showtimes, 2)          # 09:00 و 18:00 بتاريخ اليوم (الماضي محسوب)
        self.assertEqual((stats.total_bookings, stats.confirmed_bookings, stats.cancelled_bookings), (4, 3, 1))

    def test_revenue_excludes_cancelled_bookings(self):
        self.assertEqual(self.dashboard().stats.revenue_cents, 2000 + 1000 + 3000)

    def test_active_reserved_seats_are_upcoming_and_not_released(self):
        # القادمة: A1 مساء اليوم (1) + A1..A3 غداً (3). مستثنى: عرض انتهى، ومقعد B1 المحرَّر.
        self.assertEqual(self.dashboard().stats.active_reserved_seats, 4)

    def test_cancelled_showtimes_are_not_counted_today(self):
        self.evening.status = ShowtimeStatus.CANCELLED.value
        self.session.commit()
        data = self.dashboard()
        self.assertEqual(data.stats.todays_showtimes, 1)
        self.assertEqual([s.id for s in data.upcoming_showtimes], [self.tomorrow.id])

    def test_upcoming_showtimes_are_future_sorted_and_limited(self):
        data = stats_service.get_dashboard(self.session, now=NOW, upcoming_limit=1)
        self.assertEqual([s.id for s in data.upcoming_showtimes], [self.evening.id])
        full = self.dashboard()
        self.assertEqual([s.id for s in full.upcoming_showtimes], [self.evening.id, self.tomorrow.id])
        self.assertEqual(full.upcoming_showtimes[1].reserved_count, 3)

    def test_recent_bookings_newest_first(self):
        ids = [b.id for b in self.dashboard().recent_bookings]
        self.assertEqual(ids, [self.b4.id, self.b3.id, self.b2.id, self.b1.id])

    def test_featured_movie_has_most_reserved_upcoming_seats(self):
        featured = self.dashboard().featured_movie
        self.assertEqual(featured.movie.title, "Beta")           # 3 مقاعد مقابل 1 لـ Alpha
        self.assertEqual((featured.upcoming_showtimes, featured.active_reserved_seats), (1, 3))

    def test_featured_movie_tie_goes_to_the_earliest_showtime(self):
        booking_service.cancel_booking(self.session, self.b3.id, now=NOW + timedelta(minutes=30))
        # الآن: Alpha لديه مقعد واحد، Beta صفر → Alpha
        self.assertEqual(self.dashboard().featured_movie.movie.title, "Alpha")
        booking_service.cancel_booking(self.session, self.b2.id, now=NOW + timedelta(minutes=31))
        # الآن الاثنان صفر مقاعد → الأقرب موعداً (Alpha مساء اليوم)
        self.assertEqual(self.dashboard().featured_movie.movie.title, "Alpha")

    def test_no_featured_movie_when_only_past_showtimes(self):
        later = datetime(2030, 7, 1, 12, 0)
        data = stats_service.get_dashboard(self.session, now=later)
        self.assertIsNone(data.featured_movie)
        self.assertEqual(data.upcoming_showtimes, [])
        self.assertEqual(data.stats.active_reserved_seats, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
