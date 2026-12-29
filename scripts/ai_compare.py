"""Groq vs Gemini on the app's real Georgian prompts, side by side (dev tool, read-only: nothing in the app changes).

    PowerShell:
        $env:GROQ_API_KEY   = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR((Read-Host "Groq key" -AsSecureString)))
        $env:GEMINI_API_KEY = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR((Read-Host "Gemini key" -AsSecureString)))
        .\\.venv\\Scripts\\python.exe -m scripts.ai_compare
        Remove-Item Env:GROQ_API_KEY, Env:GEMINI_API_KEY
    bash:  GROQ_API_KEY=... GEMINI_API_KEY=... python -m scripts.ai_compare [--langs ka] [--models a,b,c]

Keys come only from the environment and are never printed or written. A model whose key is missing is skipped.
Six stations (tarot, horoscope, dream, numerology, compatibility, moon ritual) are built with the app's own prompt
builders and sent with the app's options (JSON mode, low reasoning/thinking). Each answer is checked for valid JSON and
by the app's Georgian quality guard; tokens and seconds are measured. Output: dist/ai_compare/report.html (Georgian,
side by side, with the cost of 1000 answers) and dist/ai_compare/summary.json. About 18 requests in all.
"""
import argparse
import asyncio
import html
import json
import os
import sys
import time
from pathlib import Path

from app.ai.provider import extract_json
from app.ai.quality import payload_problems
from scripts.ai_benchmark import CASES

OUT = Path(__file__).resolve().parent.parent / "dist" / "ai_compare"
PICK = ("tarot three", "horoscope day", "dream", "numerology", "compatibility", "moon ritual")
DEFAULT_MODELS = ("openai/gpt-oss-120b", "gemini-3.5-flash-lite", "gemini-3.8-flash")
# USD per 1M tokens (input, output), standard paid tier, read from the providers' pricing pages on 2026-12-29.
# Gemini's output price includes thinking tokens. gemini-3.8-flash doubles to these numbers on 2027-01-01.
PRICES = {"openai/gpt-oss-120b": (0.33, 0.71), "openai/gpt-oss-20b": (0.17, 0.36),
          "gemini-3.5-flash-lite": (0.30, 2.50), "gemini-3.8-flash": (1.50, 7.50), "gemini-3.1-flash-lite": (0.25, 1.50)}
NAMES_KA = {"tarot three": "ტარო, სამი კარტი", "horoscope day": "დღის ჰოროსკოპი", "dream": "სიზმრის ახსნა",
            "numerology": "ნუმეროლოგია", "compatibility": "თავსებადობა", "moon ritual": "მთვარის რიტუალი"}


def is_gemini(model: str) -> bool:
    return model.startswith("gemini")


async def ask_groq(client, model: str, system: str, user: str) -> tuple[str, int, int]:
    kwargs = {"model": model, "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
              "temperature": 0.7, "response_format": {"type": "json_object"}, "max_tokens": 1900}
    if model.startswith("openai/gpt-oss"):
        kwargs["extra_body"] = {"reasoning_effort": "low"}
    for attempt in range(4):
        try:
            r = await client.chat.completions.create(**kwargs)
            u = r.usage
            return r.choices[0].message.content or "", getattr(u, "prompt_tokens", 0), getattr(u, "completion_tokens", 0)
        except Exception as e:
            if "429" in str(e) or "rate" in str(e).lower():
                await asyncio.sleep(15 * (attempt + 1))
                continue
            raise
    raise RuntimeError("Groq rate limited")


async def ask_gemini(provider, model: str, system: str, user: str) -> tuple[str, int, int]:
    from app.ai.provider import AIBusy
    for attempt in range(4):
        try:
            raw = await provider.raw(model, system, user, max_tokens=1100)
            u = provider.last_usage
            return raw, u.get("promptTokenCount", 0), u.get("candidatesTokenCount", 0) + u.get("thoughtsTokenCount", 0)
        except AIBusy:
            provider.cooldown_until = 0
            await asyncio.sleep(15 * (attempt + 1))
    raise RuntimeError("Gemini rate limited")


def cost_per_1000(model: str, tin: float, tout: float) -> float | None:
    if model not in PRICES:
        return None
    pi, po = PRICES[model]
    return round(1000 * (tin * pi + tout * po) / 1_000_000, 2)


def summarize(results: dict) -> dict:
    out = {}
    for model, rows in results.items():
        ok = [r for r in rows if r.get("valid")]
        clean = [r for r in ok if not r["problems"]]
        tin = sum(r["tokens_in"] for r in ok) / len(ok) if ok else 0
        tout = sum(r["tokens_out"] for r in ok) / len(ok) if ok else 0
        out[model] = {"answers": len(rows), "valid": len(ok), "clean": len(clean),
                      "avg_seconds": round(sum(r["seconds"] for r in ok) / len(ok), 1) if ok else None,
                      "avg_tokens_in": round(tin), "avg_tokens_out": round(tout),
                      "usd_per_1000": cost_per_1000(model, tin, tout)}
    return out


def _texts(value) -> list[str]:
    if isinstance(value, str):
        return [value] if value.strip() else []
    if isinstance(value, dict):
        return [t for v in value.values() for t in _texts(v)]
    if isinstance(value, list):
        return [t for v in value for t in _texts(v)]
    return []


def render(results: dict, summary: dict) -> str:
    models = list(results)
    e = html.escape
    head = "".join(f"<th>{e(m)}</th>" for m in models)
    srows = "".join(
        f"<tr><td>{e(m)}</td><td>{s['valid']}/{s['answers']}</td><td>{s['clean']}/{s['answers']}</td>"
        f"<td>{s['avg_seconds'] if s['avg_seconds'] is not None else '-'}</td>"
        f"<td>{'$' + format(s['usd_per_1000'], '.2f') if s['usd_per_1000'] is not None else '-'}</td></tr>"
        for m, s in summary.items())
    cases = []
    for case in [r["case"] for r in results[models[0]]] if models else []:
        cells = []
        for m in models:
            r = next((x for x in results[m] if x["case"] == case), None)
            if r is None:
                cells.append("<td>-</td>")
                continue
            if not r.get("valid"):
                cells.append(f"<td class='bad'>შეცდომა: {e(r.get('error', ''))}</td>")
                continue
            note = ("<div class='bad'>ხარისხის შემოწმებამ დაიწუნა: " + e(", ".join(r["problems"])) + "</div>") if r["problems"] else ""
            body = "".join(f"<p>{e(t)}</p>" for t in _texts(r["answer"]))
            cells.append(f"<td>{note}{body}<div class='meta'>{r['seconds']} წმ · {r['tokens_in']}+{r['tokens_out']} ტოკენი</div></td>")
        cases.append(f"<tr><th>{e(NAMES_KA.get(case, case))}</th>{''.join(cells)}</tr>")
    return f"""<!DOCTYPE html><html lang="ka"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Groq და Gemini: ქართული პასუხები</title><style>
body{{font-family:"Noto Sans Georgian",system-ui,sans-serif;background:#0d0a24;color:#f4ecd8;margin:24px;line-height:1.5}}
h1,h2{{color:#e2bd6a;font-weight:600}} table{{border-collapse:collapse;width:100%;margin:12px 0 32px}}
th,td{{border:1px solid #2b2360;padding:10px;vertical-align:top;text-align:left}} th{{background:#19133d;color:#f0d28e}}
td p{{margin:0 0 8px}} .meta{{color:#8d84b8;font-size:12px;margin-top:6px}} .bad{{color:#ef9a8a}}
</style></head><body><h1>Groq და Gemini: ქართული პასუხები</h1>
<p>ერთი და იგივე 6 სადგურის ქართული მოთხოვნა, აპის საკუთარი ინსტრუქციებით. „სუფთა“ ნიშნავს, რომ ქართულის ხარისხის შემოწმებამ პასუხი მიიღო.
ფასი 1000 პასუხზე გაზომილი ტოკენებით და 29 დეკემბრის ფასებით ითვლება (gemini-3.8-flash 1 იანვრიდან).</p>
<h2>შეჯამება</h2><table><tr><th>მოდელი</th><th>სწორი JSON</th><th>სუფთა ქართული</th><th>საშ. წამი</th><th>1000 პასუხი</th></tr>{srows}</table>
<h2>პასუხები გვერდიგვერდ</h2><table><tr><th>სადგური</th>{head}</tr>{''.join(cases)}</table></body></html>"""


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default=",".join(DEFAULT_MODELS))
    ap.add_argument("--langs", default="ka")
    a = ap.parse_args()
    groq_key, gem_key = os.environ.get("GROQ_API_KEY", "").strip(), os.environ.get("GEMINI_API_KEY", "").strip()
    models = [m for m in a.models.split(",") if m and ((is_gemini(m) and gem_key) or (not is_gemini(m) and groq_key))]
    skipped = [m for m in a.models.split(",") if m and m not in models]
    if skipped:
        print("skipped (no key in this terminal):", ", ".join(skipped))
    if not models:
        sys.exit("Set GROQ_API_KEY and/or GEMINI_API_KEY in this terminal first (see the docstring). Nothing was called.")
    groq = gem = None
    if groq_key:
        from groq import AsyncGroq
        groq = AsyncGroq(api_key=groq_key, timeout=90, max_retries=0)
    if gem_key:
        from app.ai.gemini import GeminiProvider
        gem = GeminiProvider(gem_key, models[0], timeout=90)
    results: dict[str, list] = {m: [] for m in models}
    for lang in a.langs.split(","):
        for name, schema, build in [c for c in CASES[lang] if c[0] in PICK]:
            system, user = build()
            for m in models:
                row = {"lang": lang, "case": name}
                t = time.perf_counter()
                try:
                    raw, tin, tout = await (ask_gemini(gem, m, system, user) if is_gemini(m) else ask_groq(groq, m, system, user))
                    row.update(seconds=round(time.perf_counter() - t, 1), tokens_in=tin, tokens_out=tout)
                    data = schema.model_validate(extract_json(raw)).model_dump()
                    row.update(valid=True, answer=data, problems=payload_problems(data, lang))
                except Exception as e:
                    row.update(valid=False, error=f"{type(e).__name__}: {str(e)[:160]}")
                results[m].append(row)
                print(f"{m:26} {lang} {name:14} valid={row['valid']!s:5} problems={row.get('problems', row.get('error'))}")
                await asyncio.sleep(1)
    summary = summarize(results)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "summary.json").write_text(json.dumps({"summary": summary, "results": results}, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / "report.html").write_text(render(results, summary), encoding="utf-8")
    print("\nmodel                      valid  clean  avg s   $/1000")
    for m, s in summary.items():
        print(f"{m:26} {s['valid']}/{s['answers']}    {s['clean']}/{s['answers']}    {s['avg_seconds']}   {s['usd_per_1000']}")
    print(f"\nreport: {OUT / 'report.html'}")


if __name__ == "__main__":
    asyncio.run(main())
