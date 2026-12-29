"""
اختبارات صفحات الواجهة (Phase 3): الرئيسية، الأفلام، التفاصيل، العروض، معاينة المقاعد، مساحات الموظفين،
وإضافة البيانات التجريبية للأعمال الفنية. مركّزة على السلوك المهم لا على عدد الاختبارات.

تحتاج:  pip install -r requirements-dev.txt
ملاحظة: هذه اختبارات HTML/الخادم فقط؛ لا تتحقق من المظهر البصري (يُفحص يدوياً/بالمتصفح، انظر docs/phases/phase_03_visual_foundation.md).
"""

import json
import re
import shutil
import unittest
from datetime import datetime, timedelta

import web_support  # noqa: F401
from web_support import make_temp_database_url

from fastapi.testclient import TestClient

from app.main import create_app
from app.models import Booking, BookingStatus
from app.services import booking_service, movie_service, room_service, showtime_service
from app.timeutils import now_local
from scripts.seed_demo import seed_demo_data
from scripts.seed_showcase import seed_showcase
from sqlalchemy import func, select


class PageTestCase(unittest.TestCase):
    def setUp(self):
        self.tmpdir, self.url = make_temp_database_url()
        self.addCleanup(shutil.rmtree, self.tmpdir, ignore_errors=True)
        self.client = TestClient(create_app(self.url))
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)

    def session(self):
        session = self.client.app.state.session_factory()
        self.addCleanup(session.close)
        return session

    def seed(self, showcase=True):
        session = self.session()
        seed_demo_data(session)
        if showcase:
            seed_showcase(session)

    def hero_items(self, html):
        match = re.search(r'<script type="application/json" id="hero-data">(.*?)</script>', html, re.S)
        return json.loads(match.group(1)) if match else None

    def simple_movie_showtime(self, **movie_fields):
        session = self.session()
        movie = movie_service.create_movie(session, title=movie_fields.pop("title", "Plain Film"), duration_minutes=100, **movie_fields)
        room = room_service.create_room(session, name="Hall", row_count=4, seats_per_row=6)
        start = (now_local() + timedelta(days=1)).replace(hour=19, minute=0, second=0)
        showtime = showtime_service.create_showtime(session, movie_id=movie.id, room_id=room.id, starts_at=start, ticket_price_cents=1000)
        return movie, room, showtime


class TestHomePage(PageTestCase):

    def test_empty_database_shows_a_designed_empty_state(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/html", response.headers["content-type"])
        self.assertIn("No films scheduled yet", response.text)
        self.assertIsNone(self.hero_items(response.text))
        self.assertIn("No showtimes scheduled yet", response.text)
        self.assertNotIn("already started", response.text)   # الرسالة الخاطئة السابقة

    def test_home_uses_real_artwork_and_database_data(self):
        self.seed()
        html = self.client.get("/").text
        items = self.hero_items(html)
        titles = [item["title"] for item in items]
        self.assertEqual(sorted(titles), ["Inception", "Spider-Man (Fan Concept)", "The Prestige"])
        self.assertTrue(all(item["backdrop"] and item["poster"] for item in items))
        self.assertIn("/static/images/backdrops/inception.jpg", html)
        # بيانات العرض القادم حقيقية ومصدرها قاعدة البيانات
        self.assertTrue(all(item["next"] for item in items))
        self.assertIn("Now Showing", html)
        self.assertIn("Today's Showtimes", html)

    def test_customer_homepage_has_no_administrative_figures_or_fake_confirmations(self):
        self.seed()
        html = self.client.get("/").text.lower()
        for forbidden in ["revenue", "booking confirmed", "booking successful", "payment"]:
            self.assertNotIn(forbidden, html)

    def test_fan_concept_artwork_is_labelled_and_not_presented_as_a_release(self):
        self.seed()
        items = {i["title"]: i for i in self.hero_items(self.client.get("/").text)}
        fan = items["Spider-Man (Fan Concept)"]
        self.assertEqual(fan["badge"], "Fan concept")
        self.assertIn("Not a verified film release", fan["description"])
        self.assertIsNone(items["Inception"]["badge"])

    def test_unofficial_fan_artwork_never_leads_the_hero(self):
        """حتى لو كان فيلم Fan concept هو الأكثر حجزاً يبقى ترتيبه الأخير في الـ Hero."""
        self.seed()
        session = self.session()
        fan = movie_service.find_movie_by_title(session, "Spider-Man (Fan Concept)")
        for showtime in showtime_service.list_showtimes(session, movie_id=fan.id, upcoming_only=True)[:4]:
            try:
                booking_service.create_booking(session, showtime_id=showtime.id, customer_name="Extra",
                                               seat_labels=[f"G{n}" for n in range(1, 6)])
            except Exception:
                pass
        titles = [item["title"] for item in self.hero_items(self.client.get("/").text)]
        self.assertEqual(titles[-1], "Spider-Man (Fan Concept)")
        self.assertEqual(len(titles), 3)

    def test_movie_without_artwork_gets_a_polished_fallback(self):
        self.simple_movie_showtime()
        html = self.client.get("/").text
        self.assertIn("poster--fallback", html)
        self.assertIn("data-fallback", html)          # خلفية الـ Hero البديلة
        item = self.hero_items(html)[0]
        self.assertIsNone(item["backdrop"])

    def test_movie_without_description_hides_the_paragraph(self):
        self.simple_movie_showtime(title="Quiet Film")
        html = self.client.get("/").text
        self.assertRegex(html, r'data-hero-desc\s+hidden')

    def test_titles_are_escaped_in_html_and_in_embedded_json(self):
        self.simple_movie_showtime(title="<script>alert(1)</script>")
        html = self.client.get("/").text
        self.assertNotIn("<script>alert(1)</script>", html)
        self.assertEqual(self.hero_items(html)[0]["title"], "<script>alert(1)</script>")   # JSON سليم بعد فك الترميز


class TestMovieAndCatalogPages(PageTestCase):

    def test_movie_details_page(self):
        self.seed()
        movies = {m["title"]: m for m in self.client.get("/api/movies").json()}
        response = self.client.get(f"/movies/{movies['Inception']['id']}")
        self.assertEqual(response.status_code, 200)
        html = response.text
        self.assertIn("Inception", html)
        self.assertIn('id="showtimes"', html)
        self.assertRegex(html, r'href="/book/\d+"')
        self.assertIn("2h 28m", html)

    def test_details_page_does_not_invent_cast_or_director(self):
        self.seed()
        movie_id = self.client.get("/api/movies").json()[0]["id"]
        html = self.client.get(f"/movies/{movie_id}").text
        self.assertNotIn("hero__credit", html)

    def test_unknown_movie_gives_html_404_but_api_stays_json(self):
        page = self.client.get("/movies/9999")
        self.assertEqual(page.status_code, 404)
        self.assertIn("text/html", page.headers["content-type"])
        self.assertIn("This page doesn't exist", page.text.replace("&#39;", "'"))
        api = self.client.get("/api/bookings/9999")
        self.assertEqual(api.status_code, 404)
        self.assertEqual(api.json(), {"detail": "Booking not found."})

    def test_catalog_search_and_genre_filter(self):
        self.seed()
        by_genre = self.client.get("/movies", params={"genre": "Sci-Fi"}).text
        self.assertIn("Inception", by_genre)
        self.assertIn("Midnight Meridian", by_genre)
        self.assertNotIn("Hollow Orchard", by_genre)
        by_title = self.client.get("/movies", params={"q": "prest"}).text
        self.assertIn("The Prestige", by_title)
        self.assertNotIn("Inception", by_title)
        none = self.client.get("/movies", params={"q": "zzzz"}).text
        self.assertIn("No movies match", none)

    def test_showtimes_page(self):
        self.assertIn("Nothing scheduled", self.client.get("/showtimes").text)
        self.seed()
        html = self.client.get("/showtimes").text
        self.assertIn("seats left", html)
        # أول يوم معروض هو اليوم إن بقيت عروض لم تبدأ، وإلا غداً (الاختبار لا يعتمد على ساعة التشغيل)
        self.assertTrue("Today" in html or "Tomorrow" in html)


class TestSeatPreviewAndWorkspaces(PageTestCase):

    def test_old_preview_address_opens_booking_with_real_seats_and_creates_nothing(self):
        self.seed()
        showtime = self.client.get("/api/showtimes", params={"upcoming_only": True}).json()[0]
        before = self.client.get("/api/bookings").json()
        html = self.client.get("/preview/seat-map", params={"showtime": showtime["id"]}).text
        self.assertEqual(html.count('data-state="reserved" disabled'), showtime["reserved_count"])
        self.assertEqual(html.count('data-state="available" aria-pressed'), showtime["available_count"])
        self.assertIn("Confirm booking", html)
        self.assertEqual(self.client.get("/api/bookings").json(), before)

    def test_booking_without_showtimes_shows_empty_state(self):
        html = self.client.get("/book").text
        self.assertIn("Nothing scheduled", html)

    def test_staff_workspaces_load(self):
        self.seed()
        self.assertIn("Check a ticket", self.client.get("/reception").text)
        admin = self.client.get("/administration").text
        self.assertIn("layout foundation", admin)     # staff sign-in is still not active
        self.assertIn("Planned", admin)

    def test_admin_overview_matches_api_dashboard(self):
        self.seed()
        stats = self.client.get("/api/dashboard").json()["stats"]
        html = self.client.get("/administration").text
        self.assertIn(f"<strong>{stats['confirmed_bookings']}</strong>", html)
        self.assertIn(f"<strong>{stats['total_movies']}</strong>", html)


class TestStaticAssetsAndBackendStillWorks(PageTestCase):

    def test_design_system_files_are_served(self):
        for path in ["/static/css/tokens.css", "/static/css/cinema.css", "/static/js/hero.js", "/static/js/seatmap.js",
                     "/static/fonts/inter-latin-wght-normal.woff2", "/static/images/artwork.json"]:
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 200)

    def test_every_registered_artwork_file_exists(self):
        registry = self.client.get("/static/images/artwork.json").json()
        for relative in [k for k in registry if not k.startswith("_")]:
            with self.subTest(file=relative):
                self.assertEqual(self.client.get(f"/static/images/{relative}").status_code, 200)

    def test_existing_api_and_docs_are_unaffected(self):
        self.assertEqual(self.client.get("/health").json()["status"], "ok")
        self.assertEqual(self.client.get("/api/movies").json(), [])
        self.assertEqual(self.client.get("/docs").status_code, 200)

    def test_pages_are_not_listed_in_the_api_schema(self):
        paths = self.client.get("/openapi.json").json()["paths"]
        self.assertNotIn("/", paths)
        self.assertNotIn("/movies", paths)
        self.assertIn("/api/movies", paths)


class TestShowcaseSeed(PageTestCase):

    def test_showcase_is_repeatable_and_future_only(self):
        session = self.session()
        first = seed_showcase(session)
        counts = lambda: tuple(session.scalar(select(func.count(t.id))) for t in (Booking,))  # noqa: E731
        bookings = counts()
        second = seed_showcase(session)
        self.assertEqual((first.movies_created, first.room_created), (3, True))
        self.assertGreater(first.showtimes_created, 0)
        self.assertEqual((second.movies_created, second.showtimes_created, second.bookings_created), (0, 0, 0))
        self.assertEqual(counts(), bookings)
        now = now_local()
        self.assertTrue(all(s.starts_at > now for s in showtime_service.list_showtimes(session)))

    def test_showcase_never_overwrites_a_user_created_movie(self):
        session = self.session()
        mine = movie_service.create_movie(session, title="Inception", duration_minutes=90, genre="My Genre", description="mine")
        report = seed_showcase(session)
        self.assertEqual(report.movies_existing, 1)
        session.refresh(mine)
        self.assertEqual((mine.genre, mine.duration_minutes, mine.description, mine.poster_path), ("My Genre", 90, "mine", None))

    def test_showcase_movies_point_to_existing_local_artwork(self):
        self.seed()
        with_art = [m for m in self.client.get("/api/movies").json() if m["poster_url"]]
        self.assertEqual(sorted(m["title"] for m in with_art), ["Inception", "Spider-Man (Fan Concept)", "The Prestige"])
        for movie in with_art:
            self.assertTrue(movie["backdrop_url"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
