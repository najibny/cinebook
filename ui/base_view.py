"""
base_view.py
------------
الصنف الأب لكل الواجهات (Inheritance).
يوفّر: عنوان + وصف + بطاقة للمحتوى + سطر رسائل (نجاح/خطأ) + دورة حياة on_show().
بذلك لا نكرر نفس الكود في كل ملف واجهة (مبدأ DRY).
"""

import customtkinter as ctk
from ui import theme


class BaseView(ctk.CTkFrame):
    def __init__(self, master, title: str, subtitle: str = ""):
        super().__init__(master, fg_color="transparent")

        ctk.CTkLabel(
            self, text=title, font=theme.FONT_TITLE, text_color=theme.TEXT, anchor="w"
        ).pack(fill="x", padx=28, pady=(26, 0))

        ctk.CTkLabel(
            self, text=subtitle, font=theme.FONT_SUBTITLE,
            text_color=theme.TEXT_MUTED, anchor="w",
        ).pack(fill="x", padx=28, pady=(2, 10))

        # سطر الرسائل (يُملأ عبر show_message)
        self.status_label = ctk.CTkLabel(
            self, text="", font=theme.FONT_SMALL, anchor="w"
        )
        self.status_label.pack(fill="x", padx=28, pady=(0, 6))

        # البطاقة التي تضع فيها كل واجهة محتواها
        self.card = ctk.CTkFrame(self, fg_color=theme.CARD, corner_radius=16)
        self.card.pack(fill="both", expand=True, padx=28, pady=(0, 28))

    def show_message(self, text: str, success: bool = True) -> None:
        color = theme.SUCCESS if success else theme.ERROR
        icon = "✔" if success else "✖"
        self.status_label.configure(text=f"{icon}  {text}", text_color=color)

    def clear_message(self) -> None:
        self.status_label.configure(text="")

    def on_show(self) -> None:
        """تُستدعى كل مرة تظهر فيها الواجهة؛ تُعاد كتابتها في الواجهات التي تحتاج تحديث بياناتها."""
        self.clear_message()
