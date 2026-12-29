"""
اختبارات الأفلام والصالات وتسمية المقاعد (النسخة الويب).

تشغيل:  python -m unittest discover -s tests -v
أو هذا الملف فقط:  python -m unittest tests.test_web_movies_rooms -v   (أو python tests/test_web_movies_rooms.py)
"""

import dataclasses
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import web_support  # noqa: F401  (يضبط مسار الاستيراد ويوفر BackendTestCase)
from web_support import BackendTestCase

from sqlalchemy.exc import IntegrityError

from app import artwork, seats
from app.config import settings
from app.models import Movie
from app.services import movie_service, room_service
from app.services.errors import ConflictError, InvalidDataError, NotFoundError


class TestMovieService(BackendTestCase):

    def test_create_valid_movie(self):
        """1) إنشاء فيلم صحيح."""
        movie = self.make_movie("Avatar", 162, genre="Sci-Fi", description="Blue.", age_rating="PG-13")
        self.assertIsNotNone(movie.id)
        stored = movie_service.get_movie(self.session, movie.id)
        self.assertEqual((stored.title, stored.genre, stored.duration_minutes), ("Avatar", "Sci-Fi", 162))
        self.assertEqual(stored.age_rating, "PG-13")

    def test_title_is_trimmed_and_genre_defaults(self):
        """نفس سلوك v0.2: قصّ المسافات، والنوع الفارغ يصبح Unspecified."""
        movie = self.make_movie("  Avatar  ", 100, genre="   ")
        self.assertEqual(movie.title, "Avatar")
        self.assertEqual(movie.genre, settings.default_genre)

    def test_rejects_empty_or_whitespace_title(self):
        """2) رفض بيانات غير صالحة: عنوان فارغ."""
        for bad in ["", "   ", "\t"]:
            with self.subTest(title=repr(bad)):
                with self.assertRaises(InvalidDataError):
                    self.make_movie(bad, 100)
        self.assertEqual(movie_service.list_movies(self.session), [])

    def test_rejects_invalid_duration(self):
        """2) رفض بيانات غير صالحة: مدة خاطئة (صفر، سالبة، فوق الحد، نص، عشرية، منطقية، None)."""
        for bad in [0, -5, settings.max_movie_duration_minutes + 1, "120", 99.5, True, None]:
            with self.subTest(duration=repr(bad)):
                with self.assertRaises(InvalidDataError):
                    self.make_movie("Some Film", bad)

    def test_duration_boundaries_accepted(self):
        self.make_movie("Short", settings.min_movie_duration_minutes)
        self.make_movie("Long", settings.max_movie_duration_minutes)
        self.assertEqual(len(movie_service.list_movies(self.session)), 2)

    def test_rejects_unsafe_artwork_paths(self):
        """مسارات الصور يجب أن تكون نسبية وآمنة (لا روابط خارجية ولا '..' ولا مسارات مطلقة)."""
        for bad in ["/etc/passwd", "http://x.com/a.jpg", "../a.jpg", "posters/../../x.jpg", "C:/a.jpg"]:
            with self.subTest(path=bad):
                with self.assertRaises(InvalidDataError):
                    self.make_movie("Art Film", 100, poster_path=bad)

    def test_artwork_paths_are_stored(self):
        movie = self.make_movie("Art Film", 100, poster_path="posters/a.jpg", backdrop_path="backdrops\\a.jpg")
        self.assertEqual(movie.poster_path, "posters/a.jpg")
        self.assertEqual(movie.backdrop_path, "backdrops/a.jpg")   # \ تُحوَّل إلى /

    def test_duplicate_title_is_rejected_case_insensitively(self):
        """3) معالجة العنوان المكرر (Avatar / avatar / ' AVATAR ')."""
        self.make_movie("Avatar", 100)
        for duplicate in ["Avatar", "avatar", "  AVATAR  "]:
            with self.subTest(title=duplicate):
                with self.assertRaises(ConflictError):
                    self.make_movie(duplicate, 90)
        self.assertEqual(len(movie_service.list_movies(self.session)), 1)

    def test_duplicate_title_check_handles_non_ascii_letters(self):
        self.make_movie("Éclair", 100)
        with self.assertRaises(ConflictError):
            self.make_movie("éclair", 100)

    def test_database_index_blocks_duplicate_titles_too(self):
        """خط الدفاع الثاني: القاعدة نفسها ترفض عنواناً مكرراً حتى لو تجاوزنا الخدمة."""
        self.make_movie("Avatar", 100)
        self.session.add(Movie(title="AVATAR", genre="x", duration_minutes=90))
        with self.assertRaises(IntegrityError):
            self.session.commit()
        self.session.rollback()

    def test_get_movie_not_found(self):
        with self.assertRaises(NotFoundError):
            movie_service.get_movie(self.session, 999)

    def test_list_movies_is_sorted_by_title(self):
        for title in ["Charlie", "alpha", "Bravo"]:
            self.make_movie(title, 100)
        titles = [m.title for m in movie_service.list_movies(self.session)]
        self.assertEqual(titles, ["alpha", "Bravo", "Charlie"])


class TestArtworkUrls(unittest.TestCase):
    def test_url_only_when_file_exists(self):
        """الرابط يُرجَع فقط إذا كان ملف الصورة موجوداً فعلاً، وإلا None (صورة بديلة في الواجهة)."""
        with tempfile.TemporaryDirectory() as tmp:
            images = Path(tmp) / settings.images_subdir / "posters"
            images.mkdir(parents=True)
            (images / "exists.jpg").write_bytes(b"x")
            patched = dataclasses.replace(settings, static_dir=Path(tmp))
            with mock.patch.object(artwork, "settings", patched):
                self.assertEqual(artwork.resolve_static_url("posters/exists.jpg"), "/static/images/posters/exists.jpg")
                self.assertIsNone(artwork.resolve_static_url("posters/missing.jpg"))
                self.assertIsNone(artwork.resolve_static_url(None))


class TestRoomService(BackendTestCase):

    def test_create_valid_room(self):
        """4) إنشاء صالة."""
        room = self.make_room("Aurora", rows=8, per_row=12, room_type="IMAX")
        self.assertEqual((room.name, room.room_type, room.total_seats), ("Aurora", "IMAX", 96))

    def test_room_type_is_case_insensitive_but_must_be_valid(self):
        self.assertEqual(self.make_room("A", room_type="vip").room_type, "VIP")
        with self.assertRaises(InvalidDataError):
            self.make_room("B", room_type="Deluxe")

    def test_invalid_dimensions_rejected(self):
        """5) أبعاد صالة غير صحيحة."""
        bad_rows = [0, -1, settings.max_rows + 1, "5", 2.5, True, None]
        for rows in bad_rows:
            with self.subTest(rows=repr(rows)):
                with self.assertRaises(InvalidDataError):
                    self.make_room("R", rows=rows, per_row=10)
        for per_row in [0, -3, settings.max_seats_per_row + 1, "8", None]:
            with self.subTest(per_row=repr(per_row)):
                with self.assertRaises(InvalidDataError):
                    self.make_room("R", rows=5, per_row=per_row)
        self.assertEqual(room_service.list_rooms(self.session), [])

    def test_maximum_dimensions_are_accepted(self):
        room = self.make_room("Huge", rows=settings.max_rows, per_row=settings.max_seats_per_row)
        self.assertEqual(room.total_seats, 26 * 30)

    def test_name_required_and_unique(self):
        for bad in ["", "   "]:
            with self.assertRaises(InvalidDataError):
                self.make_room(bad)
        self.make_room("Aurora")
        with self.assertRaises(ConflictError):
            self.make_room("aurora")

    def test_get_room_not_found(self):
        with self.assertRaises(NotFoundError):
            room_service.get_room(self.session, 42)


class TestSeatLabels(BackendTestCase):

    def test_generate_labels_for_small_room(self):
        """9) توليد أسماء المقاعد الصحيحة."""
        self.assertEqual(
            seats.generate_seat_labels(3, 4),
            ["A1", "A2", "A3", "A4", "B1", "B2", "B3", "B4", "C1", "C2", "C3", "C4"],
        )

    def test_generate_labels_counts_and_edges(self):
        labels = seats.generate_seat_labels(26, 30)
        self.assertEqual(len(labels), 780)
        self.assertEqual((labels[0], labels[-1]), ("A1", "Z30"))
        self.assertEqual(len(set(labels)), len(labels))      # لا تكرار

    def test_room_service_labels_match_dimensions(self):
        room = self.make_room("Aurora", rows=2, per_row=12)
        labels = room_service.room_seat_labels(room)
        self.assertEqual(len(labels), 24)
        self.assertIn("B12", labels)
        self.assertNotIn("B13", labels)
        self.assertNotIn("C1", labels)

    def test_label_validation_against_room_size(self):
        for good in ["A1", "E8", "C5"]:
            self.assertTrue(seats.is_valid_for_room(good, 5, 8), good)
        for bad in ["A0", "A9", "F1", "a1", "A01", "AA1", "1A", "", "A-1", "A 1"]:
            self.assertFalse(seats.is_valid_for_room(bad, 5, 8), repr(bad))

    def test_normalize_and_natural_sort(self):
        self.assertEqual(seats.normalize_label("  b12 "), "B12")
        self.assertEqual(
            sorted(["B1", "A10", "A2", "A1"], key=seats.seat_sort_key), ["A1", "A2", "A10", "B1"]
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
