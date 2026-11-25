"""Does the real model answer every practice in the reader's language? (dev tool, the owner runs it with a key)

    PowerShell:  $env:AI_PROVIDER = "groq"; $env:GROQ_API_KEY = "<your key>"; python -m scripts.ai_lang_check
    bash:        AI_PROVIDER=groq GROQ_API_KEY=<your key> python -m scripts.ai_lang_check [--langs es,pt,tr,hi] [--photo cup.jpg]

The key is read from the environment only (never printed, never written anywhere); without AI_PROVIDER=groq and a key it
stops before any call. For each language it runs ONE sample per practice through the app's own path (get_ai: the same
prompts, models, retries and quality guard the users get) and reports per sample:
  - ok         the answer passed the guard on the first model and reads as the language;
  - retried    the guard rejected an answer (the reasons are listed) and a retry or another model passed;
  - fallback   every model failed: the user would see the short hand-written text;
  - error      no answer (rate limit, outage, invalid JSON).
Script / letter checks on the final answer: the share of letters in the target script (Devanagari for hi, Latin for
es/pt/tr), the language's own letters (á ñ / ã ç / ğ ı ş), and letters or small words of a neighbouring language.
Aura and coffee need a photo (--photo; one is used for both); without it they are skipped. The answers are saved to
dist/ai_lang_check/<lang>-<practice>.json for a native speaker to read.
"""
import argparse
import asyncio
import json
import logging
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
OUT = ROOT / "dist" / "ai_lang_check"

SCRIPT = {"hi": re.compile(r"[ऀ-ॿ]"), "es": re.compile(r"[A-Za-zÀ-ɏ]"), "pt": re.compile(r"[A-Za-zÀ-ɏ]"),
          "tr": re.compile(r"[A-Za-zÀ-ɏ]")}
OWN = {"es": "áéíóúñ¿¡", "pt": "ãõçáéíóúâêô", "tr": "çğışöü", "hi": ""}
# a sample question / dream in the language, so the model is not nudged by English input
INPUT = {
    "es": {"q": "¿Me quiere de verdad?", "dream": "Soñé que nadaba en el mar y un delfín me llevaba hasta la orilla.", "adv": "¿Qué me espera esta semana en el trabajo?"},
    "pt": {"q": "Ele gosta mesmo de mim?", "dream": "Sonhei que nadava no mar e um golfinho me levava até a praia.", "adv": "O que me espera no trabalho esta semana?"},
    "tr": {"q": "Beni gerçekten seviyor mu?", "dream": "Rüyamda denizde yüzüyordum ve bir yunus beni kıyıya götürdü.", "adv": "Bu hafta işte beni neler bekliyor?"},
    "hi": {"q": "क्या वह सच में मुझसे प्यार करता है?", "dream": "मैंने सपना देखा कि मैं समुद्र में तैर रहा था और एक डॉल्फ़िन मुझे किनारे तक ले गई।", "adv": "इस हफ़्ते काम में मेरे लिए क्या है?"},
}


def cases(lang: str):
    from app.ai import prompts as P
    from app.core import tarot
    t = INPUT[lang]
    name = lambda slug: tarot.CARD_NAMES[slug].get(lang, tarot.CARD_NAMES[slug]["en"])   # noqa: E731
    three = [{"id": s, "name": tarot.CARD_NAMES[s]["en"], "local_name": name(s), "reversed": r}
             for s, r in (("tower", False), ("lovers", True), ("sun", False))]
    return [
        ("tarot", P.TarotAI, lambda: P.tarot_prompt(lang, "three", three, ["past", "present", "future"], "Pisces", t["q"]), {}),
        ("horoscope", P.HoroscopeAI, lambda: P.horoscope_prompt(lang, "Leo", "day", "2026-11-26", "Waxing Crescent"), {}),
        ("energy", P.EnergyAI, lambda: P.energy_prompt(lang, "Libra", "Waxing Crescent", "2026-11-26"), {"fast": True}),
        ("dream", P.DreamAI, lambda: P.dream_prompt(lang, t["dream"], "Cancer", "Full Moon"), {}),
        ("numerology", P.NumerologyAI, lambda: P.numerology_prompt(lang, 7), {}),
        ("personal year", P.PersonalYearAI, lambda: P.personal_year_prompt(lang, 5, 2026), {"fast": True}),
        ("moon ritual", P.MoonRitualAI, lambda: P.moon_ritual_prompt(lang, "Waxing Crescent", 27, "2026-11-26", "waxing_crescent"), {}),
        ("compatibility", P.CompatAI, lambda: P.compat_prompt(lang, "Aries", "Cancer", 64), {}),
        ("advisor", P.AdvisorAI, lambda: P.advisor_prompt(lang, "Sun sign Leo, born 1993-07-29", [], t["adv"]), {}),
        ("kundli", P.KundliAI, lambda: P.kundli_prompt(lang, "Lagna Scorpio; Moon in Taurus, nakshatra Rohini pada 2; Sun in Cancer, house 9; "
                                                               "mahadasha Venus until 2031"), {}),
        ("aura", P.AuraAI, lambda: P.aura_prompt(lang), {"photo": True}),
        ("coffee", P.CoffeeAI, lambda: P.coffee_prompt(lang), {"photo": True}),
    ]


def script_report(payload, lang: str) -> list[str]:
    from app.ai.quality import payload_problems, strings_in
    text = " ".join(strings_in(payload))
    letters = [c for c in text if c.isalpha() or "ऀ" <= c <= "ॿ"]
    share = sum(bool(SCRIPT[lang].match(c)) for c in letters) / max(1, len(letters))
    notes = [f"script {share:.0%}"]
    if OWN[lang]:
        n = sum(text.lower().count(c) for c in OWN[lang])
        notes.append(f"own letters {n}")
    return notes + payload_problems(payload, lang)


class Rejects(logging.Handler):
    """Collects the provider's 'AI quality reject' warnings (reasons only: the log never carries user text)."""
    def __init__(self):
        super().__init__(logging.WARNING)
        self.items: list[str] = []

    def emit(self, record):
        msg = record.getMessage()
        if "quality reject" in msg or "invalid JSON" in msg or "unavailable" in msg:
            self.items.append(re.sub(r"\s+", " ", msg)[:200])


async def run(langs: list[str], photo: bytes | None) -> int:
    from app.ai import quality
    from app.ai.provider import get_ai
    ai = get_ai()
    rej = Rejects()
    plog = logging.getLogger("app.ai.provider")
    plog.setLevel(logging.WARNING)
    plog.propagate = False   # the reasons go to the report, not to the console
    plog.addHandler(rej)
    OUT.mkdir(parents=True, exist_ok=True)
    bad = 0
    for lang in langs:
        print(f"\n=== {lang} ===", flush=True)
        for name, schema, build, opt in cases(lang):
            if opt.get("photo") and photo is None:
                print(f"  {name:14} skipped (pass --photo)")
                continue
            system, user = build()
            rej.items.clear()
            token = quality.fallback_used.set(False)
            try:
                out = await ai.complete_json(system, user, schema, fast=opt.get("fast", False), max_tokens=1000,
                                             image=photo if opt.get("photo") else None)
                payload = out.model_dump() if hasattr(out, "model_dump") else out
                fell = quality.fallback_used.get()
                status = "fallback" if fell else "retried" if any("quality reject" in r for r in rej.items) else "ok"
                notes = script_report(payload, lang)
                (OUT / f"{lang}-{name.replace(' ', '_')}.json").write_text(
                    json.dumps({"status": status, "notes": notes, "rejects": rej.items, "answer": payload}, ensure_ascii=False, indent=1),
                    encoding="utf-8")
            except Exception as e:   # noqa: BLE001 - one failing sample is reported, the rest still run
                status, notes = "error", [f"{type(e).__name__}: {str(e)[:120]}"]
            finally:
                quality.fallback_used.reset(token)
            problems = [n for n in notes if not n.startswith(("script ", "own letters"))]
            bad += status in ("fallback", "error") or bool(problems)
            print(f"  {name:14} {status:8} {'; '.join(notes)}" + (f"\n{'':26}rejected first: {rej.items[0]}" if status == "retried" else ""),
                  flush=True)
    print(f"\n{'all samples passed' if not bad else f'{bad} sample(s) need a look'}; answers in {OUT}")
    return 1 if bad else 0


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--langs", default="es,pt,tr,hi")
    ap.add_argument("--photo", default="", help="a photo for the aura and coffee samples")
    a = ap.parse_args()
    if os.environ.get("AI_PROVIDER", "").strip().lower() != "groq" or not os.environ.get("GROQ_API_KEY", "").strip():
        print("Set AI_PROVIDER=groq and GROQ_API_KEY in this terminal first (see the docstring). Nothing was called.")
        return 2
    langs = [l for l in a.langs.split(",") if l in INPUT]
    photo = Path(a.photo).read_bytes() if a.photo else None
    logging.basicConfig(level=logging.ERROR)
    return asyncio.run(run(langs, photo))


if __name__ == "__main__":
    sys.exit(main())
