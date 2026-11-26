"""External JSON template discovery, parsing, and schema validation.

Supports both plain strings and localized dictionaries (``{"en": ..., "tr": ...}``)
for display fields, optional parameter/option ``hint`` text, and optional input
``prefix``/``suffix`` formatting tokens.

Resolves the external ``templates/`` directory dynamically so the application
works identically both when run from source and when packaged into a standalone
``.exe`` with PyInstaller or Nuitka.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path
import sys
from typing import Any, Optional, Union

LocalizedText = Union[str, dict[str, str]]

VALID_SHELLS = {"cmd", "powershell"}
VALID_INPUT_TYPES = {"folder_picker", "file_picker", "text", "number", "dropdown"}
VALID_DANGER_LEVELS = {"none", "low", "medium", "high"}


@dataclass(frozen=True)
class DropdownChoice:
    """Represents one selectable item in a dropdown input."""

    label: LocalizedText
    value: str


@dataclass(frozen=True)
class TemplateInput:
    """Schema definition for a dynamic form input field."""

    key: str
    label: LocalizedText
    input_type: str
    required: bool = False
    quote: bool = False
    placeholder: LocalizedText = ""
    default: str = ""
    hint: LocalizedText = ""
    prefix: str = ""
    suffix: str = ""
    choices: tuple[DropdownChoice, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class TemplateOption:
    """Schema definition for a toggleable CLI flag checkbox."""

    key: str
    label: LocalizedText
    flag: str
    default: bool = False
    danger_level: str = "none"
    warning_text: LocalizedText = ""
    hint: LocalizedText = ""


@dataclass(frozen=True)
class CommandTemplate:
    """Validated in-memory representation of a JSON command template."""

    id: str
    category: LocalizedText
    title: LocalizedText
    shell: str
    description: LocalizedText
    base_command: str
    command_pattern: str
    inputs: tuple[TemplateInput, ...] = field(default_factory=tuple)
    options: tuple[TemplateOption, ...] = field(default_factory=tuple)
    source_file: str = ""


@dataclass(frozen=True)
class TemplateLoadError:
    """Non-fatal error recorded when a template file cannot be loaded."""

    filename: str
    reason: str


@dataclass(frozen=True)
class TemplateLoadResult:
    """Aggregated outcome of scanning the external ``templates/`` directory."""

    templates: list[CommandTemplate]
    errors: list[TemplateLoadError]
    templates_dir: Path


def get_app_base_dir() -> Path:
    """Return the runtime base directory for locating external assets.

    When frozen by PyInstaller / Nuitka (``sys.frozen`` is True), returns the
    directory containing the executable so external ``templates/``, ``locales/``,
    and ``config.json`` files resolve beside the compiled ``.exe``.
    """
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def get_templates_dir(custom_dir: Optional[Path] = None) -> Path:
    """Return the path to the external ``templates/`` directory."""
    if custom_dir is not None:
        return Path(custom_dir).resolve()
    return get_app_base_dir() / "templates"


def _parse_localized_text(
    raw_value: Any,
    field_name: str,
    required: bool = False,
) -> LocalizedText:
    """Validate and normalize a plain string or ``{lang: str}`` mapping."""
    if raw_value is None:
        if required:
            raise ValueError(f"Missing required field '{field_name}'.")
        return ""

    if isinstance(raw_value, str):
        cleaned = raw_value.strip()
        if required and not cleaned:
            raise ValueError(f"Required field '{field_name}' cannot be empty.")
        return cleaned

    if isinstance(raw_value, dict):
        cleaned_map: dict[str, str] = {}
        for k, v in raw_value.items():
            if not isinstance(k, str) or not isinstance(v, str):
                raise ValueError(
                    f"Localized field '{field_name}' must map string language codes to strings."
                )
            key_norm = k.strip().lower()
            val_norm = v.strip()
            if key_norm and val_norm:
                cleaned_map[key_norm] = val_norm
        if required and not cleaned_map:
            raise ValueError(f"Localized required field '{field_name}' cannot be empty.")
        return cleaned_map

    raise ValueError(
        f"Field '{field_name}' must be a string or a localized language dictionary."
    )


def _parse_dropdown_choices(raw_choices: Any, input_key: str) -> tuple[DropdownChoice, ...]:
    """Parse dropdown choices from strings or ``{label, value}`` mappings."""
    if not isinstance(raw_choices, list) or not raw_choices:
        raise ValueError(f"Dropdown input '{input_key}' must define a non-empty 'choices' list.")

    parsed: list[DropdownChoice] = []
    for idx, item in enumerate(raw_choices):
        if isinstance(item, str):
            parsed.append(DropdownChoice(label=item, value=item))
        elif isinstance(item, dict):
            label = _parse_localized_text(
                item.get("label"),
                f"inputs.{input_key}.choices[{idx}].label",
                required=True,
            )
            value = item.get("value")
            if not isinstance(value, str):
                raise ValueError(
                    f"Dropdown input '{input_key}' choice #{idx + 1} must have a string 'value'."
                )
            parsed.append(DropdownChoice(label=label, value=value))
        else:
            raise ValueError(
                f"Dropdown input '{input_key}' choice #{idx + 1} must be a string or object."
            )
    return tuple(parsed)


def _parse_inputs(raw_inputs: Any) -> tuple[TemplateInput, ...]:
    """Validate and parse the ``inputs`` array of a template."""
    if raw_inputs is None:
        return ()
    if not isinstance(raw_inputs, list):
        raise ValueError("'inputs' must be a JSON array.")

    seen_keys: set[str] = set()
    parsed_inputs: list[TemplateInput] = []

    for idx, item in enumerate(raw_inputs):
        if not isinstance(item, dict):
            raise ValueError(f"Input #{idx + 1} must be a JSON object.")

        key = item.get("key")
        input_type = item.get("type")

        if not isinstance(key, str) or not key.strip():
            raise ValueError(f"Input #{idx + 1} is missing a valid string 'key'.")
        if key in seen_keys:
            raise ValueError(f"Duplicate input key '{key}'.")
        if not isinstance(input_type, str) or input_type not in VALID_INPUT_TYPES:
            raise ValueError(
                f"Input '{key}' has unsupported type '{input_type}'. "
                f"Expected one of: {', '.join(sorted(VALID_INPUT_TYPES))}."
            )

        label = _parse_localized_text(item.get("label"), f"inputs.{key}.label", required=True)
        placeholder = _parse_localized_text(
            item.get("placeholder", ""), f"inputs.{key}.placeholder", required=False
        )
        hint = _parse_localized_text(
            item.get("hint", ""), f"inputs.{key}.hint", required=False
        )

        choices: tuple[DropdownChoice, ...] = ()
        if input_type == "dropdown":
            raw_choices = item.get("choices") or item.get("options")
            choices = _parse_dropdown_choices(raw_choices, key)

        default_val = item.get("default", "")
        if default_val is None:
            default_val = ""
        elif not isinstance(default_val, str):
            default_val = str(default_val)

        if input_type == "dropdown" and default_val == "" and choices:
            if not any(c.value == "" for c in choices):
                default_val = choices[0].value

        seen_keys.add(key)
        parsed_inputs.append(
            TemplateInput(
                key=key.strip(),
                label=label,
                input_type=input_type,
                required=bool(item.get("required", False)),
                quote=bool(item.get("quote", False)),
                placeholder=placeholder,
                default=default_val,
                hint=hint,
                prefix=str(item.get("prefix", "")),
                suffix=str(item.get("suffix", "")),
                choices=choices,
            )
        )

    return tuple(parsed_inputs)


def _parse_options(raw_options: Any) -> tuple[TemplateOption, ...]:
    """Validate and parse the ``options`` array of a template."""
    if raw_options is None:
        return ()
    if not isinstance(raw_options, list):
        raise ValueError("'options' must be a JSON array.")

    seen_keys: set[str] = set()
    parsed_options: list[TemplateOption] = []

    for idx, item in enumerate(raw_options):
        if not isinstance(item, dict):
            raise ValueError(f"Option #{idx + 1} must be a JSON object.")

        key = item.get("key")
        flag = item.get("flag")

        if not isinstance(key, str) or not key.strip():
            raise ValueError(f"Option #{idx + 1} is missing a valid string 'key'.")
        if key in seen_keys:
            raise ValueError(f"Duplicate option key '{key}'.")
        if not isinstance(flag, str) or not flag.strip():
            raise ValueError(f"Option '{key}' is missing a valid string 'flag'.")

        label = _parse_localized_text(item.get("label"), f"options.{key}.label", required=True)
        warning_text = _parse_localized_text(
            item.get("warning_text", ""), f"options.{key}.warning_text", required=False
        )
        hint = _parse_localized_text(
            item.get("hint", ""), f"options.{key}.hint", required=False
        )

        danger_level = str(item.get("danger_level", "none")).lower().strip()
        if danger_level not in VALID_DANGER_LEVELS:
            raise ValueError(
                f"Option '{key}' has invalid danger_level '{danger_level}'. "
                f"Expected one of: {', '.join(sorted(VALID_DANGER_LEVELS))}."
            )

        seen_keys.add(key)
        parsed_options.append(
            TemplateOption(
                key=key.strip(),
                label=label,
                flag=flag.strip(),
                default=bool(item.get("default", False)),
                danger_level=danger_level,
                warning_text=warning_text,
                hint=hint,
            )
        )

    return tuple(parsed_options)


def parse_template_dict(data: Any, source_file: str = "") -> CommandTemplate:
    """Validate a raw parsed JSON dictionary and return a ``CommandTemplate``."""
    if not isinstance(data, dict):
        raise ValueError("Template root must be a JSON object.")

    for plain_field in ("id", "shell", "base_command", "command_pattern"):
        value = data.get(plain_field)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Missing or empty required string field '{plain_field}'.")

    shell = data["shell"].strip().lower()
    if shell not in VALID_SHELLS:
        raise ValueError(
            f"Unsupported shell '{shell}'. Expected 'cmd' or 'powershell'."
        )

    category = _parse_localized_text(data.get("category"), "category", required=True)
    title = _parse_localized_text(data.get("title"), "title", required=True)
    description = _parse_localized_text(data.get("description"), "description", required=True)

    inputs = _parse_inputs(data.get("inputs", []))
    options = _parse_options(data.get("options", []))

    return CommandTemplate(
        id=data["id"].strip(),
        category=category,
        title=title,
        shell=shell,
        description=description,
        base_command=data["base_command"].strip(),
        command_pattern=data["command_pattern"].strip(),
        inputs=inputs,
        options=options,
        source_file=source_file,
    )


def load_templates(custom_dir: Optional[Path] = None) -> TemplateLoadResult:
    """Load and validate all ``*.json`` templates from the templates directory.

    Malformed or invalid template files are skipped gracefully and reported in
    ``TemplateLoadResult.errors`` so the UI can warn the user without crashing.
    """
    templates_dir = get_templates_dir(custom_dir)
    templates: list[CommandTemplate] = []
    errors: list[TemplateLoadError] = []

    if not templates_dir.exists() or not templates_dir.is_dir():
        errors.append(
            TemplateLoadError(
                filename=str(templates_dir),
                reason="Templates directory does not exist.",
            )
        )
        return TemplateLoadResult(
            templates=templates,
            errors=errors,
            templates_dir=templates_dir,
        )

    seen_ids: set[str] = set()
    for json_path in sorted(templates_dir.glob("*.json")):
        try:
            raw_text = json_path.read_text(encoding="utf-8")
            raw_data = json.loads(raw_text)
            template = parse_template_dict(raw_data, source_file=json_path.name)
        except json.JSONDecodeError as exc:
            errors.append(
                TemplateLoadError(
                    filename=json_path.name,
                    reason=f"Invalid JSON syntax (line {exc.lineno}, col {exc.colno}): {exc.msg}",
                )
            )
            continue
        except (OSError, ValueError) as exc:
            errors.append(TemplateLoadError(filename=json_path.name, reason=str(exc)))
            continue

        if template.id in seen_ids:
            errors.append(
                TemplateLoadError(
                    filename=json_path.name,
                    reason=f"Duplicate template id '{template.id}'; skipped.",
                )
            )
            continue

        seen_ids.add(template.id)
        templates.append(template)

    return TemplateLoadResult(
        templates=templates,
        errors=errors,
        templates_dir=templates_dir,
    )


def group_by_category(
    templates: list[CommandTemplate],
    language: str = "en",
) -> dict[str, list[CommandTemplate]]:
    """Group templates into an ordered mapping of localized ``category -> [templates]``."""
    grouped: dict[str, list[CommandTemplate]] = {}
    for template in templates:
        if isinstance(template.category, dict):
            cat_label = (
                template.category.get(language)
                or template.category.get("en")
                or next(iter(template.category.values()), "Other")
            )
        else:
            cat_label = template.category
        grouped.setdefault(cat_label, []).append(template)
    return grouped
