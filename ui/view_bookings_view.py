"""
view_bookings_view.py
---------------------
خاصية: عرض الحجوزات مع ملخص سريع (عدد الحجوزات وإجمالي المقاعد).
"""

import customtkinter as ctk
import data_store
from ui import theme
from ui.base_view import BaseView


class ViewBookingsView(BaseView):
    def __init__(self, master):
        super().__init__(master, "Bookings", "All current bookings.")

        self.summary_label = ctk.CTkLabel(
            self.card, text="", font=theme.FONT_SMALL, text_color=theme.TEXT_MUTED, anchor="w"
        )
        self.summary_label.pack(fill="x", padx=24, pady=(16, 0))

        self.list_frame = ctk.CTkScrollableFrame(self.card, fg_color="transparent")
        self.list_frame.pack(fill="both", expand=True, padx=12, pady=12)

    def on_show(self) -> None:
        super().on_show()
        for child in self.list_frame.winfo_children():
            child.destroy()

        bookings = data_store.get_bookings()
        total_seats = sum(b["seats"] for b in bookings)
        self.summary_label.configure(
            text=f"{len(bookings)} booking(s)  •  {total_seats} seat(s) reserved"
        )

        if not bookings:
            ctk.CTkLabel(
                self.list_frame, text="No bookings found.",
                font=theme.FONT_BODY, text_color=theme.TEXT_MUTED,
            ).pack(pady=60)
            return

        for index, b in enumerate(bookings, start=1):
            row = ctk.CTkFrame(self.list_frame, fg_color=theme.CARD_ALT, corner_radius=12)
            row.pack(fill="x", pady=5, padx=4)

            ctk.CTkLabel(row, text=f"{index:02d}", font=theme.FONT_LABEL,
                         text_color=theme.ACCENT, width=40).pack(side="left", padx=(14, 4), pady=14)
            ctk.CTkLabel(row, text=b["customer"], font=theme.FONT_BODY,
                         text_color=theme.TEXT, anchor="w").pack(side="left", padx=8)
            ctk.CTkLabel(row, text=f"→  {b['movie']}", font=theme.FONT_SMALL,
                         text_color=theme.TEXT_MUTED).pack(side="left", padx=8)
            ctk.CTkLabel(row, text=f"{b['seats']} seat(s)", font=theme.FONT_SMALL,
                         text_color=theme.TEXT, fg_color=theme.ACCENT,
                         corner_radius=8, padx=10, pady=2).pack(side="right", padx=14)
