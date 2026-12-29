"""The 20 real films: data, safe insert, bilingual pages, genre filters and the artwork downloader."""
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from web_support import make_temp_database_url

from fastapi.testclient import TestClient
from PIL import Image

from app.main import create_app
from app.services import movie_service
from scripts import add_real_movies, fetch_artwork

FILMS = json.loads(add_real_movies.CATALOG.read_text(encoding="utf-8"))


class TestCatalog(unittest.TestCase):
    def test_data_is_complete_and_unique(self):
        self.assertEqual(len(FILMS), 20)
        for key in ("tmdb_id", "slug", "title", "title_ar"):
            self.assertEqual(len({f[key] for f in FILMS}), 20, key)
        for film in FILMS:
            self.assertTrue(all(str(v).strip() for v in film.values()), film["title"])

    def test_insert_twice_and_both_languages(self):
        folder, url = make_temp_database_url()
        self.addCleanup(shutil.rmtree, folder, ignore_errors=True)
        app = create_app(url)
        with TestClient(app) as client:
            with app.state.session_factory() as session:
                movie_service.create_movie(session, title="avatar", duration_minutes=90)
                self.assertEqual(len(add_real_movies.add_movies(session)), 19)   # existing title skipped
                self.assertEqual(add_real_movies.add_movies(session), [])
                godfather = movie_service.find_movie_by_title(session, "The Godfather")
            for film_page, expected in ((f"/movies/{godfather.id}?lang=en", ("The Godfather", "1972", "Francis Ford Coppola", "Crime / Drama")),
                                        (f"/movies/{godfather.id}?lang=ar", ("العراب", "1972", "فرانسيس فورد كوبولا", "جريمة / دراما", 'dir="rtl"'))):
                text = client.get(film_page).text
                for part in expected:
                    self.assertIn(part, text)
            crime = client.get("/movies?genre=Crime&lang=en").text
            self.assertIn("The Godfather", crime)
            self.assertIn("Knives Out", crime)
            self.assertNotIn("Finding Nemo", crime)
            self.assertIn("العراب", client.get("/movies?q=العراب&lang=ar").text)


def picture(width, height):
    data = io.BytesIO()
    Image.new("RGB", (width, height), "navy").save(data, "JPEG")
    return data.getvalue()


class TestArtworkDownloader(unittest.TestCase):
    def setUp(self):
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder, ignore_errors=True)
        patch = mock.patch.object(fetch_artwork, "IMAGES", folder)
        patch.start()
        self.addCleanup(patch.stop)
        self.folder, self.film = folder, FILMS[0]

    def run_fetch(self, details):
        images = {"/p.jpg": picture(1000, 1500), "/b.jpg": picture(1920, 1080)}
        with mock.patch.object(fetch_artwork, "movie_details", return_value=details), \
             mock.patch.object(fetch_artwork, "http_get", side_effect=lambda url, token="": images[url[-6:]]):
            return fetch_artwork.fetch([self.film], "key")

    def test_saves_verified_images(self):
        details = {"title": self.film["title"], "release_date": "1994-09-23", "runtime": 142,
                   "poster_path": "/p.jpg", "backdrop_path": "/b.jpg"}
        self.assertEqual(self.run_fetch(details), [])
        for kind, sub in (("poster", "posters"), ("backdrop", "backdrops")):
            self.assertEqual(fetch_artwork.image_problem(self.folder / sub / f"{self.film['slug']}.jpg", kind), "")

    def test_refuses_another_film(self):
        problems = self.run_fetch({"title": self.film["title"], "release_date": "2001-01-01", "poster_path": "/p.jpg"})
        self.assertIn("different film", problems[0])
        self.assertFalse((self.folder / "posters").exists())


if __name__ == "__main__":
    unittest.main()
