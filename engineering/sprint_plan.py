"""
engineering/sprint_plan.py
==========================
محاكاة Scrum و Sprint والتطوير التدريجي (Incremental) لنظام حجز السينما.

كيف تشغّله (من مجلد المشروع):
    python engineering/sprint_plan.py

ملف مستقل تماماً: لا يستورد التطبيق ولا الواجهة ولا data_store.

------------------------------------------------------------------
المفاهيم النظرية
------------------------------------------------------------------
- Scrum: إطار عمل يقسّم المشروع إلى دورات قصيرة ثابتة المدة تسمى Sprint.
- Sprint Goal (هدف السبرنت): جملة واحدة واضحة تلخّص "ما القيمة التي سننجزها".
  ليست قائمة مهام؛ هي سبب وجود المهام.
- Definition of Done (تعريف الإنجاز): قائمة شروط متفق عليها؛ المهمة لا تُعدّ منجزة
  إلا إذا حققتها كلها (تعمل + مختبرة + قابلة للعرض...).
- Incremental Delivery (التسليم التدريجي): ينتهي كل Sprint بنسخة متماسكة
  قابلة للتشغيل والمناقشة (v0.1 ثم v0.2 ثم ...)، وليس بكود نصف مكتمل.
- أحداث Scrum في كل Sprint: Planning (تخطيط) ← Daily (متابعة يومية)
  ← Review (عرض الناتج) ← Retrospective (تحسين طريقة العمل).
"""

import sys
from dataclasses import dataclass, field
from typing import List

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass


@dataclass
class Task:
    name: str
    finish_day: int  # اليوم الذي تنتهي فيه المهمة في المحاكاة (1..مدة السبرنت)


@dataclass
class Sprint:
    number: int
    version: str                 # النسخة الناتجة عن هذا السبرنت (Increment)
    goal: str                    # Sprint Goal
    tasks: List[Task]
    review_demo: str             # ماذا نعرض أمام الدكتور في الـ Review؟
    retro_went_well: str
    retro_improve: str
    status: str = "Planned"      # Planned / Done / In Progress
    length_days: int = 5         # سبرنت أسبوع واحد (5 أيام عمل)


# ----------------------------------------------------------------------
# السبرنتات (مرتبطة بما أنجزناه فعلاً في المشروع حتى الآن)
# ----------------------------------------------------------------------
SPRINTS: List[Sprint] = [
    Sprint(
        number=1, version="v0.2", status="Done",
        goal="نظام سينما بقواعد تحقق سليمة وواجهة رسومية حديثة تعمل بالكامل "
             "(إضافة/عرض الأفلام وإضافة/عرض الحجوزات).",
        tasks=[
            Task("فصل البيانات والتحقق في data_store.py (Separation of Concerns)", 1),
            Task("قواعد التحقق: عنوان غير فارغ/غير مكرر، مقاعد 1–10، فيلم موجود", 2),
            Task("ui/theme.py + ui/base_view.py (الأساس المشترك للواجهات)", 3),
            Task("أربع واجهات مستقلة: إضافة/عرض الأفلام وإضافة/عرض الحجوزات", 4),
            Task("main.py: القائمة الجانبية والتنقل بين الواجهات", 5),
        ],
        review_demo="تشغيل python main.py وإضافة فيلم ثم حجز تذكرة وإظهار رسائل التحقق.",
        retro_went_well="فصل المنطق عن الواجهة جعل إضافة كل واجهة سهلاً وسريعاً.",
        retro_improve="التحقق كان يُجرَّب يدوياً في كل مرة، وهذا بطيء وعرضة للنسيان.",
    ),
    Sprint(
        number=2, version="v0.3", status="In Progress",
        goal="رفع الثقة بالنظام: اختبارات آلية لمنطق data_store "
             "وتوثيق الممارسات الهندسية عبر محاكاة قابلة للتشغيل.",
        tasks=[
            Task("tests/test_data_store.py: اختبارات الحالات الصحيحة والحدّية", 2),
            Task("engineering/backlog.py: ترتيب الأولويات واختيار الـ Increment", 3),
            Task("engineering/sprint_plan.py: محاكاة Scrum (هذا الملف)", 4),
            Task("engineering/flow_board.py: لوحة المتابعة وكشف الاختناقات", 5),
        ],
        review_demo="تشغيل الاختبارات في التيرمنال (كلها ناجحة) وتشغيل ملفات engineering/ واحداً واحداً.",
        retro_went_well="الاختبارات تكشف كسر قواعد التحقق فوراً دون تجربة يدوية.",
        retro_improve="يجب أن تُكتب الاختبارات مع الميزة نفسها لا بعدها (الدَّين التقني).",
    ),
    Sprint(
        number=3, version="v0.4", status="Planned",
        goal="عدم ضياع البيانات: حفظ الأفلام والحجوزات وتحميلها عند التشغيل، "
             "مع إضافة البحث عن الأفلام.",
        tasks=[
            Task("حفظ/تحميل البيانات (JSON أو SQLite) داخل data_store فقط", 2),
            Task("تحديث الاختبارات لتغطي الحفظ والتحميل", 3),
            Task("البحث عن فيلم بالاسم أو النوع", 5),
        ],
        review_demo="إغلاق البرنامج وإعادة فتحه مع بقاء البيانات.",
        retro_went_well="(يُملأ بعد انتهاء السبرنت)",
        retro_improve="(يُملأ بعد انتهاء السبرنت)",
    ),
]

# تعريف الإنجاز المشترك لكل السبرنتات
DEFINITION_OF_DONE = [
    "الكود يعمل دون أخطاء عند التشغيل.",
    "قواعد التحقق الجديدة لها اختبارات تنجح.",
    "لا يوجد كسر لميزات سابقة (Regression).",
    "الكود موثّق بتعليقات تشرح الفكرة.",
    "يمكن عرض الناتج أمام الدكتور.",
]


def print_planning(sprint: Sprint) -> None:
    print("\n" + "=" * 72)
    print(f"Sprint {sprint.number}  →  الناتج: {sprint.version}   [{sprint.status}]")
    print("=" * 72)
    print("① Sprint Planning (التخطيط)")
    print(f"   Sprint Goal: {sprint.goal}")
    print(f"   المدة: {sprint.length_days} أيام عمل | عدد المهام: {len(sprint.tasks)}")
    for task in sprint.tasks:
        print(f"     • {task.name}")


def run_daily_progress(sprint: Sprint) -> bool:
    """
    ② Daily Scrum + Burndown مبسّط:
    نعرض لكل يوم ما أُنجز وما بقي، والـ Burndown يجب أن ينزل إلى الصفر
    مع نهاية السبرنت إذا تحقق الهدف.
    """
    print("\n② Daily Scrum + Burndown (المتبقي من المهام كل يوم)")
    total = len(sprint.tasks)
    for day in range(1, sprint.length_days + 1):
        finished_today = [t for t in sprint.tasks if t.finish_day == day]
        finished_so_far = len([t for t in sprint.tasks if t.finish_day <= day])
        remaining = total - finished_so_far
        bar = "█" * remaining + "·" * finished_so_far
        names = "؛ ".join(t.name.split(":")[0] for t in finished_today) or "—"
        print(f"   اليوم {day}: متبقي {remaining}/{total}  {bar}   أُنجز اليوم: {names}")
    return all(t.finish_day <= sprint.length_days for t in sprint.tasks)


def print_review_and_retro(sprint: Sprint, goal_met: bool) -> None:
    print("\n③ Sprint Review (عرض الناتج)")
    print(f"   هل تحقق الـ Sprint Goal؟ {'نعم ✔' if goal_met else 'لا ✖'}")
    print(f"   ما الذي نعرضه؟ {sprint.review_demo}")
    print("\n④ Sprint Retrospective (تحسين طريقة العمل)")
    print(f"   ما الذي سار جيداً؟ {sprint.retro_went_well}")
    print(f"   ما الذي نحسّنه؟   {sprint.retro_improve}")


def print_cumulative_increments() -> None:
    """الفكرة الأهم: كل Sprint يبني فوق السابق، ولا نبدأ من الصفر."""
    print("\n" + "=" * 72)
    print("التسليم التدريجي (Incremental Delivery): ما يملكه المستخدم بعد كل Sprint")
    print("=" * 72)
    print("   v0.1  نموذج نصي أولي (legacy/cli_v0_1.py) — قبل Sprint 1")
    for s in SPRINTS:
        print(f"   {s.version}  بعد Sprint {s.number} [{s.status}]: {s.goal}")
    print("\n   كل نسخة قابلة للتشغيل والعرض، وكل Sprint يضيف قيمة جديدة فوق السابق.")


def main() -> None:
    print("محاكاة Scrum لمشروع Cinema Booking System")
    print("\nتعريف الإنجاز (Definition of Done) المشترك:")
    for rule in DEFINITION_OF_DONE:
        print(f"   ☐ {rule}")

    for sprint in SPRINTS:
        print_planning(sprint)
        # السبرنت المخطَّط (لم يبدأ) لا نحاكي تقدمه اليومي
        if sprint.status == "Planned":
            print("\n   (لم يبدأ بعد — سيُنفَّذ لاحقاً بنفس الدورة: Planning ثم Daily ثم Review ثم Retro)")
            continue
        goal_met = run_daily_progress(sprint)
        print_review_and_retro(sprint, goal_met)

    print_cumulative_increments()


if __name__ == "__main__":
    main()
