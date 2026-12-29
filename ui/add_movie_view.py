"""
add_movie_view.py
-----------------
خاصية: إضافة فيلم.
الواجهة تجمع المدخلات فقط، والتحقق يتم داخل data_store.add_movie.
"""

import customtkinter as ctk
import data_store
from ui import theme
from ui.base_view import BaseView

GENRES = ["Action", "Drama", "Comedy", "Horror", "Sci-Fi", "Romance", "Animation"]


class AddMovieView(BaseView):
    def __init__(self, master):
        super().__init__(master, "Add Movie", "Add a new movie to the cinema catalog.")

        form = ctk.CTkFrame(self.card, fg_color="transparent")
        form.pack(fill="x", padx=32, pady=32)

        ctk.CTkLabel(form, text="Movie title", font=theme.FONT_LABEL,
                     text_color=theme.TEXT, anchor="w").pack(fill="x")
        self.title_entry = ctk.CTkEntry(
            form, placeholder_text="e.g. Inception", height=42, font=theme.FONT_BODY
        )
        self.title_entry.pack(fill="x", pady=(6, 18))

        ctk.CTkLabel(form, text="Genre", font=theme.FONT_LABEL,
                     text_color=theme.TEXT, anchor="w").pack(fill="x")
        self.genre_box = ctk.CTkComboBox(form, values=GENRES, height=42, font=theme.FONT_BODY)
        self.genre_box.set("")  # يمكن الاختيار أو الكتابة يدوياً
        self.genre_box.pack(fill="x", pady=(6, 24))

        ctk.CTkButton(
            form, text="Add Movie", height=44, font=theme.FONT_LABEL,
            fg_color=theme.ACCENT, hover_color=theme.ACCENT_HOVER,
            command=self._submit,
        ).pack(anchor="w")

        # الضغط على Enter يرسل النموذج
        self.title_entry.bind("<Return>", lambda _e: self._submit())

    def _submit(self) -> None:
        ok, message = data_store.add_movie(self.title_entry.get(), self.genre_box.get())
        self.show_message(message, ok)
        if ok:
            self.title_entry.delete(0, "end")
            self.genre_box.set("")
            self.title_entry.focus()
