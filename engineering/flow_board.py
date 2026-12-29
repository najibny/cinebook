"""
engineering/flow_board.py
=========================
محاكاة لوحة المتابعة ثلاثية الحقول (Kanban) ومراقبة الاختناقات (Bottlenecks)
على مهام نظام حجز تذاكر السينما.

كيف تشغّله (من مجلد المشروع):
    python engineering/flow_board.py

ملف مستقل تماماً: لا يستورد التطبيق ولا الواجهة ولا data_store.

------------------------------------------------------------------
المفاهيم النظرية
------------------------------------------------------------------
اللوحة (كما في لوحة مثال العيادة) فيها ثلاثة حقول:
    To Do        ← مهام لم تبدأ بعد (طابور الانتظار)
    In Progress  ← مهام نعمل عليها الآن
    Done         ← مهام انتهت فعلاً

قاعدة الحركة: المهمة تنتقل حقلاً واحداً للأمام فقط، وعند انتقالها
"تُزال" من الحقل القديم و"تُضاف" إلى الحقل الجديد (لا تكون في مكانين معاً).

Bottleneck (الاختناق): مرحلة تتكدس فيها المهام فيتباطأ تدفق العمل كله.
كيف نكشفه هنا؟ بإشارتين:
  1) تجاوز حد العمل الجاري WIP Limit (الحد الأقصى لما نعمل عليه بالتوازي).
  2) الركود: مرّت عدة حركات ولم تصل أي مهمة إلى Done رغم وجود مهام قيد التنفيذ.

الفكرة العملية: "ابدأ بإنهاء ما بدأته قبل أن تبدأ شيئاً جديداً" (Stop starting, start finishing).
"""

import sys
from typing import Dict, List

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

TODO = "To Do"
DOING = "In Progress"
DONE = "Done"
COLUMNS = [TODO, DOING, DONE]  # الترتيب مهم: الحركة دائماً إلى الأمام

# معنى كل حقل بالعربية
MEANING = {
    TODO: "مهام لم تبدأ بعد",
    DOING: "قيد التنفيذ/المراجعة الآن",
    DONE: "منجزة ومراجَعة",
}


class FlowBoard:
    def __init__(self, wip_limit: int = 2, stagnation_moves: int = 3):
        self.wip_limit = wip_limit                # حد المهام المتوازية في In Progress
        self.stagnation_moves = stagnation_moves  # عدد الحركات دون إنجاز يُعدّ ركوداً
        self.columns: Dict[str, List[str]] = {c: [] for c in COLUMNS}
        self.moves_since_last_done = 0
        self.step = 0

    # ---------- العمليات الأساسية ----------
    def add_task(self, name: str) -> None:
        """أي مهمة جديدة تبدأ دائماً في To Do."""
        self.columns[TODO].append(name)

    def _find(self, name: str) -> str:
        for column, tasks in self.columns.items():
            if name in tasks:
                return column
        raise KeyError(f"المهمة غير موجودة: {name}")

    def move(self, name: str) -> None:
        """
        ينقل المهمة إلى الحقل التالي.
        تُزال من الحقل الحالي (remove) وتُضاف إلى الحقل التالي (append).
        """
        current = self._find(name)
        index = COLUMNS.index(current)
        if index == len(COLUMNS) - 1:
            print(f"   (المهمة '{name}' منجزة أصلاً ولا يوجد حقل بعد Done)")
            return

        destination = COLUMNS[index + 1]
        self.columns[current].remove(name)
        self.columns[destination].append(name)

        self.step += 1
        # عدّاد الركود: يُصفَّر عند الوصول إلى Done ويزيد في غير ذلك
        self.moves_since_last_done = 0 if destination == DONE else self.moves_since_last_done + 1

        print(f"\n▶ الخطوة {self.step}: '{name}'  {current}  →  {destination}")

    # ---------- كشف الاختناق ----------
    def detect_bottlenecks(self) -> List[str]:
        alerts = []
        in_progress = len(self.columns[DOING])

        if in_progress > self.wip_limit:
            alerts.append(
                f"تجاوز حد العمل الجاري: {in_progress} مهام في In Progress "
                f"بينما الحد المسموح {self.wip_limit}. نحن نبدأ أكثر مما ننهي."
            )
        if in_progress > 0 and self.moves_since_last_done >= self.stagnation_moves:
            alerts.append(
                f"ركود: {self.moves_since_last_done} حركات متتالية دون أن تصل أي مهمة إلى Done. "
                f"المهام تتكدس في In Progress ولا تخرج منها."
            )
        return alerts

    # ---------- العرض ----------
    def render(self) -> None:
        for column in COLUMNS:
            tasks = self.columns[column]
            limit_note = f" (الحد {self.wip_limit})" if column == DOING else ""
            print(f"   [{column}] {MEANING[column]} — العدد: {len(tasks)}{limit_note}")
            for task in tasks:
                print(f"        • {task}")

        alerts = self.detect_bottlenecks()
        if alerts:
            print("   ⚠ اختناق (Bottleneck) في مرحلة In Progress:")
            for alert in alerts:
                print(f"      - {alert}")
        else:
            print("   ✔ التدفق سليم: لا يوجد اختناق.")


def main() -> None:
    # مهام حقيقية من مشروع السينما
    T1 = "إضافة فيلم (data_store.add_movie)"
    T2 = "مراجعة قواعد تحقق العنوان (فارغ/مكرر)"
    T3 = "مراجعة قواعد تحقق المقاعد والأسماء (1–10)"
    T4 = "بناء واجهة حجز التذاكر"
    T5 = "اختبار/مراجعة تدفق الحجز"
    T6 = "بناء واجهة عرض الأفلام"
    all_tasks = [T1, T2, T3, T4, T5, T6]

    board = FlowBoard(wip_limit=2, stagnation_moves=3)
    for task in all_tasks:
        board.add_task(task)

    print("=" * 72)
    print("لوحة المتابعة الثلاثية لمشروع Cinema Booking System")
    print("=" * 72)
    print("الحالة الابتدائية: كل المهام في To Do")
    board.render()

    # ------------------------------------------------------------------
    # المرحلة أ: الخطأ الشائع — نبدأ مهاماً كثيرة دون إنهاء أي منها
    # ------------------------------------------------------------------
    print("\n" + "#" * 72)
    print("المرحلة أ: نبدأ عدة مهام بالتوازي دون أن ننهي شيئاً")
    print("#" * 72)
    for task in [T1, T2, T3, T4, T5]:
        board.move(task)
        board.render()

    print("\n>>> التشخيص: In Progress ممتلئ بخمس مهام ولا شيء في Done."
          "\n    كل مهمة تنتظر الأخرى (المراجعة تنتظر البناء، والاختبار ينتظر الواجهة)،"
          "\n    فلا يخرج شيء قابل للتسليم رغم أن الجميع 'مشغول'.")

    # ------------------------------------------------------------------
    # المرحلة ب: العلاج — نتوقف عن البدء وننهي ما بدأناه
    # ------------------------------------------------------------------
    print("\n" + "#" * 72)
    print("المرحلة ب: العلاج — نُنهي المهام الجارية أولاً (Stop starting, start finishing)")
    print("#" * 72)
    # ننهي أربع مهام (T1..T4) فيبقى في In Progress مهمة واحدة فقط (T5) وهي ضمن الحد
    for task in [T1, T2, T3, T4]:
        board.move(task)  # In Progress → Done (تُزال من In Progress وتُضاف إلى Done)
        board.render()

    # الآن In Progress عاد ضمن الحد، فيمكننا سحب مهمة جديدة بأمان
    print("\n>>> الآن In Progress ضمن الحد المسموح، فنسحب مهمة جديدة من To Do:")
    board.move(T6)
    board.render()

    # ------------------------------------------------------------------
    # الخلاصة
    # ------------------------------------------------------------------
    print("\n" + "=" * 72)
    print("الخلاصة")
    print("=" * 72)
    print(f"   مهام منجزة: {len(board.columns[DONE])} من {len(all_tasks)}")
    print("   • الاختناق يظهر عندما يتجاوز In Progress حدّه أو تركد الحركة دون إنجاز.")
    print("   • العلاج ليس العمل أسرع، بل تقليل العمل المتوازي وإنهاء المهام قبل بدء غيرها.")
    print("   • اللوحة تجعل المشكلة مرئية فنراها بدل أن نشعر فقط أن 'كل شيء متأخر'.")


if __name__ == "__main__":
    main()
