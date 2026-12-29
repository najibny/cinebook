"""
tests/test_data_store.py
========================
اختبارات وحدات (Unit Tests) لمنطق data_store.py باستخدام unittest القياسية.

كيف تشغّلها (من مجلد المشروع الرئيسي cinema_booking_system):
    python -m unittest discover -s tests -v          # كل الاختبارات
    python tests/test_data_store.py                  # أو هذا الملف وحده
    python -m unittest tests.test_data_store.TestAddBooking -v   # صنف واحد فقط

------------------------------------------------------------------
لماذا نكتب اختبارات آلية؟
------------------------------------------------------------------
- بدل تجربة التطبيق يدوياً بعد كل تعديل، نشغّل أمراً واحداً فتظهر النتيجة خلال ثوانٍ.
- إذا كسرنا قاعدة تحقق بالخطأ (مثلاً سمحنا بـ 11 مقعداً) يفشل الاختبار فوراً (Regression).
- الاختبارات تعمل كـ "وثيقة حية": تكشف بالأمثلة ما الذي يفعله النظام بالضبط.

الاختبار الجيد يغطي ثلاثة أنواع من الحالات:
  1) الحالة الصحيحة (Happy Path): المدخلات سليمة ← النجاح.
  2) الحالة الخاطئة: مدخلات مرفوضة ← (False, رسالة مناسبة) دون تغيير البيانات.
  3) الحالات الحدّية (Boundary): القيم عند الحد بالضبط (1 و10 مقبولة، 0 و11 مرفوضة)
     لأن أخطاء البرمجة تتركز غالباً عند الحدود.

------------------------------------------------------------------
عزل الاختبارات (Test Isolation)
------------------------------------------------------------------
data_store يحتفظ بالبيانات في قائمتين على مستوى الملف (_movies و _bookings)،
فلو بقي فيهما شيء من اختبار سابق لتأثر الاختبار التالي (نتائج تتغير بحسب الترتيب!).
لذلك نصفّر القائمتين في setUp قبل كل اختبار.
نستخدم clear() لا إعادة الإسناد، حتى تبقى الدوال داخل data_store تشير للقائمة نفسها.
"""

import os
import sys
import unittest

# نضيف مجلد المشروع الرئيسي إلى مسار الاستيراد حتى يعمل `import data_store`
# مهما كان مكان تشغيل الاختبارات. هذا هو الاستيراد الوحيد المطلوب، ولا آثار جانبية له.
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

import data_store  # noqa: E402  (الاستيراد بعد تعديل المسار عمداً)


class DataStoreTestCase(unittest.TestCase):
    """صنف أساسي مشترك: يصفّر البيانات قبل كل اختبار ويوفّر دوال مساعدة."""

    def setUp(self):
        # setUp يُنفَّذ تلقائياً قبل كل دالة اختبار => كل اختبار يبدأ من نظام فارغ
        data_store._movies.clear()
        data_store._bookings.clear()

    def add_movie_ok(self, title="Avatar", genre="Sci-Fi"):
        """مساعد: يضيف فيلماً ويتأكد أنه نجح (لتجهيز سيناريوهات الحجز)."""
        ok, _ = data_store.add_movie(title, genre)
        self.assertTrue(ok, f"تجهيز الاختبار فشل: لم يُضف الفيلم {title}")


# ======================================================================
# اختبارات الأفلام
# ======================================================================
class TestAddMovie(DataStoreTestCase):

    def test_starts_empty(self):
        """التأكد من أن setUp يعمل: لا بيانات متسرّبة من اختبارات أخرى."""
        self.assertEqual(data_store.get_movies(), [])
        self.assertEqual(data_store.get_bookings(), [])

    def test_add_valid_movie_succeeds(self):
        """1) إضافة فيلم صحيح ← نجاح، ورسالة نجاح، وتخزين العنوان والنوع."""
        ok, message = data_store.add_movie("Avatar", "Sci-Fi")
        self.assertTrue(ok)
        self.assertIn("added successfully", message)
        self.assertEqual(data_store.get_movies(), [{"title": "Avatar", "genre": "Sci-Fi"}])

    def test_title_and_genre_are_stripped(self):
        """المسافات الزائدة تُحذف من الأطراف قبل التخزين."""
        data_store.add_movie("  Avatar  ", "  Sci-Fi  ")
        self.assertEqual(data_store.get_movies(), [{"title": "Avatar", "genre": "Sci-Fi"}])

    def test_empty_genre_uses_default(self):
        """النوع اختياري: إن تُرك فارغاً يُستبدل بالقيمة الافتراضية."""
        ok, _ = data_store.add_movie("Avatar", "   ")
        self.assertTrue(ok)
        self.assertEqual(data_store.get_movies()[0]["genre"], data_store.DEFAULT_GENRE)

    def test_empty_or_whitespace_title_rejected(self):
        """2) رفض العنوان الفارغ أو الذي يتكون من مسافات فقط."""
        for bad_title in ["", "   ", "\t", " \t "]:
            with self.subTest(title=repr(bad_title)):  # subTest: يُبلغ عن كل قيمة فاشلة على حدة
                ok, message = data_store.add_movie(bad_title, "Drama")
                self.assertFalse(ok)
                self.assertEqual(message, "Movie title is required.")
        self.assertEqual(data_store.get_movies(), [])  # لم يُخزَّن شيء

    def test_duplicate_title_rejected_case_insensitive(self):
        """3) رفض الفيلم المكرر، حتى لو اختلفت حالة الأحرف أو المسافات (Avatar / avatar)."""
        self.add_movie_ok("Avatar")
        for duplicate in ["Avatar", "avatar", "AVATAR", "  Avatar  "]:
            with self.subTest(title=duplicate):
                ok, message = data_store.add_movie(duplicate, "Action")
                self.assertFalse(ok)
                self.assertIn("already exists", message)
        self.assertEqual(len(data_store.get_movies()), 1)  # بقي فيلم واحد فقط

    def test_different_titles_both_accepted(self):
        """عدم الإفراط في الرفض: فيلمان مختلفان يُقبلان معاً."""
        self.add_movie_ok("Avatar")
        self.add_movie_ok("Inception")
        self.assertEqual(data_store.get_movie_titles(), ["Avatar", "Inception"])


# ======================================================================
# اختبارات الحجوزات
# ======================================================================
class TestAddBooking(DataStoreTestCase):

    def setUp(self):
        super().setUp()           # تصفير البيانات أولاً
        self.add_movie_ok("Avatar")  # كل سيناريوهات الحجز تحتاج فيلماً موجوداً

    def test_valid_booking_succeeds(self):
        """4) حجز صحيح: فيلم موجود وعدد مقاعد ضمن 1–10."""
        ok, message = data_store.add_booking("Ahmed", "Avatar", "2")
        self.assertTrue(ok)
        self.assertIn("added successfully", message)
        self.assertEqual(
            data_store.get_bookings(),
            [{"customer": "Ahmed", "movie": "Avatar", "seats": 2}],
        )

    def test_seats_are_stored_as_integer(self):
        """المدخل نص ("3") لكن المخزَّن رقم صحيح (3) ليمكن جمع المقاعد لاحقاً."""
        data_store.add_booking("Ahmed", "Avatar", "3")
        self.assertIsInstance(data_store.get_bookings()[0]["seats"], int)

    def test_seats_boundaries_accepted(self):
        """حدّية: أصغر قيمة مقبولة (1) وأكبر قيمة مقبولة (10)."""
        for seats in ["1", "10"]:
            with self.subTest(seats=seats):
                ok, _ = data_store.add_booking("Ahmed", "Avatar", seats)
                self.assertTrue(ok)
        self.assertEqual(len(data_store.get_bookings()), 2)

    def test_surrounding_spaces_are_tolerated(self):
        """المسافات حول الأرقام والأسماء تُهمل."""
        ok, _ = data_store.add_booking("  Ahmed  ", "  Avatar  ", "  3  ")
        self.assertTrue(ok)
        booking = data_store.get_bookings()[0]
        self.assertEqual(booking["customer"], "Ahmed")
        self.assertEqual(booking["seats"], 3)

    def test_unknown_movie_rejected(self):
        """5) رفض الحجز لفيلم غير موجود."""
        ok, message = data_store.add_booking("Ahmed", "Titanic", "2")
        self.assertFalse(ok)
        self.assertEqual(message, "Please choose a movie from the list.")
        self.assertEqual(data_store.get_bookings(), [])

    def test_empty_movie_rejected(self):
        """فيلم فارغ (أو نص بديل مثل 'No movies available') يُرفض كذلك."""
        for movie in ["", "   ", "No movies available"]:
            with self.subTest(movie=movie):
                ok, _ = data_store.add_booking("Ahmed", movie, "2")
                self.assertFalse(ok)
        self.assertEqual(data_store.get_bookings(), [])

    def test_seats_out_of_range_rejected(self):
        """6) رفض الأعداد خارج النطاق: 0 و11 (الحدّان من الخارج) وأرقام كبيرة."""
        for seats in ["0", "11", "100", "999"]:
            with self.subTest(seats=seats):
                ok, message = data_store.add_booking("Ahmed", "Avatar", seats)
                self.assertFalse(ok)
                self.assertIn("between 1 and 10", message)
        self.assertEqual(data_store.get_bookings(), [])

    def test_negative_and_non_numeric_seats_rejected(self):
        """6) الأرقام السالبة وغير الرقمية والفارغة والعشرية مرفوضة كـ 'ليست عدداً صحيحاً'."""
        for seats in ["-1", "-5", "abc", "2 seats", "", "   ", "2.5", "1e1"]:
            with self.subTest(seats=repr(seats)):
                ok, message = data_store.add_booking("Ahmed", "Avatar", seats)
                self.assertFalse(ok)
                self.assertEqual(message, "Number of seats must be a whole number.")
        self.assertEqual(data_store.get_bookings(), [])

    def test_empty_customer_rejected(self):
        """اسم الزبون مطلوب: الفارغ أو المسافات فقط مرفوض."""
        for customer in ["", "   "]:
            with self.subTest(customer=repr(customer)):
                ok, message = data_store.add_booking(customer, "Avatar", "2")
                self.assertFalse(ok)
                self.assertEqual(message, "Customer name is required.")
        self.assertEqual(data_store.get_bookings(), [])

    def test_failed_booking_does_not_affect_later_valid_booking(self):
        """محاولة فاشلة لا تفسد الحالة: الحجز الصحيح التالي ينجح وحده."""
        data_store.add_booking("Ahmed", "Avatar", "11")  # فاشل
        ok, _ = data_store.add_booking("Ahmed", "Avatar", "4")
        self.assertTrue(ok)
        self.assertEqual(len(data_store.get_bookings()), 1)


# ======================================================================
# اختبار الإغلاق (Encapsulation)
# ======================================================================
class TestReadFunctionsReturnCopies(DataStoreTestCase):

    def test_modifying_returned_list_does_not_change_store(self):
        """
        get_movies() ترجع نسخة. فلو عدّلت الواجهة القائمة المُرجعة
        (مثلاً append أو clear) لا تتأثر البيانات الحقيقية داخل data_store.
        """
        self.add_movie_ok("Avatar")
        returned = data_store.get_movies()
        returned.clear()
        self.assertEqual(len(data_store.get_movies()), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
