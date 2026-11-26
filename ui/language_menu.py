"""Globe language selector button and custom popover menu for the Top 10 languages."""

from __future__ import annotations

from typing import Callable, Optional

import customtkinter as ctk

from core.i18n import SUPPORTED_LANGUAGES, I18nManager


class LanguagePopover(ctk.CTkToplevel):
    """Frameless dropdown popover listing supported languages with native names."""

    def __init__(
        self,
        anchor_widget: ctk.CTkBaseClass,
        i18n: I18nManager,
        on_select: Callable[[str], None],
        on_close: Callable[[], None],
    ) -> None:
        super().__init__(anchor_widget.winfo_toplevel())
        self._on_select = on_select
        self._on_close = on_close
        self._closed = False

        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.configure(fg_color=("gray90", "#1E293B"))

        container = ctk.CTkFrame(
            self,
            corner_radius=10,
            border_width=1,
            border_color=("gray70", "#475569"),
            fg_color=("white", "#0F172A"),
        )
        container.pack(fill="both", expand=True, padx=2, pady=2)
        container.grid_columnconfigure(0, weight=1)

        header = ctk.CTkLabel(
            container,
            text=f"🌐  {i18n.t('select_language')}",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=("gray35", "gray70"),
            anchor="w",
        )
        header.grid(row=0, column=0, sticky="ew", padx=12, pady=(10, 6))

        active_code = i18n.language
        for idx, lang in enumerate(SUPPORTED_LANGUAGES, start=1):
            is_active = lang.code == active_code
            check_prefix = "✓  " if is_active else "    "
            btn_text = f"{check_prefix}{lang.native_name}  ({lang.short_code})"

            btn = ctk.CTkButton(
                container,
                text=btn_text,
                anchor="w",
                height=30,
                corner_radius=6,
                font=ctk.CTkFont(size=13, weight="bold" if is_active else "normal"),
                fg_color=("#2563EB", "#1D4ED8") if is_active else "transparent",
                hover_color=("#1D4ED8", "#2563EB") if is_active else ("gray88", "#1E293B"),
                text_color="white" if is_active else ("gray15", "gray90"),
                command=lambda code=lang.code: self._choose(code),
            )
            btn.grid(
                row=idx,
                column=0,
                sticky="ew",
                padx=8,
                pady=(2, 8 if idx == len(SUPPORTED_LANGUAGES) else 2),
            )

        self.update_idletasks()
        self._position_below(anchor_widget)

        self.bind("<Escape>", lambda _e: self.close())
        self.bind("<FocusOut>", self._handle_focus_out)
        self.focus_force()

    def _position_below(self, anchor: ctk.CTkBaseClass) -> None:
        """Align the popover directly underneath *anchor*, staying on-screen."""
        width = max(230, self.winfo_reqwidth())
        height = self.winfo_reqheight()

        anchor_x = anchor.winfo_rootx()
        anchor_y = anchor.winfo_rooty()
        anchor_w = anchor.winfo_width()
        anchor_h = anchor.winfo_height()

        screen_w = self.winfo_screenwidth()
        screen_h = self.winfo_screenheight()

        x = anchor_x + anchor_w - width
        y = anchor_y + anchor_h + 6

        if x < 8:
            x = 8
        elif x + width > screen_w - 8:
            x = screen_w - width - 8

        if y + height > screen_h - 16:
            y = max(8, anchor_y - height - 6)

        self.geometry(f"{width}x{height}+{x}+{y}")

    def _handle_focus_out(self, _event: object) -> None:
        """Dismiss popover when focus moves outside its child widgets."""
        self.after(60, self._check_focus_still_inside)

    def _check_focus_still_inside(self) -> None:
        if self._closed:
            return
        try:
            focused = self.focus_get()
            if focused is None or focused.winfo_toplevel() != self:
                self.close()
        except Exception:
            self.close()

    def _choose(self, lang_code: str) -> None:
        """Select *lang_code*, close popover, and invoke callback."""
        self.close()
        self._on_select(lang_code)

    def close(self) -> None:
        """Destroy the popover cleanly once."""
        if self._closed:
            return
        self._closed = True
        try:
            self.destroy()
        finally:
            self._on_close()


class GlobeLanguageButton(ctk.CTkButton):
    """Compact Globe trigger button (`🌐 EN ▾`) that toggles ``LanguagePopover``."""

    def __init__(
        self,
        master: ctk.CTkBaseClass,
        i18n: I18nManager,
        on_language_selected: Callable[[str], None],
    ) -> None:
        self._i18n = i18n
        self._on_language_selected = on_language_selected
        self._popover: Optional[LanguagePopover] = None

        super().__init__(
            master,
            text=self._format_label(),
            width=88,
            height=28,
            corner_radius=8,
            font=ctk.CTkFont(size=12, weight="bold"),
            fg_color=("gray82", "#1E293B"),
            hover_color=("gray74", "#334155"),
            text_color=("gray10", "gray95"),
            border_width=1,
            border_color=("gray70", "#475569"),
            command=self._toggle_popover,
        )

    def _format_label(self) -> str:
        return f"🌐 {self._i18n.language_info.short_code} ▾"

    def refresh_label(self) -> None:
        """Update button badge after a language change."""
        self.configure(text=self._format_label())

    def _toggle_popover(self) -> None:
        if self._popover is not None:
            self._popover.close()
            return

        self._popover = LanguagePopover(
            anchor_widget=self,
            i18n=self._i18n,
            on_select=self._on_language_selected,
            on_close=self._clear_popover_ref,
        )

    def _clear_popover_ref(self) -> None:
        self._popover = None
