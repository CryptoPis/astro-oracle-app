"""Server texts of the later languages: one file per language (app/locales/<code>.json), so a native speaker can review
a language in one place. ka / en / ru keep their texts next to the code; English stays the fallback for anything missing.

A file has four sections:
  tables     "module.NAME" -> the row of that table in this language (or, for item tables, {item: text})
  kb         knowledge-base file -> {"path/to/node": value}: `value` becomes node[code] (app/astro_kb.load applies it)
  legal      the /privacy and /terms texts (app/api/legal.py)
  bot_texts  the bot's description and command menu (scripts/set_bot_texts.py)

Each table calls add_rows / add_items right after it is defined; scripts/lang_check.py then sees the language there.
"""
import json
from functools import lru_cache
from pathlib import Path

_DIR = Path(__file__).resolve().parent


@lru_cache
def codes() -> tuple[str, ...]:
    return tuple(sorted(p.stem for p in _DIR.glob("*.json")))


@lru_cache
def data(code: str) -> dict:
    return json.loads((_DIR / f"{code}.json").read_text(encoding="utf-8"))


def section(name: str) -> dict[str, object]:
    """{code: that language's section} for every language file that has it."""
    return {c: data(c)[name] for c in codes() if name in data(c)}


def table(name: str) -> dict[str, object]:
    return {c: t[name] for c, t in section("tables").items() if name in t}


def add_rows(tbl: dict, name: str, convert=None) -> dict:
    """A table keyed by language ({"en": ..., "ka": ...}): adds each file's row (never replaces one)."""
    for code, row in table(name).items():
        tbl.setdefault(code, convert(row) if convert else row)
    return tbl


def add_items(tbl: dict, name: str) -> dict:
    """A table keyed by item, with the languages inside ({"Aries": {"en": ..., "ka": ...}})."""
    for code, row in table(name).items():
        for item, text in row.items():
            if item in tbl:
                tbl[item].setdefault(code, text)
    return tbl


def overlay_kb(name: str, kb: dict) -> dict:
    """Puts each language's knowledge-base texts into the loaded file `name` (in place): node[code] = value."""
    for code, files in section("kb").items():
        for path, value in files.get(name, {}).items():
            node = kb
            for part in path.split("/"):
                node = node[part] if isinstance(node, dict) else node[int(part)]
            node.setdefault(code, value)
    return kb
