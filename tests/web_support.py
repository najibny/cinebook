"""
web_support.py — أدوات مشتركة لاختبارات النسخة الويب (CineBook Studio).

كل اختبار يعمل على **قاعدة بيانات SQLite مؤقتة جديدة** تُحذف بعد انتهائه، فلا يتأثر أي اختبار
بالآخر ولا تُلمس قاعدة بيانات التطبيق الحقيقية (data/cinebook.db).

ملاحظة ويندوز: يجب إغلاق المحرك (engine.dispose) قبل حذف ملف القاعدة وإلا يرفض ويندوز حذفه؛
لذلك نسجّل التنظيف بترتيب مناسب (آخر ما سُجّل يُنفَّذ أولاً).
"""

import shutil
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from unittest import mock  # noqa: E402

from app import auth  # noqa: E402
from app.database import create_db_engine, create_session_factory, init_db  # noqa: E402
from app.services import booking_service, movie_service, room_service, showtime_service  # noqa: E402

# The older feature tests call staff pages without signing in. The staff guard is switched off here,
# for tests only; test_web_auth.py switches it back on and tests the real sign-in.
staff_guard_off = mock.patch.object(auth, "is_allowed", lambda request, role: True)
staff_guard_off.start()

# تواريخ ثابتة في المستقبل البعيد: نمرّر NOW للخدمات فتكون الاختبارات قابلة للتكرار دائماً
NOW = datetime(2030, 6, 15, 12, 0)
SHOW_START = datetime(2030, 6, 16, 18, 0)   # بعد NOW بيوم تقريباً


def make_temp_database_url() -> tuple:
    tmpdir = tempfile.mkdtemp(prefix="cinebook_test_")
    return tmpdir, f"sqlite:///{(Path(tmpdir) / 'test.db').as_posix()}"


class BackendTestCase(unittest.TestCase):
    def setUp(self):
        self.tmpdir, self.database_url = make_temp_database_url()
        self.addCleanup(shutil.rmtree, self.tmpdir, ignore_errors=True)
        self.engine = create_db_engine(self.database_url)
        self.addCleanup(self.engine.dispose)
        init_db(self.engine)
        self.session = create_session_factory(self.engine)()
        self.addCleanup(self.session.close)

    # ---- دوال مساعدة لتجهيز السيناريوهات ----
    def make_movie(self, title="Test Movie", duration=100, **extra):
        return movie_service.create_movie(self.session, title=title, duration_minutes=duration, **extra)

    def make_room(self, name="Room A", rows=5, per_row=8, room_type="Standard"):
        return room_service.create_room(
            self.session, name=name, row_count=rows, seats_per_row=per_row, room_type=room_type
        )

    def make_showtime(self, movie, room, starts_at=SHOW_START, price=1500):
        return showtime_service.create_showtime(
            self.session, movie_id=movie.id, room_id=room.id,
            starts_at=starts_at, ticket_price_cents=price,
        )

    def book(self, showtime, seats, customer="Ali", now=NOW):
        return booking_service.create_booking(
            self.session, showtime_id=showtime.id, customer_name=customer,
            seat_labels=seats, now=now,
        )
