"""
main.py - Cinema Booking System (v0.2 - GUI Prototype)
------------------------------------------------------
دور هذا الملف: "ربط" الأجزاء فقط (Composition):
  - ينشئ النافذة والقائمة الجانبية.
  - يسجّل كل واجهة (Feature) في قاموس واحد.
  - يبدّل بين الواجهات دون أن يعرف تفاصيلها الداخلية.
إضافة خاصية جديدة = ملف واجهة جديد + سطر واحد في VIEWS.
"""

import customtkinter as ctk

from ui import theme
from ui.add_movie_view import AddMovieView
from ui.view_movies_view import ViewMoviesView
from ui.add_booking_view import AddBookingView
from ui.view_bookings_view import ViewBookingsView

# (المفتاح، النص في القائمة، صنف الواجهة)
VIEWS = [
    ("add_movie",     "🎬  Add Movie",     AddMovieView),
    ("view_movies",   "📽  Movies",         ViewMoviesView),
    ("add_booking",   "🎟  New Booking",    AddBookingView),
    ("view_bookings", "📋  Bookings",       ViewBookingsView),
]


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Cinema Booking System v0.2")
        self.geometry("1000x640")
        self.minsize(860, 560)
        self.configure(fg_color=theme.BG)

        self.nav_buttons = {}
        self.views = {}
        self.current_key = None

        self._build_sidebar()
        self._build_content()
        self.show_view(VIEWS[0][0])

    def _build_sidebar(self) -> None:
        sidebar = ctk.CTkFrame(self, width=230, corner_radius=0, fg_color=theme.SIDEBAR)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        ctk.CTkLabel(sidebar, text="🍿 CineBook", font=(theme.FONT_FAMILY, 22, "bold"),
                     text_color=theme.TEXT).pack(padx=24, pady=(28, 2), anchor="w")
        ctk.CTkLabel(sidebar, text="Booking System", font=theme.FONT_SMALL,
                     text_color=theme.TEXT_MUTED).pack(padx=24, pady=(0, 24), anchor="w")

        for key, label, _cls in VIEWS:
            btn = ctk.CTkButton(
                sidebar, text=label, anchor="w", height=44, corner_radius=10,
                font=theme.FONT_BODY, fg_color="transparent", text_color=theme.TEXT,
                hover_color=theme.CARD_ALT,
                command=lambda k=key: self.show_view(k),
            )
            btn.pack(fill="x", padx=14, pady=3)
            self.nav_buttons[key] = btn

        ctk.CTkLabel(sidebar, text="v0.2 • In-memory data", font=theme.FONT_SMALL,
                     text_color=theme.TEXT_MUTED).pack(side="bottom", pady=18)

    def _build_content(self) -> None:
        self.content = ctk.CTkFrame(self, fg_color="transparent")
        self.content.pack(side="left", fill="both", expand=True)
        # ننشئ كل الواجهات مرة واحدة ونخفيها؛ نُظهر الواجهة المطلوبة عند الحاجة
        for key, _label, view_cls in VIEWS:
            self.views[key] = view_cls(self.content)

    def show_view(self, key: str) -> None:
        if self.current_key:
            self.views[self.current_key].pack_forget()
            self.nav_buttons[self.current_key].configure(fg_color="transparent")

        self.current_key = key
        self.nav_buttons[key].configure(fg_color=theme.ACCENT)
        self.views[key].pack(fill="both", expand=True)
        self.views[key].on_show()  # تحديث البيانات عند كل ظهور


if __name__ == "__main__":
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("blue")
    App().mainloop()
