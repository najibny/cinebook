"""Snacks with a booking, archiving/deleting films, and the homepage featured list."""
import shutil
import unittest
from datetime import timedelta

import web_support
from web_support import make_temp_database_url

from fastapi.testclient import TestClient

from app.main import create_app
from app.models import Movie, Snack
from app.services import booking_service, catalog_service, movie_service, room_service, showtime_service, snack_service
from app.services.errors import ConflictError
from app.timeutils import now_local


class Base(unittest.TestCase):
    def setUp(self):
        tmpdir, url = make_temp_database_url()
        self.addCleanup(shutil.rmtree, tmpdir, ignore_errors=True)
        self.client = TestClient(create_app(url))
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)
        self.db = self.client.app.state.session_factory()
        self.addCleanup(self.db.close)
        self.room = room_service.create_room(self.db, name="Hall", row_count=3, seats_per_row=5)
        self.films = [movie_service.create_movie(self.db, title=f"Film {n}", duration_minutes=90) for n in "ABC"]
        self.shows = [showtime_service.create_showtime(
            self.db, movie_id=film.id, room_id=self.room.id, ticket_price_cents=1000,
            starts_at=now_local() + timedelta(days=2, hours=3 * i)) for i, film in enumerate(self.films[:2])]

    def book(self, snacks=None, seats=("A1",), show=0):
        snacks = snacks or {}
        return self.client.post(f"/book/{self.shows[show].id}", follow_redirects=False, data={
            "customer_name": "Sam", "seat": list(seats),
            "snack_id": [str(k) for k in snacks], "snack_qty": [str(v) for v in snacks.values()]})

    def refresh(self, obj):
        self.db.expire_all()
        return obj


class TestSnacks(Base):
    def setUp(self):
        super().setUp()
        self.popcorn, self.pepsi = snack_service.list_snacks(self.db)[:2]

    def test_demo_menu_exists_and_total_includes_saved_prices(self):
        self.assertEqual([s.name_en for s in snack_service.list_snacks(self.db)], ["Popcorn", "Pepsi", "Water", "Nachos"])
        location = self.book({self.popcorn.id: 2, self.pepsi.id: 1}, seats=("A1", "A2")).headers["location"]
        booking = booking_service.list_bookings(self.db)[0]
        self.assertEqual((booking.total_cents, booking.snack_cents), (2000 + 1550, 1550))
        # renaming, repricing and hiding the item does not change history
        snack_service.save_snack(self.db, self.popcorn, name_en="Big corn", name_ar="ذرة", price="9",
                                 icon="popcorn", available=False)
        html = self.client.get(location).text
        for expected in ["Popcorn", "$12.00", "$20.00", "$35.50"]:
            self.assertIn(expected, html)
        self.assertNotIn("Big corn", html)

    def test_snacks_are_optional_and_validated_without_creating_a_booking(self):
        self.assertEqual(self.book({self.popcorn.id: 0}).status_code, 303)
        self.assertEqual(booking_service.list_bookings(self.db)[0].total_cents, 1000)
        self.assertEqual(self.book({self.popcorn.id: 99}, seats=("B1",)).status_code, 422)
        self.popcorn.available = False
        self.db.commit()
        page = self.book({self.popcorn.id: 1}, seats=("B1",))
        self.assertEqual(page.status_code, 409)
        self.assertIn('data-preselected="B1"', page.text)
        self.assertEqual(len(booking_service.list_bookings(self.db)), 1)

    def test_taken_seat_keeps_the_snack_choice(self):
        self.book()
        page = self.book({self.pepsi.id: 3}, seats=("A1", "A2"))
        self.assertEqual(page.status_code, 409)
        self.assertIn(f'value="3" data-max="10" data-id="{self.pepsi.id}"', page.text)

    def test_collection_happens_once_and_blocks_cancellation(self):
        self.book({self.popcorn.id: 1})
        booking = booking_service.list_bookings(self.db)[0]
        with self.assertRaises(ConflictError):          # not the show day yet
            snack_service.collect(self.db, booking)
        show_day = booking.showtime.starts_at
        snack_service.collect(self.db, booking, now=show_day)
        self.assertIsNone(booking.checked_in_at)        # separate from admission
        with self.assertRaises(ConflictError):
            snack_service.collect(self.db, booking, now=show_day)
        with self.assertRaises(ConflictError):
            booking_service.cancel_booking(self.db, booking.id)

    def test_admin_adds_and_edits_menu_items(self):
        form = {"name_en": "Juice", "name_ar": "عصير", "price": "3.25", "icon": "cup", "available": "1"}
        self.assertEqual(self.client.post("/administration/snacks", data=form, follow_redirects=False).status_code, 303)
        juice = snack_service.list_snacks(self.db)[-1]
        self.client.post("/administration/snacks", data={**form, "id": juice.id, "price": "4", "available": ""})
        self.db.expire_all()
        self.assertEqual((juice.price_cents, juice.available), (400, False))
        bad = self.client.post("/administration/snacks", data={**form, "price": "-1"})
        self.assertEqual(bad.status_code, 422)


class TestFilmRemoval(Base):
    def post(self, film, action):
        return self.client.post(f"/administration/movies/{film.id}/remove", data={"action": action},
                                follow_redirects=False)

    def test_film_with_history_is_archived_not_deleted(self):
        ticket = self.book().headers["location"]
        film = self.films[0]
        self.assertEqual(self.post(film, "delete").status_code, 409)
        self.assertEqual(self.post(film, "archive").status_code, 303)
        self.assertEqual(self.client.get(f"/movies/{film.id}").status_code, 404)
        self.assertNotIn("Film A", self.client.get("/movies").text)
        self.assertEqual(self.book(seats=("A2",)).status_code, 409)
        self.assertEqual(self.client.get(ticket).status_code, 200)
        self.assertEqual(len(booking_service.list_bookings(self.db)), 1)
        self.assertIn("Film A", self.client.get("/administration/movies?view=archived").text)
        self.post(film, "restore")
        self.assertEqual(self.client.get(f"/movies/{film.id}").status_code, 200)

    def test_unused_film_can_be_deleted_after_confirmation(self):
        film_id = self.films[2].id
        self.assertIn("Delete permanently", self.client.get(f"/administration/movies/{film_id}/remove").text)
        self.assertEqual(self.post(self.films[2], "delete").status_code, 303)
        self.db.expire_all()
        self.assertIsNone(self.db.get(Movie, film_id))


class TestFeatured(Base):
    def order(self):
        self.db.expire_all()
        return [x.movie.title for x in catalog_service.current_hero(self.db, now_local())]

    def change(self, film, action):
        self.client.post("/administration/featured", data={"movie": film.id, "action": action})

    def test_adding_keeps_the_films_already_on_screen(self):
        before = self.order()
        self.assertEqual(sorted(before), ["Film A", "Film B"])    # automatic: films with showtimes
        self.change(self.films[2], "add")
        self.assertEqual(self.order(), before + ["Film C"])
        self.change(self.films[2], "up")
        self.assertEqual(self.order(), [before[0], "Film C", before[1]])
        self.change(self.films[2], "remove")
        self.assertEqual(self.order(), before)

    def test_more_than_six_and_new_films_only_when_ticked(self):
        def save(title, **extra):
            self.client.post("/administration/movies", data={"title": title, "duration_minutes": "90", **extra})
        save("Plain new film")
        self.assertNotIn("Plain new film", self.order())
        for n in range(6):
            save(f"Star {n}", featured="on")
        self.assertEqual(len(self.order()), 8)
        self.assertIn("08", self.client.get("/").text.split("data-selector-count")[1][:40])


if __name__ == "__main__":
    unittest.main()
