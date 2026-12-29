"""
add_booking_view.py
-------------------
خاصية: إضافة حجز.
اختيار الفيلم من قائمة منسدلة (بدل الكتابة اليدوية) يمنع خطأ حجز فيلم غير موجود من الأساس.
"""

import customtkinter as ctk
import data_store
from ui import theme
from ui.base_view import BaseView

NO_MOVIES_TEXT = "No movies available"


class AddBookingView(BaseView):
    def __init__(self, master):
        super().__init__(master, "New Booking", "Reserve seats for a customer.")

        form = ctk.CTkFrame(self.card, fg_color="transparent")
        form.pack(fill="x", padx=32, pady=32)

        ctk.CTkLabel(form, text="Customer name", font=theme.FONT_LABEL,
                     text_color=theme.TEXT, anchor="w").pack(fill="x")
        self.customer_entry = ctk.CTkEntry(
            form, placeholder_text="e.g. Ahmed Ali", height=42, font=theme.FONT_BODY
        )
        self.customer_entry.pack(fill="x", pady=(6, 18))

        ctk.CTkLabel(form, text="Movie", font=theme.FONT_LABEL,
                     text_color=theme.TEXT, anchor="w").pack(fill="x")
        self.movie_box = ctk.CTkComboBox(
            form, values=[NO_MOVIES_TEXT], height=42, font=theme.FONT_BODY, state="readonly"
        )
        self.movie_box.pack(fill="x", pady=(6, 18))

        ctk.CTkLabel(
            form, text=f"Number of seats (1-{data_store.MAX_SEATS_PER_BOOKING})",
            font=theme.FONT_LABEL, text_color=theme.TEXT, anchor="w",
        ).pack(fill="x")
        self.seats_entry = ctk.CTkEntry(form, placeholder_text="e.g. 2", height=42, font=theme.FONT_BODY)
        self.seats_entry.pack(fill="x", pady=(6, 24))

        ctk.CTkButton(
            form, text="Confirm Booking", height=44, font=theme.FONT_LABEL,
            fg_color=theme.ACCENT, hover_color=theme.ACCENT_HOVER,
            command=self._submit,
        ).pack(anchor="w")

    def on_show(self) -> None:
        super().on_show()
        # تحديث قائمة الأفلام لأنها قد تكون تغيّرت منذ آخر زيارة
        titles = data_store.get_movie_titles()
        self.movie_box.configure(values=titles or [NO_MOVIES_TEXT])
        self.movie_box.set(titles[0] if titles else NO_MOVIES_TEXT)

    def _submit(self) -> None:
        ok, message = data_store.add_booking(
            self.customer_entry.get(), self.movie_box.get(), self.seats_entry.get()
        )
        self.show_message(message, ok)
        if ok:
            self.customer_entry.delete(0, "end")
            self.seats_entry.delete(0, "end")
