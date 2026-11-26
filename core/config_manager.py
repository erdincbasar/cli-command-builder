"""Persistent user configuration manager (language and appearance theme).

Stores ``config.json`` directly next to the executable (when frozen via
PyInstaller/Nuitka) or in the project root when running from source.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Optional

from .template_loader import get_app_base_dir

DEFAULT_LANGUAGE = "en"
DEFAULT_APPEARANCE = "Dark"
VALID_APPEARANCES = {"System", "Light", "Dark"}


@dataclass
class AppConfig:
    """In-memory representation of persisted application preferences."""

    language: str = DEFAULT_LANGUAGE
    appearance: str = DEFAULT_APPEARANCE


def get_config_path(custom_path: Optional[Path] = None) -> Path:
    """Return the path to ``config.json`` next to the executable or project root."""
    if custom_path is not None:
        return Path(custom_path).resolve()
    return get_app_base_dir() / "config.json"


def load_config(custom_path: Optional[Path] = None) -> AppConfig:
    """Load persisted settings from ``config.json``, falling back to defaults."""
    config_path = get_config_path(custom_path)
    if not config_path.exists():
        return AppConfig()

    try:
        raw = json.loads(config_path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            return AppConfig()
    except (OSError, json.JSONDecodeError):
        return AppConfig()

    language = str(raw.get("language", DEFAULT_LANGUAGE)).strip().lower() or DEFAULT_LANGUAGE
    appearance = str(raw.get("appearance", DEFAULT_APPEARANCE)).strip()
    if appearance not in VALID_APPEARANCES:
        appearance = DEFAULT_APPEARANCE

    return AppConfig(language=language, appearance=appearance)


def save_config(config: AppConfig, custom_path: Optional[Path] = None) -> bool:
    """Persist *config* to ``config.json``. Returns False if write fails."""
    config_path = get_config_path(custom_path)
    payload = {
        "language": config.language,
        "appearance": config.appearance,
    }
    try:
        config_path.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        return True
    except OSError:
        return False
