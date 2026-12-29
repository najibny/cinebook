"""Staff sign-in tests: the real guard, on a temporary database, with throw-away test accounts."""
import re
import shutil
import unittest
from datetime import timedelta
from unittest import mock

import web_support
from web_support import make_temp_database_url

from fastapi.testclient import TestClient

from app import auth
from app.main import create_app
from app.services import booking_service, movie_service, room_service, showtime_service
from app.timeutils import now_local

CONFIG = {"secret": "test-secret-" * 4, "accounts": {
    "administration": ("boss", auth.hash_password("admin-pass-123", 1000)),
    "reception": ("desk", auth.hash_password("desk-pass-4567", 1000))}}
LOGINS = {"administration": ("boss", "admin-pass-123"), "reception": ("desk", "desk-pass-4567")}


class AuthTestCase(unittest.TestCase):
    def setUp(self):
        web_support.staff_guard_off.stop()
        self.addCleanup(web_support.staff_guard_off.start)
        self.tmpdir, url = make_temp_database_url()
        self.addCleanup(shutil.rmtree, self.tmpdir, ignore_errors=True)
        app = create_app(url)
        app.state.auth = CONFIG
        self.client = TestClient(app, follow_redirects=False)
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)

    def login(self, role, as_account=None, **extra):
        username, password = LOGINS[as_account or role]
        return self.client.post("/staff/login", data={"role": role, "username": username, "password": password, **extra})

    def staff_routes(self):
        """Every route the app really has that must require a role, taken from the router itself."""
        for path, operations in self.all_paths():
            path = re.sub(r"\{[^}]+\}", "1", path)
            for method in operations:
                role = auth.required_role(method, path)
                if role:
                    yield method, path, role

    def all_paths(self):
        from app.routers import admin_extra, admin_movies, admin_schedule, bookings, dashboard, movies, pages_staff, rooms, showtimes
        for module in (admin_extra, admin_movies, admin_schedule, bookings, dashboard, movies, pages_staff, rooms, showtimes):
            for route in module.router.routes:
                yield route.path, sorted(route.methods)


class TestSignIn(AuthTestCase):
    def test_every_staff_route_is_blocked_without_a_session(self):
        routes = list(self.staff_routes())
        self.assertGreaterEqual(len(routes), 20)
        for method, path, role in routes:
            with self.subTest(method=method, path=path):
                response = self.client.request(method, path)
                if path.startswith("/api/"):
                    self.assertEqual(response.status_code, 401)
                else:
                    self.assertEqual((response.status_code, response.headers["location"]),
                                     (303, f"/staff/login?role={role}"))

    def test_each_role_opens_only_its_own_workspace(self):
        for role, other in (("administration", "reception"), ("reception", "administration")):
            with self.subTest(role=role):
                response = self.login(role)
                self.assertEqual((response.status_code, response.headers["location"]), (303, f"/{role}"))
                self.assertEqual(self.client.get(f"/{role}").status_code, 200)
                self.assertEqual(self.client.get(f"/{other}").headers["location"], f"/staff/login?role={other}")
                for method, path, needed in self.staff_routes():
                    if needed != role:
                        self.assertIn(self.client.request(method, path).status_code, (303, 403), (method, path))

    def test_wrong_credentials_and_wrong_account_are_rejected(self):
        for data in ({"role": "administration", "username": "boss", "password": "nope"},
                     {"role": "administration", "username": "desk", "password": "desk-pass-4567"},
                     {"role": "reception", "username": "boss", "password": "admin-pass-123"},
                     {"role": "owner", "username": "boss", "password": "admin-pass-123"},
                     {"role": "reception", "username": "دخول", "password": ""}, {}):
            with self.subTest(data=data):
                response = self.client.post("/staff/login", data=data)
                self.assertEqual(response.status_code, 401)
                self.assertIn("Incorrect username or password.", response.text)
                self.assertNotIn("set-cookie", response.headers)
                self.assertNotIn(data.get("password") or "no-password", response.text)

    def test_logout_cookie_and_session_security(self):
        cookie = self.login("administration", next="https://evil.example").headers
        self.assertEqual(cookie["location"], "/administration")          # no arbitrary destination
        header = cookie["set-cookie"].lower()
        self.assertTrue("httponly" in header and "samesite=lax" in header and "max-age=28800" in header)
        self.assertNotIn("secure", header)                               # works on plain local HTTP
        stolen = self.client.cookies[auth.COOKIE]
        self.assertEqual(self.client.post("/staff/logout").status_code, 303)
        self.assertEqual(self.client.get("/administration").status_code, 303)
        for value in (stolen, stolen[:-1] + "x", "administration", "é"):
            headers = {"cookie": f"{auth.COOKIE}={value}".encode("latin-1")}
            self.assertEqual(self.client.get("/administration", headers=headers).status_code, 303)

    def test_session_expires(self):
        self.login("reception")
        with mock.patch.object(auth.time, "time", return_value=auth.time.time() + auth.SESSION_SECONDS + 1):
            self.assertEqual(self.client.get("/reception").status_code, 303)

    def test_cross_origin_login_and_logout_are_refused(self):
        foreign = {"origin": "https://evil.example"}
        self.assertEqual(self.client.post("/staff/login", data={}, headers=foreign).status_code, 403)
        self.assertEqual(self.client.post("/staff/logout", headers=foreign).status_code, 403)

    def test_missing_configuration_lets_nobody_in(self):
        self.client.app.state.auth = None
        self.assertEqual(self.login("administration").status_code, 503)
        self.assertEqual(self.client.get("/administration").status_code, 303)

    def test_login_page_names_the_workspace_in_both_languages(self):
        self.assertIn("Reception Login", self.client.get("/staff/login?role=reception").text)
        self.assertIn("Administration Login", self.client.get("/staff/login").text)
        self.assertIn("دخول الاستقبال", self.client.get("/staff/login?role=reception&lang=ar").text)

    def test_public_pages_and_customer_booking_need_no_login(self):
        session = self.client.app.state.session_factory()
        self.addCleanup(session.close)
        movie = movie_service.create_movie(session, title="Open Film", duration_minutes=90)
        room = room_service.create_room(session, name="Hall", row_count=3, seats_per_row=5)
        start = (now_local() + timedelta(days=1)).replace(hour=19, minute=0, second=0)
        show = showtime_service.create_showtime(session, movie_id=movie.id, room_id=room.id, starts_at=start,
                                                ticket_price_cents=1000)
        for path in ("/", "/movies", f"/movies/{movie.id}", "/showtimes", f"/book/{show.id}", "/my-booking",
                     "/health", "/api/movies", "/api/rooms", "/api/showtimes", f"/api/showtimes/{show.id}/seats"):
            self.assertEqual(self.client.get(path).status_code, 200, path)
        booked = self.client.post(f"/book/{show.id}", data={"customer_name": "Ali", "seat": "A1"})
        self.assertEqual(booked.status_code, 303)
        self.assertEqual(self.client.get(booked.headers["location"]).status_code, 200)
        api = self.client.post("/api/bookings", json={"showtime_id": show.id, "customer_name": "Sara", "seat_labels": ["A2"]})
        self.assertEqual(api.status_code, 201)
        self.assertEqual(self.client.post(f"/api/bookings/{api.json()['id']}/cancel").status_code, 401)
        self.assertEqual(len(booking_service.list_bookings(session, status="confirmed")), 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
