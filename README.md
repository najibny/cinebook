# 🎬 CineBook Studio

نظام حجز وإدارة تذاكر سينما — مشروع جامعي لمقرر **هندسة البرمجيات**. يتطور تدريجياً من نموذج نصي (v0.1) إلى تطبيق سطح مكتب (v0.2)
إلى **تطبيق ويب** (FastAPI + SQLAlchemy + SQLite + Jinja2).

## الحالة الحالية

وصل المشروع إلى تطبيق ويب يضم مسارات الزبون والإدارة والاستقبال. يوضح الجدول تسلسل التطوير، وترد تفاصيل التحديثات في الأقسام اللاحقة.

| المرحلة | الحالة في النسخة الحالية |
|---|---|
| Phase 1 — الاكتشاف والمعمارية | منجزة |
| Phase 2 — قاعدة البيانات والـ Backend | منجزة |
| Phase 3 — واجهة الزبون الأساسية | منجزة |
| Phase 4 — إدارة الأفلام والصالات والعروض | منجزة، مع إدارة الصور والأفلام المميزة |
| Phase 5 — الحجز التفاعلي | منجز، مع اختيار المقاعد والإضافات الاختيارية |
| Phase 6 — التذاكر وإدارة الحجوزات | منجزة، وتشمل الاسترجاع والإلغاء والاستقبال |
| Phase 7 — تحسين الواجهات | أُضيفت تحسينات للتجاوب والتعريب وتجربة الاستخدام |
| Phase 8 — التوثيق الأكاديمي النهائي | جارٍ إعداد الحلقة البحثية |

تعمل واجهات الحجز والإدارة والاستقبال في النسخة الحالية. تُحفظ ملاحظات المراحل القديمة أدناه لتوضيح تطور المشروع، وتُقرأ بحسب المرحلة التي تصفها.

## التشغيل على ويندوز

افتح PowerShell داخل مجلد المشروع الذي يحتوي على `app` و`requirements.txt`.

```powershell
# 1) إنشاء البيئة الافتراضية (مرة واحدة)
py -m venv .venv

# 2) تثبيت الاعتماديات
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 3) تشغيل تطبيق الويب
.\.venv\Scripts\python.exe -m uvicorn app.main:app
```

إذا لم يتوفر الأمر `py`، استخدم `python` لإنشاء البيئة. لا يلزم تفعيل البيئة عند استخدام المسار أعلاه.

### الروابط
- الرئيسية: http://127.0.0.1:8000/
- الأفلام: http://127.0.0.1:8000/movies
- العروض: http://127.0.0.1:8000/showtimes
- الحجز: http://127.0.0.1:8000/book
- استرجاع الحجز: http://127.0.0.1:8000/my-booking
- دخول الموظفين: http://127.0.0.1:8000/staff/login
- الإدارة: `/administration` · الاستقبال: `/reception`
- توثيق API: http://127.0.0.1:8000/docs

اختر مساحة الإدارة أو الاستقبال من صفحة دخول الموظفين واستخدم الحساب المحلي المخصص لها.

### البيانات التجريبية

توجد قاعدة البيانات الافتراضية في `data/cinebook.db`. لا تحتاج القاعدة المرفقة إلى إعادة تعبئة لتشغيل التطبيق. للاطلاع على البيانات التجريبية الاختيارية في بيئة مستقلة، يتوفر `scripts.seed_demo`، وتتوفر أدوات إضافية في `scripts/`. احتفظ بنسخة من بياناتك قبل إجراء تغييرات عليها.

### الاختبارات

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

تُسجل النتائج الفعلية عند التشغيل. الأرقام المذكورة في وثائق المراحل تخص وقت توثيقها.

## استبدال الملصقات والخلفيات يدوياً

الصور محلية في `app/static/images/posters/` (عمودية 2:3) و`backdrops/` (عريضة 16:9). قاعدة البيانات تخزّن المسار النسبي (مثل `posters/inception.jpg`)،
والموقع لا يعرض الصورة إلا إذا وُجد الملف فعلاً، وإلا يظهر بديل مصمم.

1. **جهّز الصورة** (تحافظ على النسبة ولا تكبّر، وتحسّن الحجم):
   ```bat
   python -m scripts.optimize_artwork "C:\Downloads\my-poster.png" poster my-film
   python -m scripts.optimize_artwork "C:\Downloads\my-backdrop.png" backdrop my-film
   ```
   (تنتج `posters/my-film.jpg` و`backdrops/my-film.jpg`.)
2. **اربطها بفيلم**، بإحدى طريقتين:
   - **فيلم موجود:** سمِّ الملف بنفس اسم الملف الحالي (مثلاً `inception`) فيُستبدل مباشرة، دون أي تغيير في قاعدة البيانات.
   - **فيلم جديد:** من `/docs` نفّذ `POST /api/movies` وضع `"poster_path": "posters/my-film.jpg"` و`"backdrop_path": "backdrops/my-film.jpg"`.
     يمكن أيضاً إدارة صور الأفلام من واجهة الإدارة الحالية.
3. **اختياري — نقطة التركيز:** في `app/static/images/artwork.json` أضف مدخلاً لصورتك بالقيم `focus_desktop` و`focus_mobile`
   (مثل `"50% 40%"`) ليبقى موضوع الصورة ظاهراً عند القص، وسجّل مصدرها وحالتها. بدون مدخل تُستعمل القيمة الافتراضية (الوسط).

حقوق الاستخدام: الصور الحالية مقدَّمة للعرض الجامعي فقط؛ راجع `docs/artwork_credits.md` وأكّد الحقوق قبل أي نشر عام.

## تنظيم المشروع

```
cinema_booking_system/
├── app/
│   ├── main.py  config.py  database.py  templating.py  timeutils.py  seats.py  artwork.py
│   ├── models/  schemas/  services/  routers/     # Backend (Phase 2) + catalog_service وpages_* (Phase 3)
│   ├── templates/   base.html · partials/ · cinema/ · reception/ · administration/ · errors/
│   └── static/      css/ (5) · js/ (4) · fonts/ · images/{posters,backdrops,placeholders} + artwork.json
├── scripts/   init_db · seed_demo · seed_showcase · optimize_artwork
├── tests/     test_data_store (قديم) · test_web_*  (Phase 2) · test_web_pages (Phase 3)
├── docs/      architecture · phases/ · software_engineering/ · screenshots/ · artwork_credits
├── engineering/  legacy/  main.py  data_store.py  ui/        # النموذج الأولي: محفوظ كما هو
└── requirements.txt  requirements-dev.txt
```

## الإعدادات (`app/config.py`)
فاصل التنظيف 15 دقيقة · أقصى مقاعد 10 · مهلة الإلغاء ساعتان · العملة USD · المنطقة الزمنية `Europe/Amsterdam` (غيّرها بمتغير البيئة
`CINEBOOK_TIMEZONE`) · قاعدة البيانات `data/cinebook.db` (`CINEBOOK_DB_PATH`).

## نقاط الـ API (لم تتغير)
`GET /health` · `GET/POST /api/movies` · `/api/rooms` · `/api/showtimes` · `GET /api/showtimes/{id}/seats` · `GET/POST /api/bookings` ·
`GET /api/bookings/{id}` · `POST /api/bookings/{id}/cancel` · `GET /api/dashboard`. تفاصيل الأخطاء (422/404/409) في `docs/architecture.md`.

## النسخ القديمة (للمقارنة أمام الدكتور)
```bat
pip install -r legacy\requirements_tkinter_v0_2.txt
python main.py                    :: Tkinter v0.2
python legacy\cli_v0_1.py         :: النموذج النصي v0.1
```
لم يُغيَّر شيء منها (واجهة Tkinter لم أشغّلها بصرياً قط؛ اختُبر منطقها فقط).

## القيود المعروفة

ملاحظات المرحلة الثالثة التالية تاريخية، وقد تجاوزت النسخة الحالية بعض بنودها. لا تتضمن النسخة الحالية دفعاً إلكترونياً أو تطبيق هاتف مستقلاً أو إدارة مخزون للمأكولات.

انظر `docs/phases/phase_03_visual_foundation.md` (القسم 12). تصف القيود المذكورة هناك حالة المشروع في تلك المرحلة.

## المستندات
`docs/phases/` (وثيقة لكل مرحلة) · `docs/software_engineering/` (backlog، sprint، kanban، اختبارات، **دورة الحياة والمنهجية، هندسة المتطلبات،
تحليل الاحتياجات، مصفوفة التتبع**) · `docs/artwork_credits.md` · `docs/screenshots/`.

## سجل التطوير والتحديثات

الأقسام التالية تحفظ تسلسل التطوير من المرحلة الرابعة إلى النسخة الحالية. العبارات المتعلقة بالميزات غير المنجزة ونتائج الاختبارات تصف وقت كل تحديث، وقد حلّت محلها تحديثات لاحقة.

## Phase 4 (partial)

Windows (PowerShell):

```
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m uvicorn app.main:app
```

Movie admin: http://127.0.0.1:8000/administration/movies (no login yet: run locally only).

Changes: movie add/edit with image upload, four new movie fields, Arabic/English switch with RTL.

Unfinished: rooms and showtimes management, staff login, full translation, admin sidebar redesign, visual mobile review.

Update: navbar language switch, drag positioning for backdrops (desktop and mobile/tablet), homepage featuring. New columns are added automatically; back up `data/cinebook.db` first. Rooms, showtimes and staff login are still unfinished.

Scheduling and rooms: /administration/showtimes. A featured movie now appears in the Hero without a showtime.

Backdrop editor: edit a movie, pick Desktop/Tablet/Mobile and a language, drag and zoom, then save. New optional columns zoom_d and zoom_m are added automatically; back up data/cinebook.db first.

Staff page: /staff/login is a visual design only (no authentication). Rooms: /administration/rooms.

## Booking and reception (v56)

- Customers: movie → **Book Tickets** → showtime → seats → name → digital ticket with QR. **My booking** reopens or cancels a ticket (reference + name).
- Reception (`/reception`): today's showtimes, bookings per showtime, reference search, QR scan (camera or photo), check-in.
- Check-in opens on the day of the show and closes when the film ends. A checked-in booking cannot be cancelled.
- The first start adds `bookings.checked_in_at` and first copies the database to `data/backups/`.
- QR scanning uses the bundled jsQR 1.4.0 (Apache-2.0). The live camera needs `localhost` or HTTPS.
- Staff pages and the API have no sign-in yet: run locally only.


## v57 refinements
- Ticket page: **Download Ticket** saves a PNG drawn in the browser (`static/js/ticket.js`) with the real QR code.
- Booking: showtimes grouped by date; phone selection bar. Reception: two-column desk. Administration: movie list separate from the movie form, filterable schedule.
- Styles for these changes are in `static/css/refine.css`. No database changes.

## v58
- Optional snacks and drinks with a booking (menu under Administration → Snacks). Reception can mark them collected, once, separately from check-in.
- Administration → Homepage: choose, order and remove featured films. Movies can be archived (kept, hidden from customers) or, if nothing refers to them, deleted.
- Additive database changes: tables `snacks`, `booking_snacks`; columns `movies.archived_at`, `bookings.snacks_collected_at`. The first start copies the database and artwork to `data/backups/`.
- A booking with collected snacks, or checked in, cannot be cancelled.

## Staff login

This section replaces the older notes above that say there is no staff sign-in.

1. `pip install -r requirements.txt` (no new packages were added).
2. `python -m uvicorn app.main:app`
3. Open http://127.0.0.1:8000/staff/login and choose Administration or Reception.

- Credentials and the session secret are in the local `.env` file next to this README. It holds password **hashes** (PBKDF2-SHA256), not passwords. Keep it private; it is listed in `.gitignore`. `.env.example` shows the format.
- Change an account: `python -m scripts.set_password administration` (or `reception`), then restart the server.
- Each role can open only its own workspace. Signing in as one role ends the other session in the same browser.
- A session lasts 8 hours. **Log out** is at the bottom of the workspace sidebar. Restarting the server signs everyone out.
- Protected: `/administration…`, `/reception…`, and these API calls (Administration only): `/api/dashboard`, reading or cancelling `/api/bookings`, and `POST` to `/api/movies`, `/api/rooms`, `/api/showtimes`. Customer pages, `POST /api/bookings` and reading movies, rooms, showtimes and seats stay public.
- Limits: no lock-out after repeated wrong passwords, and plain HTTP, so use it locally only. Run a single server process (sessions are held in its memory).

## Film library (20 real films)

The films are already in the database. Their pictures need one download:

1. Create a free account at themoviedb.org, then Settings > API, and copy your API key.
2. Double-click `get_artwork.bat` (after `pip install -r requirements.txt`), or run `python -m scripts.fetch_artwork`, and paste the key.
3. Open `docs/artwork_preview.html` to check the pictures, then restart the server.

After that the pictures are local files and work offline. Verify any time with `python -m scripts.fetch_artwork --check`.
For a fresh database, add the films with `python -m scripts.add_real_movies`. Details: `docs/real_movies_report.md`.

## Final enhancement
- Hero: 7-second rotation (pauses on interaction, off with reduced motion), RTL gradient, smaller type, per-image focus for three backdrops.
- Reception: daily totals, 15-minute warning, "Book for customer" (existing booking page), today's bookings with search and filters.
- Ticket: gradient and larger poster area. No database schema changes. Customer phone numbers are not stored.
- Tests: 176 passed (140 subtests).


## ملخص النسخة الحالية

- الرئيسية والأفلام والعروض والحجز والتذاكر واسترجاع الحجز متاحة عبر تطبيق الويب.
- الإدارة تشمل الأفلام والصالات والعروض والمأكولات وترتيب الأفلام المميزة.
- الاستقبال يشمل عروض اليوم والبحث عن الحجز وفحص التذكرة وتسجيل الدخول واستلام المأكولات.
- تدعم الواجهات العربية والإنجليزية، مع اتجاه عرض مناسب لكل لغة.
- يعتمد التطبيق على Python وFastAPI وSQLAlchemy وSQLite وJinja2، وتستخدم الواجهات HTML وCSS وJavaScript.

## معلومات المشروع

- إعداد الطالب نجيب عنداني
- جامعة ماري الخاصة، معهد الحاسوب، السنة الثانية
- مقرر هندسة البرمجيات
- إشراف المهندس حسن حجار
- مدير المعهد الدكتور إبراهيم الأحمد
