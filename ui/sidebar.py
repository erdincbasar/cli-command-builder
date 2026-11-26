"""Categorized navigation sidebar with non-truncating template items and i18n."""

from __future__ import annotations

from typing import Callable, Optional

import customtkinter as ctk

from core.i18n import I18nManager
from core.template_loader import CommandTemplate, group_by_category


class _TemplateNavItem(ctk.CTkFrame):
    """Clickable sidebar row with a compact shell badge and wrapped full title."""

    def __init__(
        self,
        master: ctk.CTkBaseClass,
        template: CommandTemplate,
        title_text: str,
        on_click: Callable[[CommandTemplate], None],
    ) -> None:
        super().__init__(master, corner_radius=8, fg_color="transparent", cursor="hand2")
        self._template = template
        self._on_click = on_click
        self._active = False

        self.grid_columnconfigure(1, weight=1)

        is_ps = template.shell == "powershell"
        badge_bg = "#0284C7" if is_ps else "#475569"
        badge_text = "PS" if is_ps else "CMD"

        self._badge = ctk.CTkLabel(
            self,
            text=badge_text,
            width=36,
            height=20,
            corner_radius=5,
            font=ctk.CTkFont(size=10, weight="bold"),
            fg_color=badge_bg,
            text_color="white",
        )
        self._badge.grid(row=0, column=0, padx=(8, 8), pady=8, sticky="nw")

        self._title_label = ctk.CTkLabel(
            self,
            text=title_text,
            font=ctk.CTkFont(size=13),
            anchor="w",
            justify="left",
            wraplength=192,
            text_color=("gray15", "gray90"),
        )
        self._title_label.grid(row=0, column=1, padx=(0, 8), pady=7, sticky="ew")

        for widget in (self, self._badge, self._title_label):
            widget.bind("<Button-1>", self._handle_press)
            widget.bind("<Enter>", self._handle_enter)
            widget.bind("<Leave>", self._handle_leave)

    def _handle_press(self, _event: object) -> None:
        self._on_click(self._template)

    def _handle_enter(self, _event: object) -> None:
        if not self._active:
            self.configure(fg_color=("gray84", "gray24"))

    def _handle_leave(self, _event: object) -> None:
        if not self._active:
            self.configure(fg_color="transparent")

    def set_active(self, active: bool) -> None:
        """Apply active or default visual styling."""
        self._active = active
        if active:
            self.configure(fg_color=("#2563EB", "#1D4ED8"))
            self._title_label.configure(
                text_color="white",
                font=ctk.CTkFont(size=13, weight="bold"),
            )
        else:
            self.configure(fg_color="transparent")
            self._title_label.configure(
                text_color=("gray15", "gray90"),
                font=ctk.CTkFont(size=13, weight="normal"),
            )


class Sidebar(ctk.CTkFrame):
    """Left-hand navigation sidebar with categorized templates and theme controls."""

    def __init__(
        self,
        master: ctk.CTkBaseClass,
        i18n: I18nManager,
        on_select_template: Callable[[CommandTemplate], None],
        on_reload_templates: Callable[[], None],
        on_appearance_change: Callable[[str], None],
        initial_appearance: str = "Dark",
        width: int = 286,
    ) -> None:
        super().__init__(master, width=width, corner_radius=0)
        self.grid_propagate(False)
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self._i18n = i18n
        self._on_select_template = on_select_template
        self._on_reload_templates = on_reload_templates
        self._on_appearance_change = on_appearance_change

        self._nav_items: dict[str, _TemplateNavItem] = {}
        self._active_template_id: Optional[str] = None
        self._current_appearance: str = initial_appearance
        self._theme_label_to_mode: dict[str, str] = {}

        self._build_header()

        self._scroll_container = ctk.CTkScrollableFrame(
            self,
            fg_color="transparent",
            corner_radius=0,
        )
        self._scroll_container.grid(row=1, column=0, sticky="nsew", padx=8, pady=(4, 8))
        self._scroll_container.grid_columnconfigure(0, weight=1)

        self._build_footer()

    def _build_header(self) -> None:
        """Render localized branding header at the top of the sidebar."""
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=16, pady=(18, 10))
        header.grid_columnconfigure(0, weight=1)

        self._app_title_label = ctk.CTkLabel(
            header,
            text=self._i18n.t("app_title"),
            font=ctk.CTkFont(size=18, weight="bold"),
            anchor="w",
        )
        self._app_title_label.grid(row=0, column=0, sticky="w")

        self._app_subtitle_label = ctk.CTkLabel(
            header,
            text=self._i18n.t("app_subtitle"),
            font=ctk.CTkFont(size=12),
            text_color=("gray40", "gray65"),
            anchor="w",
        )
        self._app_subtitle_label.grid(row=1, column=0, sticky="w", pady=(2, 0))

    def _build_footer(self) -> None:
        """Render template reload button and localized appearance selector."""
        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.grid(row=2, column=0, sticky="ew", padx=14, pady=(6, 16))
        footer.grid_columnconfigure(0, weight=1)

        self._reload_btn = ctk.CTkButton(
            footer,
            text=self._i18n.t("reload_templates"),
            height=32,
            fg_color=("gray80", "gray25"),
            hover_color=("gray72", "gray32"),
            text_color=("gray10", "gray90"),
            command=self._on_reload_templates,
        )
        self._reload_btn.grid(row=0, column=0, sticky="ew", pady=(0, 10))

        self._mode_label = ctk.CTkLabel(
            footer,
            text=self._i18n.t("appearance"),
            font=ctk.CTkFont(size=11, weight="bold"),
            text_color=("gray40", "gray65"),
            anchor="w",
        )
        self._mode_label.grid(row=1, column=0, sticky="w", pady=(0, 4))

        self._mode_selector = ctk.CTkSegmentedButton(
            footer,
            values=self._build_theme_values(),
            command=self._handle_theme_click,
        )
        self._sync_theme_selector()
        self._mode_selector.grid(row=2, column=0, sticky="ew")

    def _build_theme_values(self) -> list[str]:
        """Map localized appearance labels to internal CustomTkinter modes."""
        pairs = [
            (self._i18n.t("theme_system"), "System"),
            (self._i18n.t("theme_light"), "Light"),
            (self._i18n.t("theme_dark"), "Dark"),
        ]
        self._theme_label_to_mode = {label: mode for label, mode in pairs}
        return [label for label, _mode in pairs]

    def _sync_theme_selector(self) -> None:
        """Set the segmented button to the localized label matching current mode."""
        values = self._build_theme_values()
        self._mode_selector.configure(values=values)
        for label, mode in self._theme_label_to_mode.items():
            if mode == self._current_appearance:
                self._mode_selector.set(label)
                return
        if values:
            self._mode_selector.set(values[-1])

    def _handle_theme_click(self, selected_label: str) -> None:
        mode = self._theme_label_to_mode.get(selected_label, "Dark")
        self._current_appearance = mode
        self._on_appearance_change(mode)

    def refresh_language(
        self,
        templates: list[CommandTemplate],
        active_id: Optional[str] = None,
    ) -> None:
        """Re-render all sidebar labels and template names in the active language."""
        self._app_title_label.configure(text=self._i18n.t("app_title"))
        self._app_subtitle_label.configure(text=self._i18n.t("app_subtitle"))
        self._reload_btn.configure(text=self._i18n.t("reload_templates"))
        self._mode_label.configure(text=self._i18n.t("appearance"))
        self._sync_theme_selector()
        self.populate(templates, active_id=active_id or self._active_template_id)

    def populate(
        self,
        templates: list[CommandTemplate],
        active_id: Optional[str] = None,
    ) -> None:
        """Rebuild the categorized template list from loaded templates."""
        for child in self._scroll_container.winfo_children():
            child.destroy()
        self._nav_items.clear()
        self._active_template_id = active_id

        if not templates:
            empty_label = ctk.CTkLabel(
                self._scroll_container,
                text=self._i18n.t("no_templates_found"),
                font=ctk.CTkFont(size=12),
                text_color=("gray45", "gray60"),
                justify="left",
                wraplength=235,
            )
            empty_label.grid(row=0, column=0, sticky="ew", padx=8, pady=12)
            return

        grouped = group_by_category(templates, language=self._i18n.language)
        row_idx = 0

        for category, items in grouped.items():
            cat_label = ctk.CTkLabel(
                self._scroll_container,
                text=category.upper(),
                font=ctk.CTkFont(size=11, weight="bold"),
                text_color=("gray40", "gray60"),
                anchor="w",
            )
            cat_label.grid(
                row=row_idx,
                column=0,
                sticky="ew",
                padx=8,
                pady=(12 if row_idx > 0 else 4, 4),
            )
            row_idx += 1

            for template in items:
                title_text = self._i18n.resolve(template.title)
                nav_item = _TemplateNavItem(
                    master=self._scroll_container,
                    template=template,
                    title_text=title_text,
                    on_click=self._handle_click,
                )
                nav_item.grid(row=row_idx, column=0, sticky="ew", padx=4, pady=2)
                self._nav_items[template.id] = nav_item
                row_idx += 1

        self.set_active(active_id)

    def _handle_click(self, template: CommandTemplate) -> None:
        """Select a template and notify the parent controller."""
        self.set_active(template.id)
        self._on_select_template(template)

    def set_active(self, template_id: Optional[str]) -> None:
        """Visually highlight the active template row in the sidebar."""
        self._active_template_id = template_id
        for tid, item in self._nav_items.items():
            item.set_active(tid == template_id)
