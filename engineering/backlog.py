"""
engineering/backlog.py
======================
محاكاة هندسية: Product Backlog + ترتيب الأولويات + اختيار أول Increment
لنظام حجز تذاكر السينما.

كيف تشغّله (من مجلد المشروع):
    python engineering/backlog.py

ملاحظة: هذا الملف مستقل تماماً؛ لا يستورد main.py ولا ui/ ولا data_store.py،
ولا يؤثر على التطبيق الرسومي بأي شكل.

------------------------------------------------------------------
المفاهيم النظرية التي يحاكيها الملف
------------------------------------------------------------------
1) Product Backlog (قائمة المنتج):
   قائمة مرتبة بكل ما نريده من النظام. كل عنصر له: أولوية، جهد تقديري، وقيمة للمستخدم.
   القائمة "حيّة": تتغير وتُعاد ترتيبها كلما تعلّمنا شيئاً جديداً.

2) Increment (الزيادة):
   قطعة صغيرة من النظام تعمل فعلاً ويمكن عرضها واختبارها، وليست "جزءاً مكسوراً".
   بدل أن نبني النظام كله ثم نكتشف الأخطاء في النهاية (Big Bang)،
   نبني شريحة صغيرة تعمل ثم نضيف عليها (تماماً كما فعلنا: v0.1 ثم v0.2 ...).

3) كيف نختار أول Increment؟ نسأل ثلاثة أسئلة:
   - هل عنصر الأولوية High؟ (القيمة)
   - هل كل ما يعتمد عليه موجود؟ (الاعتمادية Dependencies: لا حجز بدون أفلام)
   - هل يتسع في "سعة" الـ Increment؟ (الجهد الإجمالي ≤ السعة)
"""

import sys
from dataclasses import dataclass, field
from enum import IntEnum
from typing import List

# لعرض الحروف العربية بشكل صحيح في التيرمنال (خصوصاً على ويندوز)
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass


class Priority(IntEnum):
    """
    الأولوية كرقم: الأصغر = الأهم.
    استخدمنا IntEnum حتى يمكن ترتيب العناصر مباشرة (HIGH=1 قبل MEDIUM=2 قبل LOW=3).
    """
    HIGH = 1
    MEDIUM = 2
    LOW = 3


@dataclass
class BacklogItem:
    """عنصر واحد في الـ Backlog (يقابل User Story مبسّطة)."""
    item_id: str                 # معرّف ثابت، مثل PB-01
    title: str                   # ماذا نريد؟
    priority: Priority           # مدى أهميته
    effort: int                  # جهد تقديري بالنقاط (Story Points): 1 صغير ... 3 كبير
    user_value: str              # القيمة التي يحصل عليها المستخدم
    rationale: str               # المبرر الهندسي لهذه الأولوية
    depends_on: List[str] = field(default_factory=list)  # عناصر يجب أن تسبقه
    done: bool = False


# ----------------------------------------------------------------------
# محتوى الـ Product Backlog الخاص بنظام السينما
# ملاحظة: ترتيب الـ id هنا هو "الترتيب التجاري" عندما تتساوى الأولوية.
# ----------------------------------------------------------------------
PRODUCT_BACKLOG: List[BacklogItem] = [
    BacklogItem(
        "PB-01", "إضافة فيلم (Add Movie)", Priority.HIGH, 2,
        "موظف الشباك يستطيع تسجيل الأفلام المعروضة.",
        "أساس النظام: بدون أفلام لا يوجد شيء يمكن حجزه، وكل الميزات الأخرى تعتمد عليه.",
    ),
    BacklogItem(
        "PB-02", "عرض الأفلام (View Movies)", Priority.HIGH, 1,
        "يرى الموظف قائمة الأفلام فيتأكد أن ما أدخله تم حفظه.",
        "جهد صغير وقيمة كبيرة: يجعل PB-01 قابلاً للتحقق منه بالعين.",
        depends_on=["PB-01"],
    ),
    BacklogItem(
        "PB-03", "التحقق من عنوان الفيلم: غير فارغ وغير مكرر", Priority.HIGH, 1,
        "لا تظهر في القائمة أفلام بلا اسم أو بنفس الاسم مرتين.",
        "الخطأ في بيانات الأساس ينتقل إلى كل الحجوزات لاحقاً؛ إصلاحه مبكراً أرخص بكثير.",
        depends_on=["PB-01"],
    ),
    BacklogItem(
        "PB-04", "حجز تذكرة لفيلم موجود (Add Booking)", Priority.HIGH, 3,
        "الزبون يحجز مقاعد لفيلم حقيقي من القائمة. هذه هي القيمة التجارية الجوهرية.",
        "هي سبب وجود النظام، لكنها أكبر عنصر جهداً وتعتمد على وجود الأفلام أولاً.",
        depends_on=["PB-01"],
    ),
    BacklogItem(
        "PB-05", "التحقق من عدد المقاعد (1–10) ومنع الحجز غير الصالح", Priority.HIGH, 1,
        "لا يُقبل حجز بصفر مقاعد أو 11 أو قيمة غير رقمية.",
        "قاعدة عمل (Business Rule): الحجز الخاطئ يسبب مشاكل مباشرة للسينما.",
        depends_on=["PB-04"],
    ),
    BacklogItem(
        "PB-06", "عرض الحجوزات (View Bookings)", Priority.MEDIUM, 1,
        "الموظف يراجع الحجوزات القائمة وعدد المقاعد المحجوزة.",
        "مهم للمتابعة، لكن النظام يمكنه الحجز حتى بدونه مؤقتاً.",
        depends_on=["PB-04"],
    ),
    BacklogItem(
        "PB-07", "واجهة رسومية حديثة (CustomTkinter GUI)", Priority.MEDIUM, 3,
        "تجربة استخدام أسهل وأجمل من سطر الأوامر.",
        "تحسّن الاستخدام ولا تغيّر المنطق؛ نبنيها بعد أن يستقر المنطق حتى لا نعيد كتابتها.",
        depends_on=["PB-02", "PB-04"],
    ),
    BacklogItem(
        "PB-08", "حفظ البيانات (JSON / SQLite)", Priority.MEDIUM, 3,
        "لا تضيع الأفلام والحجوزات عند إغلاق البرنامج.",
        "مهم جداً للاستخدام الحقيقي، لكن نؤجله حتى تثبت شكل البيانات (تغيير الشكل بعد الحفظ مكلف).",
        depends_on=["PB-04"],
    ),
    BacklogItem(
        "PB-09", "البحث عن فيلم بالاسم أو النوع", Priority.LOW, 2,
        "الوصول السريع لفيلم عندما تكبر القائمة.",
        "تحسين مريح (Nice-to-have)، لا قيمة له قبل أن تكبر البيانات.",
        depends_on=["PB-02"],
    ),
]


def sort_backlog(items: List[BacklogItem]) -> List[BacklogItem]:
    """الترتيب: الأولوية أولاً، وعند التساوي حسب الترتيب التجاري (item_id)."""
    return sorted(items, key=lambda item: (item.priority, item.item_id))


def select_increment(items: List[BacklogItem], capacity: int) -> List[BacklogItem]:
    """
    اختيار الـ Increment التالي بقاعدة بسيطة وقابلة للشرح (Greedy):
      1) نمرّ على العناصر بحسب ترتيب الأولوية.
      2) نقبل العنصر إذا: (أ) لم يُنجز بعد، (ب) كل اعتمادياته منجزة أو مختارة معنا،
         (ج) الجهد الكلي بعد إضافته لا يتجاوز السعة.
      3) نكرر المرور حتى لا يتغير شيء، لأن قبول عنصر قد يفتح الباب لعنصر يعتمد عليه
         (مثلاً: PB-05 يحتاج PB-04 المختار في نفس المرحلة).
    """
    done_ids = {i.item_id for i in items if i.done}
    selected: List[BacklogItem] = []
    total_effort = 0

    changed = True
    while changed:
        changed = False
        for item in sort_backlog(items):
            if item.done or item in selected:
                continue
            selected_ids = {s.item_id for s in selected}
            deps_ok = all(d in done_ids or d in selected_ids for d in item.depends_on)
            fits = total_effort + item.effort <= capacity
            if deps_ok and fits:
                selected.append(item)
                total_effort += item.effort
                changed = True
    return sort_backlog(selected)


def print_backlog(items: List[BacklogItem]) -> None:
    print("=" * 72)
    print("Product Backlog لنظام حجز تذاكر السينما (مرتب حسب الأولوية)")
    print("=" * 72)
    for item in sort_backlog(items):
        deps = ", ".join(item.depends_on) if item.depends_on else "لا شيء"
        print(f"[{item.priority.name:<6}] {item.item_id}  {item.title}  (جهد: {item.effort})")
        print(f"          القيمة   : {item.user_value}")
        print(f"          المبرر   : {item.rationale}")
        print(f"          يعتمد على: {deps}")
        print("-" * 72)


def explain_first_increment(items: List[BacklogItem], capacity: int) -> None:
    first = select_increment(items, capacity)
    print("\n" + "=" * 72)
    print(f"اختيار أول Increment (السعة = {capacity} نقاط جهد)")
    print("=" * 72)
    for item in first:
        print(f"  ✔ {item.item_id}  {item.title}  (جهد: {item.effort})")
    print(f"\nالجهد الكلي: {sum(i.effort for i in first)} / {capacity}")

    print("\nلماذا هذا الاختيار؟")
    print("  1) كلها High وليس لها اعتمادية خارج المجموعة، فتشكّل شريحة متماسكة.")
    print("  2) النتيجة 'كتالوج أفلام' يعمل فعلاً: يُضاف، يُعرض، ويُتحقق منه.")
    print("     يمكن عرضه أمام الدكتور واختباره الآن (قيمة حقيقية للمستخدم).")
    print("  3) لم نختر PB-04 (الحجز) أولاً رغم أهميته: جهده كبير يتجاوز السعة")
    print("     مع العناصر السابقة، ويحتاج أفلاماً موجودة أصلاً.")
    print("  4) لم نختر الواجهة الرسومية أولاً: هي غلاف للمنطق، ولا قيمة")
    print("     لغلاف جميل فوق منطق لم يُختبر بعد.")


def simulate_roadmap(items: List[BacklogItem], capacity: int) -> None:
    """محاكاة التسليم التدريجي: نكرر اختيار Increment ثم نعتبره منجزاً."""
    print("\n" + "=" * 72)
    print("خارطة الطريق: Increments متتالية (Incremental Delivery)")
    print("=" * 72)
    number = 1
    while True:
        chosen = select_increment(items, capacity)
        if not chosen:
            break
        titles = " + ".join(i.item_id for i in chosen)
        print(f"Increment {number}: {titles}  (جهد {sum(i.effort for i in chosen)})")
        for i in chosen:
            print(f"      - {i.title}")
            i.done = True
        number += 1
    print("\nكل Increment ينتهي بنظام يعمل أكثر من السابق، ويمكن عرضه واختباره.")


def main() -> None:
    CAPACITY = 5  # سعة الـ Increment الواحد (فريق صغير = طالب واحد)

    print_backlog(PRODUCT_BACKLOG)
    explain_first_increment(PRODUCT_BACKLOG, CAPACITY)

    # نعمل على نسخة حتى لا نعدّل القائمة الأصلية أثناء المحاكاة
    import copy
    simulate_roadmap(copy.deepcopy(PRODUCT_BACKLOG), CAPACITY)


if __name__ == "__main__":
    main()
