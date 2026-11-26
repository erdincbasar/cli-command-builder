"""Main entry point and window lifecycle for the Visual Command Builder.

Zero-Execution Security Principle:
This application strictly validates, sanitizes, and formats CLI commands for
manual copy-paste. It never spawns external processes or runs generated commands.
"""

from __future__ import annotations

from typing import Optional

import customtkinter as ctk

from core.command_builder import build_command
from core.config_manager import AppConfig, load_config, save_config
from core.i18n import I18nManager
from core.template_loader import CommandTemplate, TemplateLoadError, load_templates
from ui.dynamic_form import DynamicForm
from ui.preview_panel import PreviewPanel
from ui.sidebar import Sidebar


class CommandBuilderApp(ctk.CTk):
    """Main desktop application window orchestrating i18n, templates, form, and preview."""

    def __init__(self) -> None:
        super().__init__()

        self._config: AppConfig = load_config()
        self._i18n: I18nManager = I18nManager(language=self._config.language)

        ctk.set_appearance_mode(self._config.appearance)
        ctk.set_default_color_theme("blue")

        self.title(self._i18n.t("window_title"))
        self.geometry("1180x780")
        self.minsize(940, 620)

        self._templates: list[CommandTemplate] = []
        self._load_errors: list[TemplateLoadError] = []
        self._active_template: Optional[CommandTemplate] = None

        self._configure_layout()
        self._load_and_render_templates()

    def _configure_layout(self) -> None:
        """Create the two-column desktop layout: Sidebar + Main Workspace."""
        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self._sidebar = Sidebar(
            master=self,
            i18n=self._i18n,
            on_select_template=self._on_select_template,
            on_reload_templates=self._load_and_render_templates,
            on_appearance_change=self._on_appearance_change,
            initial_appearance=self._config.appearance,
        )
        self._sidebar.grid(row=0, column=0, sticky="nsew")

        self._workspace = ctk.CTkFrame(self, fg_color="transparent")
        self._workspace.grid(row=0, column=1, sticky="nsew", padx=16, pady=16)
        self._workspace.grid_columnconfigure(0, weight=1)
        self._workspace.grid_rowconfigure(1, weight=1)

        # Non-blocking template error banner (shown only when invalid JSON files exist)
        self._error_banner = ctk.CTkFrame(
            self._workspace,
            fg_color=("#FEF3C7", "#451A03"),
            border_width=1,
            border_color=("#D97706", "#F59E0B"),
            corner_radius=8,
        )
        self._error_banner.grid_columnconfigure(0, weight=1)

        self._error_label = ctk.CTkLabel(
            self._error_banner,
            text="",
            font=ctk.CTkFont(size=12),
            text_color=("#92400E", "#FDE68A"),
            justify="left",
            anchor="w",
            wraplength=740,
        )
        self._error_label.grid(row=0, column=0, sticky="ew", padx=(12, 8), pady=8)

        self._dismiss_btn = ctk.CTkButton(
            self._error_banner,
            text=self._i18n.t("dismiss"),
            width=80,
            height=26,
            fg_color=("#D97706", "#B45309"),
            hover_color=("#B45309", "#92400E"),
            command=self._error_banner.grid_forget,
        )
        self._dismiss_btn.grid(row=0, column=1, sticky="e", padx=(0, 10), pady=8)

        # Dynamic form area (includes top-right Globe language selector)
        self._dynamic_form = DynamicForm(
            master=self._workspace,
            i18n=self._i18n,
            on_change=self._on_form_change,
            on_language_change=self._on_language_change,
        )
        self._dynamic_form.grid(row=1, column=0, sticky="nsew", pady=(0, 12))

        # Live command preview panel
        self._preview_panel = PreviewPanel(master=self._workspace, i18n=self._i18n)
        self._preview_panel.grid(row=2, column=0, sticky="ew")

    def _load_and_render_templates(self) -> None:
        """Discover templates from ``templates/`` and refresh UI cleanly."""
        load_result = load_templates()
        self._templates = load_result.templates
        self._load_errors = load_result.errors
        self._show_template_errors(self._load_errors)

        selected: Optional[CommandTemplate] = None
        if self._active_template is not None:
            for item in self._templates:
                if item.id == self._active_template.id:
                    selected = item
                    break

        if selected is None and self._templates:
            selected = self._templates[0]

        self._sidebar.populate(
            self._templates,
            active_id=selected.id if selected else None,
        )

        if selected is not None:
            self._on_select_template(selected)

    def _show_template_errors(self, errors: list[TemplateLoadError]) -> None:
        """Show or hide the non-blocking warning banner for malformed templates."""
        if not errors:
            self._error_banner.grid_forget()
            return

        header = self._i18n.t("skipped_templates_header", count=len(errors))
        summary_lines = [header] + [f"• {err.filename}: {err.reason}" for err in errors]
        self._error_label.configure(text="\n".join(summary_lines))
        self._dismiss_btn.configure(text=self._i18n.t("dismiss"))
        self._error_banner.grid(row=0, column=0, sticky="ew", pady=(0, 10))

    def _on_select_template(self, template: CommandTemplate) -> None:
        """Switch the active tool and re-render the dynamic form."""
        self._active_template = template
        self._sidebar.set_active(template.id)
        self._dynamic_form.load_template(template)

    def _on_form_change(
        self,
        input_values: dict[str, str],
        option_states: dict[str, bool],
    ) -> None:
        """Recompile the live CLI command whenever any form widget changes."""
        if self._active_template is None:
            return
        result = build_command(
            self._active_template,
            input_values,
            option_states,
            i18n=self._i18n,
        )
        self._preview_panel.update_preview(result)

    def _on_language_change(self, lang_code: str) -> None:
        """Immediately switch language across the entire UI and persist choice."""
        validated = self._i18n.set_language(lang_code)
        self._config.language = validated
        save_config(self._config)

        self.title(self._i18n.t("window_title"))
        self._sidebar.refresh_language(
            self._templates,
            active_id=self._active_template.id if self._active_template else None,
        )
        self._dynamic_form.refresh_language()
        self._preview_panel.refresh_language()
        if self._load_errors:
            self._show_template_errors(self._load_errors)

    def _on_appearance_change(self, mode: str) -> None:
        """Switch CustomTkinter appearance mode and persist to ``config.json``."""
        ctk.set_appearance_mode(mode)
        self._config.appearance = mode
        save_config(self._config)


def main() -> None:
    """Launch the Visual Command Builder desktop application."""
    app = CommandBuilderApp()
    app.mainloop()


if __name__ == "__main__":
    main()
