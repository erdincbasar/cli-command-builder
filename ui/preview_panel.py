"""Live command preview panel with localized badges, root-drive alerts, and copy feedback."""

from __future__ import annotations

from typing import Optional

import customtkinter as ctk

from core.command_builder import CommandBuildResult
from core.i18n import I18nManager


class PreviewPanel(ctk.CTkFrame):
    """Displays the compiled CLI command, risk warnings, and one-click copy."""

    _NORMAL_BORDER = ("gray75", "gray30")
    _DANGER_BORDER = ("#EA580C", "#F97316")
    _CRITICAL_BORDER = ("#DC2626", "#EF4444")

    def __init__(self, master: ctk.CTkBaseClass, i18n: I18nManager) -> None:
        super().__init__(
            master,
            corner_radius=10,
            border_width=2,
            border_color=self._NORMAL_BORDER,
        )
        self.grid_columnconfigure(0, weight=1)

        self._i18n = i18n
        self._current_command: str = ""
        self._last_result: Optional[CommandBuildResult] = None
        self._copy_reset_after_id: Optional[str] = None

        # Top row: Shell badge + Status text + Copy button
        top_bar = ctk.CTkFrame(self, fg_color="transparent")
        top_bar.grid(row=0, column=0, sticky="ew", padx=16, pady=(12, 6))
        top_bar.grid_columnconfigure(2, weight=1)

        self._shell_badge = ctk.CTkLabel(
            top_bar,
            text="CMD",
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color="white",
            fg_color="#334155",
            corner_radius=6,
            padx=10,
            pady=3,
        )
        self._shell_badge.grid(row=0, column=0, sticky="w")

        self._status_label = ctk.CTkLabel(
            top_bar,
            text=self._i18n.t("live_preview"),
            font=ctk.CTkFont(size=12),
            text_color=("gray35", "gray70"),
        )
        self._status_label.grid(row=0, column=1, sticky="w", padx=(10, 0))

        self._copy_button = ctk.CTkButton(
            top_bar,
            text=self._i18n.t("copy_command"),
            width=150,
            height=32,
            font=ctk.CTkFont(size=13, weight="bold"),
            fg_color=("#2563EB", "#1D4ED8"),
            hover_color=("#1D4ED8", "#2563EB"),
            command=self.copy_to_clipboard,
        )
        self._copy_button.grid(row=0, column=3, sticky="e")

        # Warning banner (hidden unless high-risk or root-drive warnings are active)
        self._warning_frame = ctk.CTkFrame(
            self,
            fg_color=("#FEF2F2", "#3B1515"),
            border_width=2,
            border_color=("#DC2626", "#EF4444"),
            corner_radius=8,
        )
        self._warning_frame.grid_columnconfigure(0, weight=1)
        self._warning_label = ctk.CTkLabel(
            self._warning_frame,
            text="",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=("#991B1B", "#FCA5A5"),
            justify="left",
            anchor="w",
            wraplength=760,
        )
        self._warning_label.grid(row=0, column=0, sticky="ew", padx=12, pady=8)

        # Monospace command preview box
        self._command_box = ctk.CTkTextbox(
            self,
            height=96,
            font=ctk.CTkFont(family="Consolas", size=14),
            corner_radius=8,
            wrap="word",
            fg_color=("gray95", "#0F172A"),
            text_color=("#0F172A", "#E2E8F0"),
        )
        self._command_box.grid(row=2, column=0, sticky="ew", padx=16, pady=(6, 14))
        self._command_box.configure(state="disabled")

    def update_preview(self, result: CommandBuildResult) -> None:
        """Render the latest compiled command, shell badge, and safety state."""
        self._last_result = result
        self._current_command = result.command

        # Shell badge styling
        if result.shell == "powershell":
            self._shell_badge.configure(text="POWERSHELL", fg_color="#0284C7")
        else:
            self._shell_badge.configure(text="CMD", fg_color="#334155")

        # Missing required fields feedback
        if result.is_complete:
            self._status_label.configure(
                text=self._i18n.t("ready_to_copy"),
                text_color=("#15803D", "#4ADE80"),
            )
        else:
            missing_str = ", ".join(result.missing_required)
            self._status_label.configure(
                text=self._i18n.t("missing_required", fields=missing_str),
                text_color=("#B45309", "#FBBF24"),
            )

        # Safety alert border & prominent warning banner
        if result.has_root_drive_danger:
            self.configure(border_color=self._CRITICAL_BORDER)
            self._warning_frame.configure(
                fg_color=("#FEE2E2", "#450A0A"),
                border_color=("#B91C1C", "#EF4444"),
            )
        elif result.has_high_danger:
            self.configure(border_color=self._DANGER_BORDER)
            self._warning_frame.configure(
                fg_color=("#FFF7ED", "#431407"),
                border_color=("#EA580C", "#F97316"),
            )
        else:
            self.configure(border_color=self._NORMAL_BORDER)

        if result.warnings:
            prefix = "🚨 " if result.has_root_drive_danger else "⚠️ "
            formatted_warnings = "\n".join(f"{prefix}{msg}" for msg in result.warnings)
            self._warning_label.configure(text=formatted_warnings)
            self._warning_frame.grid(row=1, column=0, sticky="ew", padx=16, pady=(4, 4))
        else:
            self._warning_frame.grid_forget()

        # Update read-only command preview textbox
        self._command_box.configure(state="normal")
        self._command_box.delete("1.0", "end")
        self._command_box.insert("1.0", result.command)
        self._command_box.configure(state="disabled")

    def refresh_language(self) -> None:
        """Update static preview labels immediately upon language change."""
        if self._copy_reset_after_id is None:
            self._copy_button.configure(text=self._i18n.t("copy_command"))
        else:
            self._copy_button.configure(text=self._i18n.t("copied"))

        if self._last_result is not None:
            self.update_preview(self._last_result)
        else:
            self._status_label.configure(text=self._i18n.t("live_preview"))

    def copy_to_clipboard(self) -> None:
        """Copy the exact generated command string and show 2s visual feedback."""
        if not self._current_command:
            return

        self.clipboard_clear()
        self.clipboard_append(self._current_command)
        self.update()

        if self._copy_reset_after_id is not None:
            self.after_cancel(self._copy_reset_after_id)

        self._copy_button.configure(
            text=self._i18n.t("copied"),
            fg_color=("#16A34A", "#15803D"),
            hover_color=("#15803D", "#166534"),
        )
        self._copy_reset_after_id = self.after(2000, self._reset_copy_button)

    def _reset_copy_button(self) -> None:
        """Restore the default localized Copy Command button label and colors."""
        self._copy_reset_after_id = None
        self._copy_button.configure(
            text=self._i18n.t("copy_command"),
            fg_color=("#2563EB", "#1D4ED8"),
            hover_color=("#1D4ED8", "#2563EB"),
        )
