# Visual Command Builder (GUI-to-CLI Wrapper)

A lightweight, modular, **template-driven Windows desktop application** built with Python 3.11+ and CustomTkinter. Select folders/files, configure parameters and flags visually, and copy clean, sanitized **CMD** and **PowerShell** commands without memorizing CLI syntax.

> **Zero-Execution Security Principle:** This application **never** runs generated commands (zero `subprocess` or `os.system` usage). It validates, sanitizes, and formats commands strictly for manual copy-paste into your own terminal.

---

## Project Structure

```text
cli-command-builder/
├── main.py                      # Main window, i18n wiring, and lifecycle
├── config.json                  # Auto-created beside app/.exe (language & theme)
├── core/
│   ├── __init__.py
│   ├── config_manager.py        # Loads/saves persistent language & appearance
│   ├── i18n.py                  # Two-layer localization (UI locales + templates)
│   ├── template_loader.py       # External JSON discovery, validation & fallback
│   ├── command_builder.py       # Command compiler + root-drive safety guardrails
│   └── path_sanitizer.py        # Windows path quoting & trailing-\ escape fix
├── ui/
│   ├── __init__.py
│   ├── sidebar.py               # Categorized navigation with non-truncating rows
│   ├── dynamic_form.py          # JSON-driven inputs, pickers, hints & Globe menu
│   ├── language_menu.py         # Globe button (🌐) + Top 10 languages popover
│   └── preview_panel.py         # Live preview, alert borders & 2s copy feedback
├── locales/                     # External UI translations (en, tr, es, de, fr, pt, ru, zh, ja, ar)
└── templates/                   # 8 external JSON templates across 4 categories
    ├── file_robocopy.json
    ├── file_archive_tar.json
    ├── system_dism_sfc.json
    ├── system_winget.json
    ├── network_port_killer.json
    ├── network_dns_flush.json
    ├── ps_bulk_rename.json
    └── ps_file_hash.json
```

---

## Running From Source

```powershell
pip install -r requirements.txt
python main.py
```

---

## Packaging as a Standalone Windows `.exe` (PyInstaller)

Because `core/template_loader.py`, `core/i18n.py`, and `core/config_manager.py` resolve external assets via `Path(sys.executable).resolve().parent` when `sys.frozen` is `True`, you can ship `templates/` and `locales/` right next to the compiled `.exe` so users can add new JSON templates or translations without recompiling:

```powershell
pip install pyinstaller
pyinstaller --onefile --noconsole --name "VisualCommandBuilder" main.py
```

Then place the `templates/` and `locales/` folders beside `dist\VisualCommandBuilder.exe`:

```text
dist/
├── VisualCommandBuilder.exe
├── config.json          # Created automatically on first preference change
├── locales/
└── templates/
```

---

## Adding Custom JSON Templates

Drop any `.json` file into `templates/` and click **Reload Templates** in the sidebar. Display fields (`category`, `title`, `description`, input `label`/`placeholder`/`hint`, dropdown choice `label`, and option `label`/`warning_text`/`hint`) accept either a plain string or a localized dictionary:

```json
"title": {
  "en": "Robocopy Folder Sync",
  "tr": "Robocopy Klasör Eşitleme"
}
```

Any omitted language automatically falls back to `"en"`. Malformed JSON files are skipped safely with a dismissible warning banner.
