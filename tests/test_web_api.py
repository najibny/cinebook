"""
اختبارات الـ API الأساسية (FastAPI TestClient) على قاعدة بيانات مؤقتة.

تحتاج حزمة httpx:  pip install -r requirements-dev.txt
"""

import shutil
import unittest
from datetime import timedelta

import web_support  # noqa: F401
from web_support import make_temp_database_url

from fastapi.testclient import TestClient

from app.main import create_app
from app.timeutils import now_local


def future_start(days=3, hour=18):
    return (now_local() + timedelta(days=days)).replace(hour=hour, minute=0, second=0).isoformat()


class ApiTestCase(unittest.TestCase):
    def setUp(self):
        self.tmpdir, self.database_url = make_temp_database_url()
        self.addCleanup(shutil.rmtree, self.tmpdir, ignore_errors=True)
        self.open_client()

    def open_client(self):
        # "with TestClient" يشغّل lifespan (تهيئة الجداول) ويغلقه عند الخروج (يغلق المحرك)
        self.client = TestClient(create_app(self.database_url))
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)

    def post_movie(self, title="Api Film", duration=100, **extra):
        return self.client.post("/api/movies", json={"title": title, "duration_minutes": duration, **extra})

    def post_room(self, name="Room A", rows=5, per_row=8, room_type="Standard"):
        return self.client.post("/api/rooms", json={
            "name": name, "row_count": rows, "seats_per_row": per_row, "room_type": room_type})

    def post_showtime(self, movie_id, room_id, starts_at=None, price=1500):
        return self.client.post("/api/showtimes", json={
            "movie_id": movie_id, "room_id": room_id,
            "starts_at": starts_at or future_start(), "ticket_price_cents": price})

    def setup_showtime(self):
        movie = self.post_movie().json()
        room = self.post_room().json()
        showtime = self.post_showtime(movie["id"], room["id"]).json()
        return movie, room, showtime

    def post_booking(self, showtime_id, seats, customer="Ali"):
        return self.client.post("/api/bookings", json={
            "showtime_id": showtime_id, "customer_name": customer, "seat_labels": seats})


class TestApiBasics(ApiTestCase):

    def test_health(self):
        """21) استجابات API الأساسية: /health."""
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["status"], "ok")
        self.assertEqual(body["currency"], "USD")

    def test_movies_create_and_list(self):
        response = self.post_movie("Api Film", 120, genre="Drama", poster_path="posters/api-film.jpg")
        self.assertEqual(response.status_code, 201)
        created = response.json()
        self.assertEqual(created["title"], "Api Film")
        self.assertEqual(created["poster_path"], "posters/api-film.jpg")
        self.assertIsNone(created["poster_url"])           # الملف غير موجود فلا رابط
        listing = self.client.get("/api/movies")
        self.assertEqual(listing.status_code, 200)
        self.assertEqual([m["title"] for m in listing.json()], ["Api Film"])

    def test_movie_errors(self):
        self.assertEqual(self.post_movie("Dup").status_code, 201)
        duplicate = self.post_movie("dup")
        self.assertEqual(duplicate.status_code, 409)
        self.assertIn("already exists", duplicate.json()["detail"])
        bad_duration = self.post_movie("Bad", 0)
        self.assertEqual(bad_duration.status_code, 422)
        self.assertIn("Duration", bad_duration.json()["detail"])
        missing_title = self.client.post("/api/movies", json={"duration_minutes": 100})
        self.assertEqual(missing_title.status_code, 422)

    def test_rooms_create_and_errors(self):
        created = self.post_room("Aurora", 8, 12, "IMAX")
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.json()["total_seats"], 96)
        self.assertEqual(created.json()["room_type"], "IMAX")
        self.assertEqual(self.post_room("aurora").status_code, 409)
        self.assertEqual(self.post_room("Bad", rows=0).status_code, 422)
        self.assertEqual(self.post_room("Bad2", room_type="Deluxe").status_code, 422)
        self.assertEqual(len(self.client.get("/api/rooms").json()), 1)


class TestApiShowtimesAndBookings(ApiTestCase):

    def test_showtime_creation_conflict_and_filters(self):
        movie = self.post_movie().json()
        room = self.post_room().json()
        start = future_start()
        first = self.post_showtime(movie["id"], room["id"], start)
        self.assertEqual(first.status_code, 201)
        self.assertEqual(first.json()["available_count"], 40)
        self.assertEqual(self.post_showtime(movie["id"], room["id"], start).status_code, 409)
        self.assertEqual(self.post_showtime(999, room["id"], start).status_code, 404)
        self.assertEqual(self.post_showtime(movie["id"], 999, start).status_code, 404)
        listing = self.client.get("/api/showtimes", params={"movie_id": movie["id"], "upcoming_only": True})
        self.assertEqual(len(listing.json()), 1)

    def test_seat_map_endpoint(self):
        _, _, showtime = self.setup_showtime()
        initial = self.client.get(f"/api/showtimes/{showtime['id']}/seats").json()
        self.assertEqual((initial["total_seats"], initial["reserved_count"]), (40, 0))
        self.post_booking(showtime["id"], ["A1", "B2"])
        after = self.client.get(f"/api/showtimes/{showtime['id']}/seats").json()
        self.assertEqual(after["reserved_labels"], ["A1", "B2"])
        self.assertEqual(after["available_count"], 38)
        self.assertEqual(self.client.get("/api/showtimes/9999/seats").status_code, 404)

    def test_booking_flow_and_errors(self):
        _, _, showtime = self.setup_showtime()
        created = self.post_booking(showtime["id"], ["A1", "A2"])
        self.assertEqual(created.status_code, 201)
        booking = created.json()
        self.assertEqual(booking["total_cents"], 3000)
        self.assertEqual(booking["status"], "confirmed")
        self.assertTrue(booking["booking_reference"].startswith("CB-"))
        self.assertEqual(booking["seat_labels"], ["A1", "A2"])

        self.assertEqual(self.post_booking(showtime["id"], ["A2", "A3"], "Sara").status_code, 409)   # محجوز
        self.assertEqual(self.post_booking(showtime["id"], ["A1", "A1"]).status_code, 422)           # تكرار
        self.assertEqual(self.post_booking(showtime["id"], ["Z9"]).status_code, 422)                  # غير موجود في الصالة
        self.assertEqual(self.post_booking(showtime["id"], [f"C{n}" for n in range(1, 9)] + ["D1", "D2", "D3"]).status_code, 422)
        self.assertEqual(self.post_booking(showtime["id"], ["B1"], "  ").status_code, 422)            # اسم فارغ
        self.assertEqual(self.post_booking(999, ["B1"]).status_code, 404)

        listing = self.client.get("/api/bookings").json()
        self.assertEqual(len(listing), 1)
        self.assertEqual(self.client.get(f"/api/bookings/{booking['id']}").json()["booking_reference"],
                         booking["booking_reference"])
        self.assertEqual(self.client.get("/api/bookings/9999").status_code, 404)

    def test_cancel_endpoint_releases_seats(self):
        _, _, showtime = self.setup_showtime()
        booking = self.post_booking(showtime["id"], ["A1", "A2"]).json()
        cancelled = self.client.post(f"/api/bookings/{booking['id']}/cancel")
        self.assertEqual(cancelled.status_code, 200)
        body = cancelled.json()
        self.assertEqual(body["status"], "cancelled")
        self.assertIsNotNone(body["cancelled_at"])
        self.assertEqual(body["seat_labels"], ["A1", "A2"])                    # التفاصيل محفوظة
        seats = self.client.get(f"/api/showtimes/{showtime['id']}/seats").json()
        self.assertEqual(seats["reserved_count"], 0)
        again = self.client.post(f"/api/bookings/{booking['id']}/cancel")
        self.assertEqual(again.status_code, 409)
        self.assertEqual(self.client.post("/api/bookings/9999/cancel").status_code, 404)
        self.assertEqual(self.client.get("/api/bookings", params={"status": "cancelled"}).json()[0]["id"], booking["id"])
        self.assertEqual(self.client.get("/api/bookings", params={"status": "bogus"}).status_code, 422)

    def test_dashboard_endpoint_reflects_real_records(self):
        _, _, showtime = self.setup_showtime()
        kept = self.post_booking(showtime["id"], ["A1", "A2"]).json()
        dropped = self.post_booking(showtime["id"], ["B1"], "Sara").json()
        self.client.post(f"/api/bookings/{dropped['id']}/cancel")
        response = self.client.get("/api/dashboard")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        stats = data["stats"]
        self.assertEqual(stats["total_movies"], 1)
        self.assertEqual((stats["confirmed_bookings"], stats["cancelled_bookings"]), (1, 1))
        self.assertEqual(stats["revenue_cents"], kept["total_cents"])         # الملغى مستثنى
        self.assertEqual(stats["active_reserved_seats"], 2)
        self.assertEqual(data["featured_movie"]["movie"]["title"], "Api Film")
        self.assertEqual(len(data["upcoming_showtimes"]), 1)
        self.assertEqual(len(data["recent_bookings"]), 2)


class TestApiPersistence(ApiTestCase):

    def test_data_survives_application_restart(self):
        """20) الاستمرارية عبر الـ API: تطبيق جديد على نفس الملف يرى نفس البيانات."""
        movie = self.post_movie("Survivor").json()
        room = self.post_room().json()
        showtime = self.post_showtime(movie["id"], room["id"]).json()
        booking = self.post_booking(showtime["id"], ["C3"]).json()

        self.client.__exit__(None, None, None)       # إغلاق التطبيق الأول (يُغلق المحرك)
        self.open_client()                           # تشغيل تطبيق جديد على نفس ملف قاعدة البيانات

        self.assertEqual([m["title"] for m in self.client.get("/api/movies").json()], ["Survivor"])
        restored = self.client.get(f"/api/bookings/{booking['id']}").json()
        self.assertEqual(restored["booking_reference"], booking["booking_reference"])
        seats = self.client.get(f"/api/showtimes/{showtime['id']}/seats").json()
        self.assertEqual(seats["reserved_labels"], ["C3"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
