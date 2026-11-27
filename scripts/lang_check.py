"""What a language is missing: every per-language table of the server and of the Mini App, checked for one code.

    python -m scripts.lang_check            # every registered language (exit 1 if any gap)
    python -m scripts.lang_check de         # a candidate language: lists everything still to translate

The tables are the ones docs/I18N.md lists. A language goes into the registries (app/i18n.py and LANGUAGES in
frontend/app.html) only when this prints no gap for it.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

CODE = re.compile(r"^[a-z]{2}$")


def localized(node) -> bool:
    """A dict that carries the same text in several languages: {"en": ..., "ka": ..., "ru": ...}."""
    return isinstance(node, dict) and "en" in node and all(CODE.match(k) for k in node)


def walk(node, path=""):
    if localized(node):
        yield path, node
    elif isinstance(node, dict):
        for k, v in node.items():
            yield from walk(v, f"{path}/{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from walk(v, f"{path}[{i}]")


def kb_gaps(code: str) -> dict[str, list[str]]:
    out = {}
    for f in sorted((ROOT / "app" / "astro_kb").glob("*.json")):
        from app.locales import overlay_kb   # the later languages keep their KB texts in app/locales/<code>.json
        data = json.loads(f.read_text(encoding="utf-8"))
        data.pop("_about", None)
        data = overlay_kb(f.stem, data)
        nodes = list(walk(data))
        missing = [p for p, n in nodes if code not in n]
        # top-level language blocks ({"ka": {...}, "en": {...}}) are caught by the rule above only when their leaves are
        # codes; also accept files that keep a block per code under each entry
        out[f"astro_kb/{f.name}"] = missing if nodes else []
    return out


def python_tables() -> dict[str, dict]:
    """name -> a table keyed by language (row-per-language) or by item (language inside)."""
    from app.ai import fallbacks
    from app.bot import handlers, scheduler
    from app.core import astro, sphere, tarot
    return {
        "astro.SIGN_NAMES (items)": astro.SIGN_NAMES, "astro.MOON_PHASE_NAMES (items)": astro.MOON_PHASE_NAMES,
        "tarot.CARD_NAMES (items)": tarot.CARD_NAMES, "tarot.REVERSED_LABEL (lang row)": tarot.REVERSED_LABEL,
        "sphere.ANSWERS (lang rows)": sphere.ANSWERS, "sphere.ADVICE (lang rows)": sphere.ADVICE,
        "fallbacks.T (lang rows)": fallbacks.T, "bot WELCOME (lang row)": handlers.WELCOME,
        "bot OPEN_BTN (lang row)": handlers.OPEN_BTN, "bot HEADER (lang row)": scheduler.HEADER,
    }


def table_gaps(code: str) -> dict[str, list[str]]:
    out = {}
    for name, table in python_tables().items():
        if name.endswith("(items)"):
            out[name] = [k for k, v in table.items() if code not in v]
        else:
            out[name] = [] if code in table else [code]
    return out


def frontend_gaps(code: str) -> dict[str, list[str]]:
    """The Mini App's own tables: I18N (frontend/app.html), TX/TX2 (static/chamber/stations.js), the chamber modules' TX;
    for a later language, its pack (static/lang/<code>.json) against the English of all of them."""
    import shutil
    if not shutil.which("node"):
        return {"frontend (node is not installed, skipped)": []}
    from tests.test_i18n import CH, LANGS, i18n, lang_blocks
    out = {}
    tx = i18n()
    en = set(tx["en"])
    if code not in tx and (p := pack(code)) is not None:
        # a later language: its texts are a pack (static/lang/<code>.json); the room's part holds TX and TX2
        out[f"static/lang/{code}.json app"] = sorted(en - set(p.get("app", {})))
        st = CH / "stations.js"
        room = set(lang_blocks(st)["en"]) | set(lang_blocks(st, ("en",), "const TX2 = {")["en"])
        out[f"static/lang/{code}.json tx"] = sorted(room - set(p.get("tx", {})))
        return out
    out["app.html I18N"] = sorted(en - set(tx.get(code, {}))) if code in tx else sorted(en)
    for f in sorted(CH.glob("*.js")):
        if "const TX = {" not in f.read_text(encoding="utf-8"):
            continue
        try:
            blocks = lang_blocks(f, (*LANGS, code) if code not in LANGS else LANGS)
        except AssertionError:   # a module whose table has only some of the codes
            out[f"chamber/{f.name} TX"] = [code]
            continue
        out[f"chamber/{f.name} TX"] = sorted(set(blocks["en"]) - set(blocks.get(code, {}))) if code in blocks else sorted(blocks["en"])
    return out


def pack(code: str) -> dict | None:
    """The Mini App's text pack of a later language (static/lang/<code>.json), or None."""
    f = ROOT / "static" / "lang" / f"{code}.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None


def gaps(code: str) -> dict[str, list[str]]:
    return {**kb_gaps(code), **table_gaps(code), **frontend_gaps(code)}


def main(argv: list[str]) -> int:
    from app.i18n import LANGUAGES
    codes = argv or [c for c in LANGUAGES if c != "en"]
    bad = 0
    for code in codes:
        g = {k: v for k, v in gaps(code).items() if v}
        total = sum(len(v) for v in g.values())
        print(f"{code}: {'complete' if not g else f'{total} gap(s) in {len(g)} table(s)'}")
        for name, missing in g.items():
            print(f"  {name}: {len(missing)} missing, e.g. {', '.join(map(str, missing[:4]))}")
        bad += bool(g)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
