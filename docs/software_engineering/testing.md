# الاختبارات — CineBook Studio (Phase 2)

## الاستراتيجية
- **unittest** من المكتبة القياسية (متسق مع الاختبارات القديمة)، و`fastapi.testclient` لاختبار الـ API (يحتاج `httpx2`).
- **عزل كامل:** كل اختبار يعمل على قاعدة SQLite مؤقتة جديدة تُحذف بعده، فلا تُلمس `data/cinebook.db` أبداً.
- تواريخ ثابتة في المستقبل (2030) تُمرَّر للخدمات (`now=`) فتكون النتائج قابلة للتكرار دائماً.
- نختبر **النجاح والفشل والحدود** (مثل 10 مقاعد مقبولة و11 مرفوضة، وإلغاء قبل الموعد بساعتين بالضبط).
- بعض الضمانات تُختبر على مستوى **قاعدة البيانات** مباشرة (المفتاح الأجنبي، الفهرس الفريد الجزئي)، وليس عبر الخدمة فقط.

## الأوامر
```
python -m unittest discover -s tests -v                       # الكل
python -m unittest discover -s tests -p "test_web_*.py"       # النسخة الويب فقط
python tests/test_data_store.py                               # النموذج القديم فقط
```

## النتائج الفعلية (Python 3.12.3 على Linux)

| الأمر | عدد الاختبارات | النتيجة |
|---|---|---|
| الكل | 119 | OK (بلا تحذيرات) |
| النسخة الويب فقط | 101 | OK |
| القديم `test_data_store` | 18 | OK |

| الملف | عدد الاختبارات |
|---|---|
| `test_data_store.py` (قديم، لم يُعدَّل) | 18 |
| `test_web_movies_rooms.py` | 24 |
| `test_web_showtimes.py` | 19 |
| `test_web_bookings.py` | 29 |
| `test_web_dashboard.py` | 10 |
| `test_web_seed_persistence.py` | 9 |
| `test_web_api.py` | 10 |
| **المجموع الجديد** | **101** |

(بعض الاختبارات تستخدم `subTest` لتجربة عدة قيم، فعدد الحالات الفعلية أكبر من عدد الدوال.)

## خريطة المتطلبات الـ 21 إلى الاختبارات

| # | المتطلب | الاختبار (الصنف.الدالة) |
|---|---|---|
| 1 | إنشاء فيلم | `TestMovieService.test_create_valid_movie` |
| 2 | رفض بيانات فيلم غير صالحة | `test_rejects_empty_or_whitespace_title`، `test_rejects_invalid_duration`، `test_rejects_unsafe_artwork_paths` |
| 3 | الفيلم المكرر | `test_duplicate_title_is_rejected_case_insensitively`، `..._handles_non_ascii_letters`، `test_database_index_blocks_duplicate_titles_too` |
| 4 | إنشاء صالة | `TestRoomService.test_create_valid_room` |
| 5 | أبعاد صالة غير صالحة | `test_invalid_dimensions_rejected`، `test_maximum_dimensions_are_accepted` |
| 6 | إنشاء عرض | `TestCreateShowtime.test_create_valid_showtime` (+ حساب وقت الانشغال) |
| 7 | رفض العروض المتداخلة | `TestShowtimeConflicts.test_overlapping_showtimes_in_same_room_are_rejected` (+ حدود التنظيف) |
| 8 | السماح بصالات مختلفة | `test_overlapping_showtimes_in_different_rooms_are_allowed` |
| 9 | توليد أسماء المقاعد | `TestSeatLabels` (5 اختبارات) |
| 10 | إنشاء حجز | `TestCreateBooking.test_create_valid_booking` |
| 11 | مقاعد غير صالحة | `test_invalid_seat_labels_are_rejected`، `test_unicode_lookalike_digits_are_rejected_without_crashing` |
| 12 | مقاعد مكررة في الطلب | `test_duplicate_seats_in_one_request_are_rejected` |
| 13 | مقاعد محجوزة مسبقاً | `test_already_reserved_seats_are_rejected`، `test_booking_is_all_or_nothing`، `TestDatabaseGuarantees` |
| 14 | حد المقاعد | `test_seat_limit_per_booking` |
| 15 | حساب السعر | `test_price_calculation_uses_integer_cents` |
| 16 | الإلغاء | `TestCancellation.test_cancel_booking_releases_seats_and_keeps_history`، سياسة المهلة |
| 17 | المقاعد بعد الإلغاء | `test_seats_become_available_after_cancellation` |
| 18 | ثبات الإجماليات التاريخية | `test_historical_totals_do_not_change_when_price_changes` |
| 19 | تكرار البيانات التجريبية | `TestSeedData.test_seed_is_repeatable_without_duplicates` (و`..._does_not_erase_existing_data`) |
| 20 | الاستمرارية | `TestPersistence.test_data_survives_closing_and_reopening_the_database`، `TestApiPersistence` |
| 21 | استجابات الـ API | `test_web_api.py` (10 اختبارات) |

اختبارات إضافية: لوحة القيادة (10)، العروض (فلاتر وخريطة المقاعد)، الفيلم المميز، تحويل المنطقة الزمنية، رابط الصورة، قيد `cancelled_at`.

## ثغرة v0.2 واختبار الانحدار
في `data_store.py` القديم: الإدخال `"²"` يمرّ من `isdigit()` ثم يتعطل `int()`. النسخة القديمة **لم تُعدَّل** (محفوظة).
في النظام الجديد تُقبل الأرقام 0-9 الإنجليزية فقط، والاختبار `test_unicode_lookalike_digits_are_rejected_without_crashing` يثبت رفض `A²` و`A٣` و`A１` برسالة طبيعية دون انهيار.

## ما لم يُغطَّ
- تشغيل على **ويندوز**، أو إصدارات Python الأخرى.
- طلبات **متوازية حقيقية** (السباق محاكى باستبدال دالة الفحص، فيُثبت أن القاعدة ترفض الحفظ، لكنه ليس اختبار حمل).
- أي اختبار واجهة أو متصفح (لا توجد واجهة بعد — Phase 3 و7).
- اختبارات أداء.

## اختبار التشغيل اليدوي (نُفّذ فعلاً)
`init_db` ثم `seed_demo` مرتين (الثانية 0 مُنشأ) ثم تشغيل الخادم وطلب النقاط وحجز وإلغاء عبر HTTP وإعادة تشغيل الخادم للتأكد من بقاء البيانات — النتائج التفصيلية في `phases/phase_02_backend.md`.

---
## Phase 3 — اختبارات الصفحات والتحقق البصري

**الأمر:** `python -m unittest discover -s tests -v` ← **143 اختباراً OK** (18 قديماً + 101 backend + **24 جديداً**) بلا تحذيرات.
الملف الجديد `tests/test_web_pages.py` (24 اختباراً) يغطي:

| المجال | أمثلة |
|---|---|
| الرئيسية | قاعدة فارغة (حالة مصممة، لا Hero)، بيانات حقيقية من القاعدة، لا أرقام إدارية ولا تأكيدات حجز وهمية، `Fan concept` موسوم وغير متصدر |
| البدائل | فيلم بلا ملصق/خلفية (fallback)، فيلم بلا وصف (تُخفى الفقرة) |
| الأمان | العناوين مُرمَّزة في HTML وفي JSON المضمَّن (XSS) |
| الصفحات | تفاصيل الفيلم، 404 مصممة للصفحات مع بقاء الـ API بـ JSON، بحث وتصفية الكتالوج، صفحة العروض |
| المقاعد | عدد المقاعد المحجوزة/المتاحة يطابق الـ API، الزر معطّل، **لا حجز يُنشأ**، حالة فارغة |
| الموظفون | الهياكل موسومة «layout foundation / Planned»، أرقام الإدارة = `/api/dashboard` |
| الأصول | الملفات الثابتة والخطوط وكل صورة مسجلة تُخدَّم؛ الصفحات خارج مخطط OpenAPI |
| Seed | `seed_showcase` متكرر ولا يكتب فوق فيلم أنشأه المستخدم |

**ملاحظة صريحة:** هذه الاختبارات تتحقق من HTML والسلوك، **لا من المظهر**. المظهر فُحص بمتصفح Chromium بلا واجهة ولقطات
(انظر القسم 11 في `phases/phase_03_visual_foundation.md`)، وهو **لا يغني عن اختبار على أجهزة حقيقية**.
خطأ في اختباراتي اكتُشف: اختبار افترض ظهور «Today» دائماً (هشّ زمنياً) فأُصلح.

> تحديث المرحلة 4 (جزئية): راجع `docs/phases/phase_04_administration.md` لحالة المنجز والمتبقي. الاختبارات الحالية: 143 ناجحة.

## حالة المرحلة 4 الحالية

| البند | الحالة |
|---|---|
| إدارة الأفلام والتمييز ومحرر الخلفية | منجز |
| إضافة وتعديل الصالات، إضافة وإلغاء العروض | منجز |
| تعديل العروض، دخول الموظفين، البحث | متبقٍ |
| التعريب والتجاوب | جزئي |

تحديث 24/12/2026: أُنجز التنقل الموحد وصفحتا الصالات والعروض وتعديل العرض وإصلاح المعاينة وتصميم صفحة الدخول. المصادقة متبقية.
