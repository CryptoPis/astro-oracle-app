"""The languages the server speaks: ONE registry (docs/I18N.md). English is the default and the fallback.

A code is added here only when every table that has a per-language block has it too: `python -m scripts.lang_check`
lists what is missing, and tests/test_lang_registry.py fails if a registered language is incomplete.
"""

# code -> its own name (shown in the picker); the order is the picker's order
LANGUAGES = {"ka": "ქართული", "en": "English", "ru": "Русский", "es": "Español", "pt": "Português (Brasil)", "tr": "Türkçe", "hi": "हिन्दी"}
DEFAULT_LANG = "en"
SUPPORTED_LANGS = tuple(LANGUAGES)
RTL_LANGS: frozenset[str] = frozenset()     # codes written right to left (none yet)


def normalize(code: str | None) -> str:
    """A Telegram language_code ('ru', 'ru-RU', 'EN', 'de', None) to a supported code, else English."""
    code = (code or "").strip().lower().replace("_", "-")
    for candidate in (code, code[:2]):
        if candidate in LANGUAGES:
            return candidate
    return DEFAULT_LANG


def pick(table: dict, lang: str | None, default=None):
    """table[lang], else table[English], else `default`: the one fallback rule for per-language texts."""
    return table.get(lang) or table.get(DEFAULT_LANG) or default
