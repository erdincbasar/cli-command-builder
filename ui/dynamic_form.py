"""Dynamic form renderer with i18n, Globe language menu, and helper hints."""

from __future__ import annotations

import tkinter as tk
from tkinter import filedialog
from typing import Callable, Optional

import customtkinter as ctk

from core.i18n import I18nManager
from core.template_loader import CommandTemplate, TemplateInput
from ui.language_menu import GlobeLanguageButton


class DynamicForm(ctk.CTkFrame):
    """Generates interactive pickers, entries, dropdowns, hints, and checkboxes."""

    def __init__(
        self,
        master: ctk.CTkBaseClass,
        i18n: I18nManager,
        on_change: Callable[[dict[str, str], dict[str, bool]], None],
        on_language_change: Callable[[str], None],
    ) -> None:
        super().__init__(master, corner_radius=10)
        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self._i18n = i18n
        self._on_change = on_change
        self._template: Optional[CommandTemplate] = None

        self._entry_widgets: dict[str, ctk.CTkEntry] = {}
        self._dropdown_widgets: dict[str, ctk.CTkOptionMenu] = {}
        self._dropdown_label_to_value: dict[str, dict[str, str]] = {}
        self._option_vars: dict[str, tk.BooleanVar] = {}

        # Header row: Title on left, Reset Fields + Globe Language button on right
        self._header_frame = ctk.CTkFrame(self, fg_color="transparent")
        self._header_frame.grid(row=0, column=0, sticky="ew", padx=18, pady=(14, 6))
        self._header_frame.grid_columnconfigure(0, weight=1)

        self._title_label = ctk.CTkLabel(
            self._header_frame,
            text=self._i18n.t("select_template_prompt"),
            font=ctk.CTkFont(size=20, weight="bold"),
            anchor="w",
        )
        self._title_label.grid(row=0, column=0, sticky="w")

        actions_bar = ctk.CTkFrame(self._header_frame, fg_color="transparent")
        actions_bar.grid(row=0, column=1, sticky="e", padx=(12, 0))

        self._reset_button = ctk.CTkButton(
            actions_bar,
            text=self._i18n.t("reset_fields"),
            width=108,
            height=28,
            corner_radius=8,
            fg_color=("gray80", "gray26"),
            hover_color=("gray72", "gray34"),
            text_color=("gray10", "gray90"),
            command=self.reset_fields,
        )
        self._reset_button.grid(row=0, column=0, padx=(0, 8))

        self._globe_button = GlobeLanguageButton(
            master=actions_bar,
            i18n=self._i18n,
            on_language_selected=on_language_change,
        )
        self._globe_button.grid(row=0, column=1)

        self._description_label = ctk.CTkLabel(
            self._header_frame,
            text="",
            font=ctk.CTkFont(size=13),
            text_color=("gray35", "gray70"),
            anchor="w",
            justify="left",
            wraplength=740,
        )
        self._description_label.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(4, 0))

        self._scroll_body = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self._scroll_body.grid(row=1, column=0, sticky="nsew", padx=10, pady=(4, 10))
        self._scroll_body.grid_columnconfigure(0, weight=1)

    def load_template(
        self,
        template: CommandTemplate,
        preserved_inputs: Optional[dict[str, str]] = None,
        preserved_options: Optional[dict[str, bool]] = None,
    ) -> None:
        """Clear previous controls and render localized widgets for *template*."""
        self._template = template
        self._entry_widgets.clear()
        self._dropdown_widgets.clear()
        self._dropdown_label_to_value.clear()
        self._option_vars.clear()

        for child in self._scroll_body.winfo_children():
            child.destroy()

        self._title_label.configure(text=self._i18n.resolve(template.title))
        self._description_label.configure(text=self._i18n.resolve(template.description))
        self._reset_button.configure(text=self._i18n.t("reset_fields"))
        self._globe_button.refresh_label()

        row_idx = 0
        if template.inputs:
            inputs_heading = ctk.CTkLabel(
                self._scroll_body,
                text=self._i18n.t("parameters_heading"),
                font=ctk.CTkFont(size=11, weight="bold"),
                text_color=("gray40", "gray60"),
                anchor="w",
            )
            inputs_heading.grid(row=row_idx, column=0, sticky="w", padx=8, pady=(4, 6))
            row_idx += 1

            for field_def in template.inputs:
                initial_val = (
                    preserved_inputs.get(field_def.key, field_def.default)
                    if preserved_inputs is not None
                    else field_def.default
                )
                row_idx = self._render_input(field_def, row_idx, initial_val)

        if template.options:
            options_heading = ctk.CTkLabel(
                self._scroll_body,
                text=self._i18n.t("flags_heading"),
                font=ctk.CTkFont(size=11, weight="bold"),
                text_color=("gray40", "gray60"),
                anchor="w",
            )
            options_heading.grid(row=row_idx, column=0, sticky="w", padx=8, pady=(16, 6))
            row_idx += 1

            options_box = ctk.CTkFrame(
                self._scroll_body,
                fg_color=("gray92", "gray17"),
                corner_radius=8,
            )
            options_box.grid(row=row_idx, column=0, sticky="ew", padx=8, pady=(0, 8))
            options_box.grid_columnconfigure(0, weight=1)

            opt_row = 0
            high_risk_tag = self._i18n.t("high_risk_badge")
            for opt_idx, option in enumerate(template.options):
                initial_checked = (
                    preserved_options.get(option.key, option.default)
                    if preserved_options is not None
                    else option.default
                )
                var = tk.BooleanVar(value=bool(initial_checked))
                self._option_vars[option.key] = var

                is_high = option.danger_level == "high"
                opt_label = self._i18n.resolve(option.label)
                label_text = (
                    f"{opt_label}   [{high_risk_tag}]"
                    if is_high
                    else opt_label
                )

                hint_text = self._i18n.resolve(option.hint)
                is_last = opt_idx == len(template.options) - 1

                cb = ctk.CTkCheckBox(
                    options_box,
                    text=label_text,
                    variable=var,
                    command=self._emit_change,
                    font=ctk.CTkFont(size=13, weight="bold" if is_high else "normal"),
                    text_color=("#C2410C", "#FB923C") if is_high else ("gray10", "gray90"),
                    fg_color=("#DC2626", "#EA580C") if is_high else ("#2563EB", "#1D4ED8"),
                    hover_color=("#B91C1C", "#C2410C") if is_high else ("#1D4ED8", "#2563EB"),
                )
                cb.grid(
                    row=opt_row,
                    column=0,
                    sticky="w",
                    padx=14,
                    pady=(10 if opt_idx == 0 else 6, 2 if hint_text else (10 if is_last else 5)),
                )
                opt_row += 1

                if hint_text:
                    hint_label = ctk.CTkLabel(
                        options_box,
                        text=f"ⓘ  {hint_text}",
                        font=ctk.CTkFont(size=11),
                        text_color=("gray42", "gray62"),
                        anchor="w",
                        justify="left",
                        wraplength=690,
                    )
                    hint_label.grid(
                        row=opt_row,
                        column=0,
                        sticky="ew",
                        padx=(42, 14),
                        pady=(0, 10 if is_last else 6),
                    )
                    opt_row += 1

        self._emit_change()

    def refresh_language(self) -> None:
        """Re-render the active form in the new language while preserving user input."""
        self._reset_button.configure(text=self._i18n.t("reset_fields"))
        self._globe_button.refresh_label()

        if self._template is None:
            self._title_label.configure(text=self._i18n.t("select_template_prompt"))
            return

        current_inputs = self.get_input_values()
        current_options = self.get_option_states()
        self.load_template(
            self._template,
            preserved_inputs=current_inputs,
            preserved_options=current_options,
        )

    def _render_input(
        self,
        field_def: TemplateInput,
        row_idx: int,
        initial_value: str,
    ) -> int:
        """Render a single input field block (plus optional helper hint)."""
        field_frame = ctk.CTkFrame(self._scroll_body, fg_color="transparent")
        field_frame.grid(row=row_idx, column=0, sticky="ew", padx=8, pady=(4, 6))
        field_frame.grid_columnconfigure(0, weight=1)

        resolved_label = self._i18n.resolve(field_def.label)
        resolved_placeholder = self._i18n.resolve(field_def.placeholder)
        resolved_hint = self._i18n.resolve(field_def.hint)

        label_text = f"{resolved_label} *" if field_def.required else resolved_label
        label = ctk.CTkLabel(
            field_frame,
            text=label_text,
            font=ctk.CTkFont(size=13, weight="bold"),
            anchor="w",
        )
        label.grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 4))

        if field_def.input_type in {"folder_picker", "file_picker"}:
            entry = ctk.CTkEntry(
                field_frame,
                placeholder_text=resolved_placeholder or "...",
                height=34,
            )
            if initial_value:
                entry.insert(0, initial_value)
            entry.grid(row=1, column=0, sticky="ew", padx=(0, 8))
            self._bind_entry_events(entry)
            self._entry_widgets[field_def.key] = entry

            browse_btn = ctk.CTkButton(
                field_frame,
                text=self._i18n.t("browse"),
                width=102,
                height=34,
                command=lambda f=field_def, e=entry: self._open_picker(f, e),
            )
            browse_btn.grid(row=1, column=1, sticky="e")

        elif field_def.input_type == "dropdown":
            labels: list[str] = []
            label_to_value: dict[str, str] = {}
            for choice in field_def.choices:
                choice_label = self._i18n.resolve(choice.label)
                labels.append(choice_label)
                label_to_value[choice_label] = choice.value

            self._dropdown_label_to_value[field_def.key] = label_to_value

            menu = ctk.CTkOptionMenu(
                field_frame,
                values=labels,
                height=34,
                command=lambda _selected: self._emit_change(),
            )
            selected_label = labels[0] if labels else ""
            for choice, choice_label in zip(field_def.choices, labels):
                if choice.value == initial_value:
                    selected_label = choice_label
                    break
            if selected_label:
                menu.set(selected_label)
            menu.grid(row=1, column=0, columnspan=2, sticky="ew")
            self._dropdown_widgets[field_def.key] = menu

        else:
            entry = ctk.CTkEntry(
                field_frame,
                placeholder_text=resolved_placeholder,
                height=34,
            )
            if initial_value:
                entry.insert(0, initial_value)
            entry.grid(row=1, column=0, columnspan=2, sticky="ew")
            self._bind_entry_events(entry)
            self._entry_widgets[field_def.key] = entry

        if resolved_hint:
            hint_label = ctk.CTkLabel(
                field_frame,
                text=f"ⓘ  {resolved_hint}",
                font=ctk.CTkFont(size=11),
                text_color=("gray42", "gray62"),
                anchor="w",
                justify="left",
                wraplength=720,
            )
            hint_label.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(3, 0))

        return row_idx + 1

    def _bind_entry_events(self, entry: ctk.CTkEntry) -> None:
        """Attach reactive callbacks so every edit updates the live preview."""
        entry.bind("<KeyRelease>", lambda _event: self._emit_change())
        entry.bind("<FocusOut>", lambda _event: self._emit_change())
        entry.bind("<<Paste>>", lambda _event: self.after(10, self._emit_change))

    def _open_picker(self, field_def: TemplateInput, entry: ctk.CTkEntry) -> None:
        """Open native Windows folder or file picker and populate *entry*."""
        resolved_label = self._i18n.resolve(field_def.label)
        if field_def.input_type == "folder_picker":
            title = self._i18n.t("dialog_select_folder", label=resolved_label)
            selected = filedialog.askdirectory(title=title)
        else:
            title = self._i18n.t("dialog_select_file", label=resolved_label)
            selected = filedialog.askopenfilename(title=title)

        if selected:
            entry.delete(0, "end")
            entry.insert(0, selected)
            self._emit_change()

    def reset_fields(self) -> None:
        """Reload the current template to restore all default values."""
        if self._template is not None:
            self.load_template(self._template)

    def get_input_values(self) -> dict[str, str]:
        """Collect current raw string values from all rendered input controls."""
        values: dict[str, str] = {}
        for key, entry in self._entry_widgets.items():
            values[key] = entry.get()
        for key, menu in self._dropdown_widgets.items():
            selected_label = menu.get()
            values[key] = self._dropdown_label_to_value.get(key, {}).get(
                selected_label, selected_label
            )
        return values

    def get_option_states(self) -> dict[str, bool]:
        """Collect current boolean states from all rendered option checkboxes."""
        return {key: bool(var.get()) for key, var in self._option_vars.items()}

    def _emit_change(self) -> None:
        """Push the latest form state to the parent controller."""
        self._on_change(self.get_input_values(), self.get_option_states())
