"""Output quality guard for AI text in the non-English languages (GUARDED: ka, ru, es, pt, tr, hi).

Free models sometimes fall into loops in Georgian: an invented word repeated dozens of times, half-Latin text,
endless sentences. Every guarded answer is checked before it reaches a user or the shared cache; a rejected answer
is retried, then another model is tried, then a short hand-written text is used (see provider.py and
fallbacks.py). Checks are cheap heuristics, tuned so that normal readings pass:

- a long word (6+ letters) appearing more often than a normal text allows;
- a repeated 3-word sequence (a loop);
- a long word glued to itself or a letter repeated 5+ times;
- too many letters outside the target script (Georgian: Mkhedruli; Russian: Cyrillic; Hindi: Devanagari;
  Spanish, Portuguese, Turkish: Latin);
- an absurdly long sentence;
- Spanish, Portuguese, Turkish: a long text without any of the language's own letters (accents stripped, or English
  written instead), letters of another of these languages (ã in Spanish, ñ in Portuguese, á in Turkish), or Spanish
  and Portuguese confused (their small words: "el, los, una, y" against "você, não, uma, e").
"""
import re
from collections import Counter
from contextvars import ContextVar

# set by the provider when it had to return the hand-written fallback; the shared cache must not keep it
fallback_used: ContextVar[bool] = ContextVar("ai_fallback_used", default=False)

# a word: letters, plus Devanagari's vowel signs and virama (combining marks, which \w does not count as letters)
_WORD = re.compile(r"(?:[^\W\d_]|[ऀ-ॣॱ-ॿ])+", re.UNICODE)
_SENTENCE = re.compile(r"[.!?…;:\n।॥]+")   # + the Devanagari danda and double danda
_LATIN = re.compile(r"[A-Za-zÀ-ÖØ-öø-ɏ]")
_SCRIPT = {"ka": re.compile(r"[Ⴀ-ჿᲐ-Ჿⴀ-⴯]"), "ru": re.compile(r"[Ѐ-ӿ]"), "hi": re.compile(r"[ऀ-ॣॱ-ॿ]"),
           "es": _LATIN, "pt": _LATIN, "tr": _LATIN}
GUARDED = frozenset(_SCRIPT)

# the Latin-script languages: their own letters (a long natural text has some), and the letters of the others
_OWN = {"es": "áéíóúñ¿¡", "pt": "ãõçáéíóúâêôà", "tr": "çğışöü"}
_FOREIGN = {"es": "ãõçâêôàğış", "pt": "ñ¿¡ğış", "tr": "ñãõáéíóúàêô¿¡"}
_SMALL_WORDS = {"es": {"el", "los", "las", "del", "una", "pero", "muy", "y", "tu", "tus", "hoy", "con"},
                "pt": {"você", "não", "uma", "com", "do", "da", "dos", "das", "os", "seu", "sua", "e", "hoje", "muito", "ao"}}
OWN_MIN_LETTERS = 150        # letters in one text (or a whole answer) above which its own letters must show

MIN_SCRIPT_SHARE = 0.85      # letters in the target script / all letters
MAX_SENTENCE_WORDS = 55
LONG_WORD = 6


def strings_in(obj) -> list[str]:
    """Every string value inside a JSON-like structure (keys are ignored)."""
    if isinstance(obj, str):
        return [obj]
    if isinstance(obj, dict):
        return [s for v in obj.values() for s in strings_in(v)]
    if isinstance(obj, (list, tuple)):
        return [s for v in obj for s in strings_in(v)]
    return []


def problems(text: str, lang: str, loop_min: int = 3) -> list[str]:
    """Reasons to reject `text` (empty list = looks fine). Only the GUARDED languages are checked."""
    if lang not in _SCRIPT or not text.strip():
        return []
    out: list[str] = []
    words = [w.lower() for w in _WORD.findall(text)]
    n = len(words)
    if not n:
        return ["no words"]

    letters = sum(len(w) for w in words)
    in_script = len(_SCRIPT[lang].findall(text))
    if letters >= 20 and in_script / letters < MIN_SCRIPT_SHARE:
        out.append(f"script share {in_script / letters:.2f}")

    # a normal reading uses a content word a few times; a loop uses it dozens of times
    limit = max(4, int(n * 0.03) + 2)
    for w, c in Counter(w for w in words if len(w) >= LONG_WORD).most_common(3):
        if c > limit:
            out.append(f"word repeated {c}x (limit {limit})")
            break

    tri = Counter(zip(words, words[1:], words[2:]))
    if tri and (top := tri.most_common(1)[0])[1] >= loop_min:
        out.append(f"3-word loop repeated {top[1]}x")

    if re.search(r"(.)\1{4,}", text) or re.search(r"(\w{4,})\1{2,}", text):
        out.append("character loop")
    if any(len(w) > 30 for w in words):
        out.append("absurdly long word")

    longest = max((len(_WORD.findall(s)) for s in _SENTENCE.split(text)), default=0)
    if longest > MAX_SENTENCE_WORDS:
        out.append(f"sentence of {longest} words")
    if lang in _OWN:
        out += _latin_language_problems(text.lower(), words, letters, lang)
    return out


def _latin_language_problems(low: str, words: list[str], letters: int, lang: str) -> list[str]:
    out = []
    if letters >= OWN_MIN_LETTERS and not any(ch in low for ch in _OWN[lang]):
        out.append(f"no diacritics of {lang}")
    if (foreign := sum(low.count(ch) for ch in _FOREIGN[lang])) >= 3:
        out.append(f"foreign letters ({foreign})")
    if lang in _SMALL_WORDS and len(words) >= 15:
        other = "pt" if lang == "es" else "es"
        mine = sum(w in _SMALL_WORDS[lang] for w in words)
        theirs = sum(w in _SMALL_WORDS[other] for w in words)
        if theirs >= 3 and theirs > mine:
            out.append(f"looks like {other}")
    return out


def payload_problems(payload, lang: str) -> list[str]:
    """Checks every field on its own and all of them together (loops often span fields; so do a stripped language's
    missing letters, which no single short field shows)."""
    texts = strings_in(payload)
    found: list[str] = []
    for t in texts:
        found += problems(t, lang)
    joined = problems(" \n".join(texts), lang, loop_min=4)   # one phrase per card is fine, a loop is not
    found += [p for p in joined if p.startswith(("word repeated", "3-word loop", "no diacritics", "looks like"))]
    return sorted(set(found))


def is_ok(payload, lang: str) -> bool:
    return not payload_problems(payload, lang)
