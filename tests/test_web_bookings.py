"""اختبارات الحجز والإلغاء (أهم قواعد العمل) + ضمانات قاعدة البيانات."""

import re
import unittest
from datetime import datetime, timedelta
from unittest import mock

import web_support  # noqa: F401
from web_support import NOW, SHOW_START, BackendTestCase

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.config import settings
from app.models import Booking, BookingStatus, ReservedSeat, Showtime, ShowtimeStatus
from app.services import booking_service, showtime_service
from app.services.errors import ConflictError, InvalidDataError, NotFoundError


class BookingTestCase(BackendTestCase):
    def setUp(self):
        super().setUp()
        self.movie = self.make_movie("Film", 100)
        self.room = self.make_room("Room A", rows=5, per_row=8)       # 40 مقعداً
        self.showtime = self.make_showtime(self.movie, self.room, SHOW_START, price=1500)

    def booking_count(self):
        return len(self.session.scalars(select(Booking)).all())

    def seat_map(self):
        return showtime_service.get_seat_map(self.session, self.showtime.id)


class TestCreateBooking(BookingTestCase):

    def test_create_valid_booking(self):
        """10) إنشاء حجز صحيح."""
        booking = self.book(self.showtime, ["A1", "A2"], customer="  Ali  ")
        self.assertEqual(booking.status, BookingStatus.CONFIRMED.value)
        self.assertEqual(booking.customer_name, "Ali")
        self.assertEqual(booking.seat_labels, ["A1", "A2"])
        self.assertEqual(booking.seat_count, 2)
        self.assertEqual(booking.movie_title, "Film")
        self.assertIsNone(booking.cancelled_at)
        self.assertEqual(self.seat_map().reserved_labels, ["A1", "A2"])

    def test_reference_is_readable_and_unique(self):
        refs = set()
        for seat_number in range(1, 9):
            booking = self.book(self.showtime, [f"B{seat_number}"])
            self.assertRegex(booking.booking_reference, r"^CB-[A-HJKMNP-Z2-9]{6}$")
            refs.add(booking.booking_reference)
        self.assertEqual(len(refs), 8)

    def test_seat_labels_are_normalized(self):
        booking = self.book(self.showtime, [" a1", "b2 "])
        self.assertEqual(booking.seat_labels, ["A1", "B2"])

    def test_customer_name_is_required(self):
        for bad in ["", "   ", None]:
            with self.subTest(name=repr(bad)):
                with self.assertRaises(InvalidDataError):
                    self.book(self.showtime, ["A1"], customer=bad)
        self.assertEqual(self.booking_count(), 0)

    def test_invalid_seat_labels_are_rejected(self):
        """11) مقاعد غير صالحة (شكل خاطئ أو خارج أبعاد الصالة)."""
        for bad in ["A0", "A9", "F1", "Z99", "AA1", "1A", "A-1", "A 1", ""]:
            with self.subTest(label=repr(bad)):
                with self.assertRaises(InvalidDataError):
                    self.book(self.showtime, [bad])
        self.assertEqual(self.booking_count(), 0)

    def test_unicode_lookalike_digits_are_rejected_without_crashing(self):
        """
        اختبار انحدار (Regression) لثغرة v0.2: في data_store.py القديم كان الإدخال "²" يمرّ من isdigit()
        ثم ينهار int() بخطأ ValueError. هنا تُقبل الأرقام الإنجليزية 0-9 فقط، وما سواها يُرفض برسالة طبيعية.
        """
        for bad in ["A²", "A٣", "A１", "A\u00b3", "²"]:
            with self.subTest(label=repr(bad)):
                with self.assertRaises(InvalidDataError):
                    self.book(self.showtime, [bad])
        self.assertEqual(self.booking_count(), 0)

    def test_non_text_and_non_list_seats_rejected(self):
        for bad in [[1, 2], [None], "A1", None]:
            with self.subTest(seats=repr(bad)):
                with self.assertRaises(InvalidDataError):
                    self.book(self.showtime, bad)

    def test_at_least_one_seat_is_required(self):
        with self.assertRaises(InvalidDataError):
            self.book(self.showtime, [])

    def test_duplicate_seats_in_one_request_are_rejected(self):
        """12) مقاعد مكررة داخل نفس الطلب (حتى لو اختلفت حالة الأحرف)."""
        for seats in (["A1", "A1"], ["A1", "a1", "A2"]):
            with self.subTest(seats=seats):
                with self.assertRaises(InvalidDataError) as ctx:
                    self.book(self.showtime, seats)
                self.assertIn("Duplicate", ctx.exception.message)
        self.assertEqual(self.booking_count(), 0)

    def test_seat_limit_per_booking(self):
        """14) حد 10 مقاعد."""
        ten = [f"A{n}" for n in range(1, 9)] + ["B1", "B2"]
        self.assertEqual(self.book(self.showtime, ten).seat_count, settings.max_seats_per_booking)
        eleven = [f"C{n}" for n in range(1, 9)] + ["D1", "D2", "D3"]
        with self.assertRaises(InvalidDataError) as ctx:
            self.book(self.showtime, eleven)
        self.assertIn("at most 10", ctx.exception.message)
        self.assertEqual(self.booking_count(), 1)

    def test_already_reserved_seats_are_rejected(self):
        """13) مقعد محجوز مسبقاً."""
        self.book(self.showtime, ["A1", "A2"])
        with self.assertRaises(ConflictError) as ctx:
            self.book(self.showtime, ["A2", "A3"], customer="Sara")
        self.assertIn("A2", ctx.exception.message)

    def test_booking_is_all_or_nothing(self):
        """الذرّية: إذا فشل مقعد واحد لا يُحجز أي مقعد من الطلب."""
        self.book(self.showtime, ["A2"])
        with self.assertRaises(ConflictError):
            self.book(self.showtime, ["A1", "A2", "A3"], customer="Sara")
        self.assertEqual(self.booking_count(), 1)
        self.assertEqual(self.seat_map().reserved_labels, ["A2"])   # A1 و A3 لم تُحجز

    def test_same_seat_in_different_showtimes_is_fine(self):
        other = self.make_showtime(self.movie, self.room, SHOW_START + timedelta(days=1))
        self.book(self.showtime, ["A1"])
        self.assertEqual(self.book(other, ["A1"]).seat_labels, ["A1"])

    def test_price_calculation_uses_integer_cents(self):
        """15) حساب السعر."""
        booking = self.book(self.showtime, ["A1", "A2", "A3"])
        self.assertEqual(booking.total_cents, 3 * 1500)
        self.assertIsInstance(booking.total_cents, int)
        self.assertEqual([seat.price_cents for seat in booking.seats], [1500, 1500, 1500])
        self.assertEqual(self.book(self.showtime, ["B1"]).total_cents, 1500)

    def test_unknown_showtime(self):
        with self.assertRaises(NotFoundError):
            booking_service.create_booking(
                self.session, showtime_id=999, customer_name="Ali", seat_labels=["A1"], now=NOW)

    def test_past_or_started_showtime_cannot_be_booked(self):
        for now in [SHOW_START, SHOW_START + timedelta(minutes=1)]:
            with self.subTest(now=now):
                with self.assertRaises(ConflictError) as ctx:
                    self.book(self.showtime, ["A1"], now=now)
                self.assertIn("future", ctx.exception.message)

    def test_cancelled_showtime_cannot_be_booked(self):
        self.showtime.status = ShowtimeStatus.CANCELLED.value
        self.session.commit()
        with self.assertRaises(ConflictError):
            self.book(self.showtime, ["A1"])


class TestDatabaseGuarantees(BookingTestCase):

    def test_database_blocks_duplicate_active_reservation(self):
        """الضمان النهائي: الفهرس الجزئي يرفض مقعدين فعّالين متطابقين حتى لو تجاوزنا الخدمة."""
        booking = self.book(self.showtime, ["A1"])
        self.session.add(ReservedSeat(
            booking_id=booking.id, showtime_id=self.showtime.id, seat_label="A1", price_cents=1500))
        with self.assertRaises(IntegrityError):
            self.session.commit()
        self.session.rollback()

    def test_race_condition_is_reported_as_seat_conflict(self):
        """نحاكي طلبين متزامنين: فحص الخدمة يمرّ خطأً لكن القاعدة ترفض الحفظ، فتظهر رسالة مفهومة."""
        self.book(self.showtime, ["A1"])
        real_lookup = booking_service._find_taken_seats
        calls = []

        def fake_lookup(session, showtime_id, labels):
            calls.append(1)
            return set() if len(calls) == 1 else real_lookup(session, showtime_id, labels)

        with mock.patch.object(booking_service, "_find_taken_seats", side_effect=fake_lookup):
            with self.assertRaises(ConflictError) as ctx:
                self.book(self.showtime, ["A1"], customer="Sara")
        self.assertIn("A1", ctx.exception.message)
        self.assertEqual(self.booking_count(), 1)       # لم يُحفظ شيء
        self.assertEqual(len(self.session.scalars(select(ReservedSeat)).all()), 1)

    def test_foreign_keys_are_enforced(self):
        self.session.add(Showtime(movie_id=9999, room_id=self.room.id, starts_at=SHOW_START, ticket_price_cents=1000))
        with self.assertRaises(IntegrityError):
            self.session.commit()
        self.session.rollback()

    def test_cancelled_at_must_match_status(self):
        booking = self.book(self.showtime, ["A1"])
        booking.status = BookingStatus.CANCELLED.value    # بدون cancelled_at → مخالف للقيد
        with self.assertRaises(IntegrityError):
            self.session.commit()
        self.session.rollback()


class TestCancellation(BookingTestCase):

    def test_cancel_booking_releases_seats_and_keeps_history(self):
        """16) إلغاء حجز."""
        booking = self.book(self.showtime, ["A1", "A2"])
        cancelled = booking_service.cancel_booking(self.session, booking.id, now=NOW)
        self.assertEqual(cancelled.status, BookingStatus.CANCELLED.value)
        self.assertEqual(cancelled.cancelled_at, NOW)
        self.assertTrue(all(seat.released_at == NOW for seat in cancelled.seats))
        # السجل التاريخي محفوظ
        self.assertEqual(cancelled.seat_labels, ["A1", "A2"])
        self.assertEqual(cancelled.total_cents, 3000)
        self.assertEqual(cancelled.customer_name, "Ali")

    def test_seats_become_available_after_cancellation(self):
        """17) المقاعد المتاحة بعد الإلغاء، ويمكن إعادة حجزها."""
        booking = self.book(self.showtime, ["A1", "A2"])
        self.assertEqual(self.seat_map().reserved_labels, ["A1", "A2"])
        booking_service.cancel_booking(self.session, booking.id, now=NOW)
        seat_map = self.seat_map()
        self.assertEqual(seat_map.reserved_labels, [])
        self.assertEqual(seat_map.available_count, 40)
        again = self.book(self.showtime, ["A1", "A2"], customer="Sara")
        self.assertEqual(again.status, BookingStatus.CONFIRMED.value)
        self.assertEqual(self.seat_map().reserved_labels, ["A1", "A2"])

    def test_historical_totals_do_not_change_when_price_changes(self):
        """18) تثبيت السعر وقت الحجز."""
        old = self.book(self.showtime, ["A1", "A2"])
        self.assertEqual(old.total_cents, 3000)
        self.showtime.ticket_price_cents = 5000
        self.session.commit()
        self.session.refresh(old)
        self.assertEqual(old.total_cents, 3000)
        self.assertEqual([seat.price_cents for seat in old.seats], [1500, 1500])
        new = self.book(self.showtime, ["B1", "B2"], customer="Sara")
        self.assertEqual(new.total_cents, 10000)

    def test_repeated_cancellation_is_rejected_consistently(self):
        booking = self.book(self.showtime, ["A1"])
        booking_service.cancel_booking(self.session, booking.id, now=NOW)
        with self.assertRaises(ConflictError) as ctx:
            booking_service.cancel_booking(self.session, booking.id, now=NOW + timedelta(minutes=5))
        self.assertIn("already cancelled", ctx.exception.message)
        self.session.refresh(booking)
        self.assertEqual(booking.cancelled_at, NOW)       # لم يتغير وقت الإلغاء الأول

    def test_cancellation_deadline_policy(self):
        """سياسة الإلغاء: مسموح حتى ساعتين قبل العرض (شاملة)، ومرفوض بعدها."""
        deadline = SHOW_START - timedelta(hours=settings.cancellation_deadline_hours)
        on_time = self.book(self.showtime, ["A1"])
        late = self.book(self.showtime, ["A2"], customer="Sara")

        booking_service.cancel_booking(self.session, on_time.id, now=deadline)           # بالضبط على الحد
        with self.assertRaises(ConflictError):
            booking_service.cancel_booking(self.session, late.id, now=deadline + timedelta(minutes=1))
        with self.assertRaises(ConflictError):
            booking_service.cancel_booking(self.session, late.id, now=SHOW_START + timedelta(hours=1))
        self.session.refresh(late)
        self.assertEqual(late.status, BookingStatus.CONFIRMED.value)
        self.assertEqual(self.seat_map().reserved_labels, ["A2"])      # مقعد المتأخر ما زال محجوزاً

    def test_cancel_unknown_booking(self):
        with self.assertRaises(NotFoundError):
            booking_service.cancel_booking(self.session, 777, now=NOW)


class TestBookingQueries(BookingTestCase):
    def test_filters_and_order(self):
        first = self.book(self.showtime, ["A1"], now=NOW)
        second = self.book(self.showtime, ["A2"], now=NOW + timedelta(minutes=5))
        booking_service.cancel_booking(self.session, first.id, now=NOW + timedelta(minutes=10))

        everything = booking_service.list_bookings(self.session)
        self.assertEqual([b.id for b in everything], [second.id, first.id])         # الأحدث أولاً
        cancelled = booking_service.list_bookings(self.session, status="cancelled")
        self.assertEqual([b.id for b in cancelled], [first.id])
        self.assertEqual(cancelled[0].seat_labels, ["A1"])                           # تفاصيل الملغى محفوظة
        self.assertEqual(
            [b.id for b in booking_service.list_bookings(self.session, showtime_id=self.showtime.id)],
            [second.id, first.id],
        )

    def test_invalid_status_filter(self):
        with self.assertRaises(InvalidDataError):
            booking_service.list_bookings(self.session, status="pending")


if __name__ == "__main__":
    unittest.main(verbosity=2)
