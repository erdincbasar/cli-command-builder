"""Core engine package for the Visual Command Builder."""

from .command_builder import CommandBuildResult, build_command
from .config_manager import AppConfig, get_config_path, load_config, save_config
from .i18n import (
    SUPPORTED_LANGUAGES,
    I18nManager,
    LanguageInfo,
    LocalizedText,
    get_language_info,
    get_locales_dir,
    resolve_localized,
)
from .path_sanitizer import (
    is_root_drive,
    normalize_windows_path,
    sanitize_text_value,
    sanitize_windows_path,
)
from .template_loader import (
    CommandTemplate,
    DropdownChoice,
    TemplateInput,
    TemplateLoadError,
    TemplateLoadResult,
    TemplateOption,
    get_app_base_dir,
    get_templates_dir,
    group_by_category,
    load_templates,
)

__all__ = [
    "AppConfig",
    "CommandBuildResult",
    "CommandTemplate",
    "DropdownChoice",
    "I18nManager",
    "LanguageInfo",
    "LocalizedText",
    "SUPPORTED_LANGUAGES",
    "TemplateInput",
    "TemplateLoadError",
    "TemplateLoadResult",
    "TemplateOption",
    "build_command",
    "get_app_base_dir",
    "get_config_path",
    "get_language_info",
    "get_locales_dir",
    "get_templates_dir",
    "group_by_category",
    "is_root_drive",
    "load_config",
    "load_templates",
    "normalize_windows_path",
    "resolve_localized",
    "sanitize_text_value",
    "sanitize_windows_path",
    "save_config",
]
