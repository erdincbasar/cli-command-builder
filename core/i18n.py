"""Two-layer localization engine (UI locales/*.json + localized template fields).

Resolves external ``locales/`` relative to the runtime executable directory so
packaged PyInstaller builds can load and extend translations dynamically.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any, Optional, Union

from .template_loader import get_app_base_dir

LocalizedText = Union[str, dict[str, str]]


@dataclass(frozen=True)
class LanguageInfo:
    """Metadata for a supported display language."""

    code: str
    native_name: str
    short_code: str


SUPPORTED_LANGUAGES: tuple[LanguageInfo, ...] = (
    LanguageInfo(code="en", native_name="English", short_code="EN"),
    LanguageInfo(code="tr", native_name="Türkçe", short_code="TR"),
    LanguageInfo(code="es", native_name="Español", short_code="ES"),
    LanguageInfo(code="de", native_name="Deutsch", short_code="DE"),
    LanguageInfo(code="fr", native_name="Français", short_code="FR"),
    LanguageInfo(code="pt", native_name="Português", short_code="PT"),
    LanguageInfo(code="ru", native_name="Русский", short_code="RU"),
    LanguageInfo(code="zh", native_name="中文 (简体)", short_code="ZH"),
    LanguageInfo(code="ja", native_name="日本語", short_code="JA"),
    LanguageInfo(code="ar", native_name="العربية", short_code="AR"),
)

SUPPORTED_LANGUAGE_CODES: set[str] = {lang.code for lang in SUPPORTED_LANGUAGES}


def get_locales_dir(custom_dir: Optional[Path] = None) -> Path:
    """Return the external ``locales/`` directory path (PyInstaller-safe)."""
    if custom_dir is not None:
        return Path(custom_dir).resolve()
    return get_app_base_dir() / "locales"


def get_language_info(code: str) -> LanguageInfo:
    """Look up ``LanguageInfo`` by code, defaulting to English."""
    normalized = code.strip().lower()
    for info in SUPPORTED_LANGUAGES:
        if info.code == normalized:
            return info
    return SUPPORTED_LANGUAGES[0]


def resolve_localized(
    value: LocalizedText,
    language: str,
    fallback: str = "en",
) -> str:
    """Resolve either a plain string or a ``{lang: text}`` dictionary.

    Falls back gracefully in order: requested language -> ``en`` -> first
    available non-empty translation -> empty string.
    """
    if isinstance(value, str):
        return value

    if isinstance(value, dict):
        lang_key = language.strip().lower()
        if lang_key in value and value[lang_key]:
            return str(value[lang_key])
        if fallback in value and value[fallback]:
            return str(value[fallback])
        for candidate in value.values():
            if candidate:
                return str(candidate)
    return ""


class I18nManager:
    """Loads UI string bundles from ``locales/*.json`` and resolves text."""

    def __init__(
        self,
        language: str = "en",
        locales_dir: Optional[Path] = None,
    ) -> None:
        self._locales_dir = get_locales_dir(locales_dir)
        self._bundles: dict[str, dict[str, str]] = {}
        self._fallback_bundle: dict[str, str] = self._load_bundle("en")
        self._language: str = "en"
        self.set_language(language)

    @property
    def language(self) -> str:
        """Return the active language code (e.g. ``'en'``, ``'tr'``)."""
        return self._language

    @property
    def language_info(self) -> LanguageInfo:
        """Return metadata for the active language."""
        return get_language_info(self._language)

    @property
    def locales_dir(self) -> Path:
        """Return the resolved external ``locales/`` directory."""
        return self._locales_dir

    def _load_bundle(self, lang_code: str) -> dict[str, str]:
        """Load and cache one ``locales/<lang_code>.json`` file safely."""
        if lang_code in self._bundles:
            return self._bundles[lang_code]

        bundle_path = self._locales_dir / f"{lang_code}.json"
        if not bundle_path.exists():
            self._bundles[lang_code] = {}
            return {}

        try:
            raw = json.loads(bundle_path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                cleaned = {str(k): str(v) for k, v in raw.items()}
                self._bundles[lang_code] = cleaned
                return cleaned
        except (OSError, json.JSONDecodeError):
            pass

        self._bundles[lang_code] = {}
        return {}

    def set_language(self, lang_code: str) -> str:
        """Switch the active UI language and return the validated code."""
        normalized = lang_code.strip().lower()
        if normalized not in SUPPORTED_LANGUAGE_CODES:
            normalized = "en"
        self._language = normalized
        self._load_bundle(normalized)
        return self._language

    def t(self, key: str, **kwargs: Any) -> str:
        """Translate a UI string key using active bundle with English fallback."""
        active_bundle = self._bundles.get(self._language, {})
        text = active_bundle.get(key) or self._fallback_bundle.get(key) or key
        if kwargs:
            try:
                return text.format(**kwargs)
            except (KeyError, ValueError):
                return text
        return text

    def resolve(self, value: LocalizedText) -> str:
        """Resolve a template's plain string or localized dictionary."""
        return resolve_localized(value, self._language, fallback="en")
