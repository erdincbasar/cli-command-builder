"""Compiles template definitions, user inputs, and flags into CLI commands.

Strictly adheres to the Zero-Execution Security Principle: this module only
formats, sanitizes, and validates command strings—it never spawns processes.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import re
from typing import Optional

from .i18n import I18nManager, resolve_localized
from .path_sanitizer import is_root_drive, sanitize_text_value, sanitize_windows_path
from .template_loader import CommandTemplate, TemplateInput

_PATH_INPUT_TYPES = {"folder_picker", "file_picker"}
_DESTRUCTIVE_ROOT_FLAGS = {"/MIR", "/MOVE", "-Force"}


@dataclass(frozen=True)
class CommandBuildResult:
    """Result returned whenever form inputs or flags are compiled."""

    command: str
    shell: str
    missing_required: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    has_high_danger: bool = False
    has_root_drive_danger: bool = False

    @property
    def is_complete(self) -> bool:
        """Return True when every required input has been populated."""
        return len(self.missing_required) == 0


def _collapse_unquoted_spaces(command: str) -> str:
    """Collapse consecutive spaces outside double-quoted segments."""
    result: list[str] = []
    in_quotes = False
    prev_space = False

    for index, ch in enumerate(command):
        if ch == '"' and (index == 0 or command[index - 1] != "`"):
            in_quotes = not in_quotes
            result.append(ch)
            prev_space = False
        elif not in_quotes and ch == " ":
            if not prev_space:
                result.append(ch)
            prev_space = True
        else:
            result.append(ch)
            prev_space = False

    return "".join(result).strip()


def _format_input_value(
    field_def: TemplateInput,
    raw_value: str,
    shell: str,
) -> tuple[str, bool]:
    """Return ``(formatted_token, is_missing_required)`` for one form input."""
    stripped = raw_value.strip()

    if not stripped:
        if field_def.required:
            return f"<{field_def.key}>", True
        return "", False

    if field_def.input_type in _PATH_INPUT_TYPES:
        core_val = sanitize_windows_path(
            stripped,
            force_quote=field_def.quote,
            shell=shell,
        )
    elif field_def.input_type == "number":
        core_val = stripped
    elif field_def.input_type == "dropdown":
        core_val = (
            sanitize_text_value(stripped, force_quote=True, shell=shell)
            if field_def.quote
            else stripped
        )
    else:
        core_val = sanitize_text_value(stripped, force_quote=field_def.quote, shell=shell)

    if not core_val:
        if field_def.required:
            return f"<{field_def.key}>", True
        return "", False

    return f"{field_def.prefix}{core_val}{field_def.suffix}", False


def _substitute_tokens(text: str, mapping: dict[str, str]) -> str:
    """Substitute only exact ``{key}`` tokens present in *mapping*."""
    if not mapping:
        return text
    known_keys = "|".join(re.escape(k) for k in mapping)
    pattern = re.compile(rf"\{{({known_keys})\}}")
    return pattern.sub(lambda match: mapping[match.group(1)], text)


def build_command(
    template: CommandTemplate,
    input_values: dict[str, str],
    option_states: dict[str, bool],
    i18n: Optional[I18nManager] = None,
    language: str = "en",
) -> CommandBuildResult:
    """Build a sanitized CLI command string and localized safety diagnostics.

    Performs two safe substitution passes:
    1. Expands ``{base_command}`` and template-defined ``dropdown`` tokens
       (allowing multi-mode dropdown values to reference input keys like ``{port}``).
    2. Expands user-supplied input tokens and ``{flags}``, leaving literal
       PowerShell scriptblocks (e.g. ``{ $_.Name -replace ... }``) untouched
       and never re-evaluating user input for placeholders.
    """
    active_lang = i18n.language if i18n is not None else language

    dropdown_tokens: dict[str, str] = {"base_command": template.base_command}
    value_tokens: dict[str, str] = {}
    missing_required: list[str] = []
    targeted_root_drives: list[str] = []
    destination_root_drive: Optional[str] = None

    for field_def in template.inputs:
        raw_val = input_values.get(field_def.key, "")
        formatted, is_missing = _format_input_value(field_def, raw_val, template.shell)

        if field_def.input_type == "dropdown":
            dropdown_tokens[field_def.key] = formatted
        else:
            value_tokens[field_def.key] = formatted

        field_label = resolve_localized(field_def.label, active_lang)
        if is_missing:
            missing_required.append(field_label)

        if (
            field_def.input_type in _PATH_INPUT_TYPES
            and raw_val.strip()
            and is_root_drive(raw_val)
        ):
            sanitized_drive = sanitize_windows_path(raw_val, shell=template.shell)
            entry = f"{field_label} ({sanitized_drive})"
            targeted_root_drives.append(entry)
            if "dest" in field_def.key.lower() or "target" in field_def.key.lower():
                destination_root_drive = sanitized_drive

    active_flags: list[str] = []
    active_destructive_flags: list[str] = []
    warnings: list[str] = []
    has_high_danger = False

    for option in template.options:
        is_enabled = bool(option_states.get(option.key, option.default))
        if not is_enabled:
            continue

        active_flags.append(option.flag)
        if option.danger_level == "high":
            has_high_danger = True
            active_destructive_flags.append(option.flag)
            localized_warn = resolve_localized(option.warning_text, active_lang)
            if localized_warn:
                warnings.append(localized_warn)
            else:
                opt_label = resolve_localized(option.label, active_lang)
                if i18n is not None:
                    warnings.append(
                        i18n.t("warning_high_risk_generic", label=opt_label, flag=option.flag)
                    )
                else:
                    warnings.append(
                        f"WARNING: High-risk option '{opt_label}' ({option.flag}) is enabled."
                    )

    value_tokens["flags"] = " ".join(active_flags)

    # Root-drive safety guardrail (especially urgent for destination + /MIR or /MOVE)
    has_root_drive_danger = bool(
        targeted_root_drives
        and (has_high_danger or any(f in _DESTRUCTIVE_ROOT_FLAGS for f in active_flags))
    )
    if has_root_drive_danger:
        flags_summary = ", ".join(active_destructive_flags or active_flags)
        drives_summary = ", ".join(targeted_root_drives)
        if destination_root_drive:
            if i18n is not None:
                warnings.append(
                    i18n.t(
                        "warning_root_drive_dest",
                        drive=destination_root_drive,
                        flags=flags_summary,
                    )
                )
            else:
                warnings.append(
                    f"URGENT ROOT-DRIVE PROTECTION: Root drive ({destination_root_drive}) is "
                    f"set as destination/target with destructive flag(s) ({flags_summary}). "
                    "Running this command could wipe the entire drive!"
                )
        else:
            if i18n is not None:
                warnings.append(
                    i18n.t(
                        "warning_root_drive_general",
                        drives=drives_summary,
                        flags=flags_summary,
                    )
                )
            else:
                warnings.append(
                    f"CRITICAL ROOT-DRIVE ALERT: Root drive targeted in {drives_summary} "
                    f"with destructive flag(s) ({flags_summary}). Verify before running!"
                )

    # Pass 1: expand base_command and dropdown templates
    expanded_pattern = _substitute_tokens(template.command_pattern, dropdown_tokens)
    # Pass 2: insert user-supplied values and flags
    raw_command = _substitute_tokens(expanded_pattern, value_tokens)
    final_command = _collapse_unquoted_spaces(raw_command)

    return CommandBuildResult(
        command=final_command,
        shell=template.shell,
        missing_required=missing_required,
        warnings=warnings,
        has_high_danger=has_high_danger,
        has_root_drive_danger=has_root_drive_danger,
    )
