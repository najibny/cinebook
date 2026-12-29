"""Booking → digital ticket → reception check-in, cancellation, and the database upgrade."""
import json
import shutil
import sqlite3
import unittest
from datetime import datetime, timedelta
from pathlib import Path

import web_support
from web_support import NOW, SHOW_START, BackendTestCase, make_temp_database_url

import segno
from fastapi.testclient import TestClient

from app.database import create_db_engine, init_db
from app.main import create_app
from app.services import booking_service, movie_service, room_service, showtime_service
from app.services.errors import ConflictError
from app.timeutils import now_local


class TestAdmissionRules(BackendTestCase):
    def setUp(self):
        super().setUp()
        self.show = self.make_showtime(self.make_movie(), self.make_room())
        self.booking = self.book(self.show, ["A1", "A2"])
        self.ref = self.booking.booking_reference

    def test_check_in_is_stored_once_and_keeps_the_booking_status(self):
        at = SHOW_START - timedelta(minutes=20)
        done = booking_service.check_in(self.session, self.ref.lower().replace("-", " "), now=at)
        self.assertEqual((done.status, done.checked_in_at), ("confirmed", at))
        with self.assertRaises(ConflictError) as error:
            booking_service.check_in(self.session, self.ref, now=at)
        self.assertEqual(error.exception.code, "checked_in")
        with self.assertRaises(ConflictError):
            booking_service.cancel_booking(self.session, done.id, now=NOW)

    def test_wrong_day_ended_and_cancelled_tickets_are_refused(self):
        for when, code in [(NOW, "other_day"), (SHOW_START + timedelta(hours=5), "ended")]:
            with self.assertRaises(ConflictError) as error:
                booking_service.check_in(self.session, self.ref, now=when)
            self.assertEqual(error.exception.code, code)
        booking_service.cancel_booking(self.session, self.booking.id, now=NOW)
        with self.assertRaises(ConflictError) as error:
            booking_service.check_in(self.session, self.ref, now=SHOW_START)
        self.assertEqual(error.exception.code, "cancelled")
        self.assertEqual(self.book(self.show, ["A1"]).seat_labels, ["A1"])   # seat released
        self.assertEqual(booking_service.get_booking(self.session, self.booking.id).seat_labels, ["A1", "A2"])


class TestWebJourney(unittest.TestCase):
    def setUp(self):
        self.tmpdir, self.url = make_temp_database_url()
        self.addCleanup(shutil.rmtree, self.tmpdir, ignore_errors=True)
        self.client = TestClient(create_app(self.url))
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)
        self.db = self.client.app.state.session_factory()
        self.addCleanup(self.db.close)
        self.movie = movie_service.create_movie(self.db, title="Long Film", duration_minutes=100)
        self.movie.title_ar = "فيلم طويل"
        self.room = room_service.create_room(self.db, name="Hall", row_count=3, seats_per_row=5)
        self.later = self.show(now_local() + timedelta(days=3))

    def show(self, start):
        return showtime_service.create_showtime(
            self.db, movie_id=self.movie.id, room_id=self.room.id, starts_at=start, ticket_price_cents=1100)

    def book(self, seats, name="Maya Test", showtime=None):
        return self.client.post(f"/book/{(showtime or self.later).id}",
                                data={"customer_name": name, "seat": seats}, follow_redirects=False)

    def test_book_view_find_and_cancel(self):
        response = self.book(["A1", "A2"])
        self.assertEqual(response.status_code, 303)
        ticket = self.client.get(response.headers["location"]).text
        booking = booking_service.list_bookings(self.db)[0]
        for text in [booking.booking_reference, "Maya Test", "Long Film", "A1, A2", "$22.00", "<svg", "Hall"]:
            self.assertIn(text, ticket)
        # A full-size QR (21 modules + 4 border each side), not a Micro QR that scanners reject
        self.assertIn('viewBox="0 0 174 174"', ticket)
        self.assertEqual(self.client.get(f"/tickets/{booking.booking_reference}").status_code, 404)

        wrong = self.client.post("/my-booking", data={"reference": booking.booking_reference, "customer_name": "Else"})
        self.assertEqual(wrong.status_code, 404)
        found = self.client.post("/my-booking", data={"reference": booking.booking_reference,
                                                      "customer_name": " maya  TEST "}, follow_redirects=False)
        self.assertEqual(found.status_code, 303)

        cancelled = self.client.post(f"/tickets/{booking.booking_reference}/cancel",
                                     data={"key": booking_service.ticket_key(booking)})
        self.assertIn("not valid for entry", cancelled.text)
        self.assertEqual(self.book(["A1"]).status_code, 303)

    def test_taken_seat_and_bad_input_give_clear_messages(self):
        self.book(["B1"])
        taken = self.book(["B1", "B2"], name="Second")
        self.assertEqual(taken.status_code, 409)
        self.assertIn("just taken", taken.text)
        self.assertIn('data-preselected="B2"', taken.text)
        self.assertEqual(self.book([], name="x").status_code, 422)
        self.assertEqual(self.book(["C1"], name="  ").status_code, 422)
        self.assertEqual(len(booking_service.list_bookings(self.db)), 1)

    def test_past_and_cancelled_showtimes_cannot_be_booked(self):
        past = self.show(now_local() - timedelta(days=2))
        self.later.status = "cancelled"
        self.db.commit()
        for showtime in (past, self.later):
            self.assertEqual(self.book(["A1"], showtime=showtime).status_code, 409)
            self.assertNotIn("data-seatmap", self.client.get(f"/book/{showtime.id}").text)
        self.assertEqual(self.client.get("/api/showtimes?upcoming_only=true").json(), [])

    def test_reception_lookup_and_check_in(self):
        start = now_local() - timedelta(minutes=10)
        show = self.show(start)
        booking = booking_service.create_booking(
            self.db, showtime_id=show.id, customer_name="Door Guest", seat_labels=["C3"],
            now=start - timedelta(days=1))
        ref = booking.booking_reference
        page = self.client.get("/reception", params={"ref": ref}).text
        self.assertIn('action="/reception/check-in"', page)
        done = self.client.post("/reception/check-in", data={"reference": ref})
        self.assertIn("Check-in successful", done.text)
        again = self.client.post("/reception/check-in", data={"reference": ref})
        self.assertEqual(again.status_code, 409)
        self.assertIn("Already checked in", again.text)
        self.assertIn("No booking exists", self.client.get("/reception?ref=CB-ZZZZZZ").text)
        self.assertEqual(self.client.post("/reception/check-in", data={"reference": "nope"}).status_code, 404)

    def test_arabic_pages_keep_user_text_and_query_string(self):
        location = self.book(["A3"], name="May").headers["location"]
        html = self.client.get(location + "&lang=ar").text
        self.assertIn('dir="rtl"', html)
        self.assertIn("فيلم طويل", html)
        self.assertIn(">May</bdi>", html)          # a name is never translated as a month
        self.assertIn("رقم الحجز", html)
        self.assertIn("key=", html.split('class="lang-switch"')[1][:200])


class TestTicketDownloadData(TestWebJourney.__bases__[0]):
    setUp, show, book = TestWebJourney.setUp, TestWebJourney.show, TestWebJourney.book

    def data(self, html):
        return json.loads(html.split('id="ticket-data">')[1].split("</script>")[0])

    def test_image_data_is_the_saved_booking_and_cancelled_tickets_carry_no_qr(self):
        location = self.book(["A1", "A2"]).headers["location"]
        booking = booking_service.list_bookings(self.db)[0]
        data = self.data(self.client.get(location).text)
        self.assertEqual(data["reference"], booking.booking_reference)
        self.assertIn(["Seats", "A1, A2"], data["fields"])
        expected = segno.make_qr(booking.booking_reference, error="m").matrix
        self.assertEqual(data["qr"], ["".join("1" if d else "0" for d in row) for row in expected])

        booking_service.cancel_booking(self.db, booking.id)
        cancelled = self.data(self.client.get(location).text)
        self.assertEqual((cancelled["state"], cancelled["qr"]), ("cancelled", []))

    def test_language_link_on_a_post_result_page_stays_openable(self):
        self.book(["B1"])
        page = self.book(["B1"], name="Second").text
        link = page.split('class="lang-switch" href="')[1].split('"')[0]
        self.assertEqual(self.client.get(link.replace("&amp;", "&")).status_code, 200)
        refused = self.client.post("/reception/check-in", data={"reference": "CB-ZZZZZZ"}).text
        link = refused.split('class="lang-switch" href="')[1].split('"')[0]
        self.assertEqual(self.client.get(link.replace("&amp;", "&")).status_code, 200)

    def test_admin_list_form_and_schedule_filters(self):
        listing = self.client.get("/administration/movies").text
        self.assertNotIn('name="title"', listing)
        self.assertIn('name="title"', self.client.get("/administration/movies?new=1").text)
        day = self.later.starts_at.date().isoformat()
        self.assertIn("Long Film", self.client.get(f"/administration/showtimes?day={day}").text.split('class="filters"')[1].split('class="rows"')[1])
        self.assertIn("No showtimes match", self.client.get("/administration/showtimes?when=past").text)


class TestUpgradeExistingDatabase(unittest.TestCase):
    def test_column_is_added_after_a_backup_and_rows_are_kept(self):
        tmpdir, url = make_temp_database_url()
        self.addCleanup(shutil.rmtree, tmpdir, ignore_errors=True)
        engine = create_db_engine(url)
        self.addCleanup(engine.dispose)
        init_db(engine)
        path = Path(tmpdir) / "test.db"
        with sqlite3.connect(path) as raw:
            raw.execute("ALTER TABLE bookings DROP COLUMN checked_in_at")
        raw.close()
        init_db(engine)
        init_db(engine)     # second start: no new backup
        with sqlite3.connect(path) as raw:
            self.assertIn("checked_in_at", [c[1] for c in raw.execute("PRAGMA table_info(bookings)")])
        raw.close()
        self.assertEqual(len(list((Path(tmpdir) / "backups").glob("*.db"))), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
