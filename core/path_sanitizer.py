"""Windows path normalization, quoting, and safety helpers.

Handles common Windows CLI edge cases such as spaces in file/folder paths,
mixed path separators, root drive detection, and the trailing backslash
quote-escaping bug (e.g. ``"C:\\Folder\\"`` breaking ``robocopy``).
"""

from __future__ import annotations

import re

_ROOT_DRIVE_PATTERN = re.compile(r"^[A-Za-z]:\\?$")
_CMD_SPECIAL_CHARS = set(' \t&()^%!;,')
_PS_SPECIAL_CHARS = set(" \t&()^%!;,$`'@{}[]#")


def normalize_windows_path(raw_path: str) -> str:
    """Normalize a raw path string into a clean Windows-style path.

    - Trims surrounding whitespace and accidental outer quotes.
    - Converts forward slashes (``/``) into backslashes (``\\``).
    - Collapses duplicate backslashes while preserving UNC prefixes (``\\\\``).
    """
    cleaned = raw_path.strip()
    if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in {'"', "'"}:
        cleaned = cleaned[1:-1].strip()

    if not cleaned:
        return ""

    cleaned = cleaned.replace("/", "\\")

    is_unc = cleaned.startswith("\\\\")
    if is_unc:
        remainder = re.sub(r"\\{2,}", r"\\", cleaned[2:])
        cleaned = f"\\\\{remainder}"
    else:
        cleaned = re.sub(r"\\{2,}", r"\\", cleaned)

    # Ensure bare drive letters like "C:" normalize to "C:\"
    if re.fullmatch(r"[A-Za-z]:", cleaned):
        cleaned = f"{cleaned}\\"

    return cleaned


def is_root_drive(raw_path: str) -> bool:
    """Return True if *raw_path* refers to a Windows root drive (e.g. ``C:\\``)."""
    normalized = normalize_windows_path(raw_path)
    if not normalized:
        return False
    return bool(_ROOT_DRIVE_PATTERN.fullmatch(normalized))


def sanitize_windows_path(
    raw_path: str,
    force_quote: bool = False,
    shell: str = "cmd",
) -> str:
    """Sanitize and safely quote a Windows file or directory path for CLI use.

    Rules applied:
    1. Normalize separators to Windows backslashes (``\\``).
    2. Preserve root drives (e.g. ``C:\\``) unquoted so ``\"`` escaping bugs
       cannot corrupt tools such as ``robocopy``.
    3. Strip trailing backslashes from non-root paths before quoting so a path
       like ``C:\\New Folder\\`` becomes ``"C:\\New Folder"``.
    4. Wrap in double quotes when *force_quote* is True or the path contains
       spaces or shell-sensitive characters.
    """
    normalized = normalize_windows_path(raw_path)
    if not normalized:
        return ""

    if is_root_drive(normalized):
        drive_letter = normalized[0].upper()
        return f"{drive_letter}:\\"

    # Strip trailing backslashes on non-root directories to avoid trailing \" bug
    trimmed = normalized.rstrip("\\")
    if not trimmed:
        return ""

    # Escape any stray embedded double quotes safely per shell
    if '"' in trimmed:
        if shell.lower() == "powershell":
            trimmed = trimmed.replace('"', '`"')
        else:
            trimmed = trimmed.replace('"', "")

    special_chars = _PS_SPECIAL_CHARS if shell.lower() == "powershell" else _CMD_SPECIAL_CHARS
    needs_quotes = force_quote or any(ch in special_chars for ch in trimmed)

    if needs_quotes:
        return f'"{trimmed}"'
    return trimmed


def sanitize_text_value(
    raw_value: str,
    force_quote: bool = False,
    shell: str = "cmd",
) -> str:
    """Sanitize a generic text/parameter input value for CLI insertion.

    When *force_quote* is True, wraps the value in double quotes (safely
    escaping embedded quotes). When False, preserves multi-token arguments
    such as ``*.tmp *.log`` or ``node_modules .git`` without merging them into
    a single quoted string.
    """
    cleaned = raw_value.strip()
    if not cleaned:
        return ""

    if not force_quote:
        return cleaned

    if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in {'"', "'"}:
        cleaned = cleaned[1:-1]

    if shell.lower() == "powershell":
        escaped = cleaned.replace('"', '`"')
    else:
        escaped = cleaned.replace('"', "")

    return f'"{escaped}"'
