"""
view_movies_view.py
-------------------
خاصية: عرض الأفلام. تُعاد قراءة البيانات في on_show() لتكون القائمة محدّثة دائماً.
"""

import customtkinter as ctk
import data_store
from ui import theme
from ui.base_view import BaseView


class ViewMoviesView(BaseView):
    def __init__(self, master):
        super().__init__(master, "Movies", "All movies currently available.")
        self.list_frame = ctk.CTkScrollableFrame(self.card, fg_color="transparent")
        self.list_frame.pack(fill="both", expand=True, padx=12, pady=12)

    def on_show(self) -> None:
        super().on_show()
        # نمسح الصفوف القديمة ثم نعيد بناءها من البيانات الحالية
        for child in self.list_frame.winfo_children():
            child.destroy()

        movies = data_store.get_movies()
        if not movies:
            ctk.CTkLabel(
                self.list_frame, text="No movies available yet.\nAdd one from the sidebar.",
                font=theme.FONT_BODY, text_color=theme.TEXT_MUTED,
            ).pack(pady=60)
            return

        for index, movie in enumerate(movies, start=1):
            row = ctk.CTkFrame(self.list_frame, fg_color=theme.CARD_ALT, corner_radius=12)
            row.pack(fill="x", pady=5, padx=4)

            ctk.CTkLabel(row, text=f"{index:02d}", font=theme.FONT_LABEL,
                         text_color=theme.ACCENT, width=40).pack(side="left", padx=(14, 4), pady=14)
            ctk.CTkLabel(row, text=movie["title"], font=theme.FONT_BODY,
                         text_color=theme.TEXT, anchor="w").pack(side="left", padx=8)
            ctk.CTkLabel(row, text=movie["genre"], font=theme.FONT_SMALL,
                         text_color=theme.TEXT, fg_color=theme.ACCENT,
                         corner_radius=8, padx=10, pady=2).pack(side="right", padx=14)
