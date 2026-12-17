"""Medea's letters (room object: the white owl; knowledge/claude/ROOM_OBJECTS.md). The owl brings one letter a week.

GET /api/letters   this week's letter (AI phrased, shared cache: one text per week x sun sign x language; without a
                   birth date one letter for everyone), the week's sky events (app/core/sky_events.py: the code finds
                   them, the AI only explains them), and the reader's invite link to send a letter on to a friend
                   (the usual referral, ref_<id>).
Free (no coins), the usual AI rate limits. For entertainment and reflection only.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai import prompts as P
from app.ai.provider import get_ai
from app.api.limits import ai_rate_limit
from app.astro_kb import load
from app.config import get_settings
from app.core import astro, sky_events
from app.db import get_session
from app.models import User
from app.security import current_user
from app.services import economy
from app.services.content import cached_ai

router = APIRouter(prefix="/api/letters", tags=["letters"])
GLYPH = {"sun": "☉", "moon": "☽", "mercury": "☿", "venus": "♀", "mars": "♂", "jupiter": "♃", "saturn": "♄"}
MOON_ICON = {"new_moon": "🌑", "first_quarter": "🌓", "full_moon": "🌕", "last_quarter": "🌗"}
WORDS = {"retro": {"en": "turns retrograde", "ka": "რეტროგრადული ხდება", "ru": "становится ретроградным"},
         "direct": {"en": "turns direct", "ka": "პირდაპირ სვლას იწყებს", "ru": "переходит в прямое движение"}}


def _planet(pid: str, lang: str) -> str:
    p = load("planets")[pid]
    return (p.get(lang) or p["en"])["name"]


def label(e: dict, lang: str) -> dict:
    """An event with its icon and a short line in the reader's language (and in English for the AI)."""
    def line(lg: str) -> str:
        if e["kind"] == "moon":
            return astro.MOON_PHASE_NAMES[e["code"]].get(lg) or astro.MOON_PHASE_NAMES[e["code"]]["en"]
        if e["kind"] == "ingress":
            return f"{_planet(e['planet'], lg)} → {astro.SIGN_NAMES[e['sign']].get(lg) or e['sign']} {astro.SIGN_EMOJI[e['sign']]}"
        return f"{_planet(e['planet'], lg)} {WORDS[e['kind']].get(lg) or WORDS[e['kind']]['en']}"
    icon = MOON_ICON[e["code"]] if e["kind"] == "moon" else GLYPH[e["planet"]]
    return {**e, "icon": icon, "text": line(lang), "en": line("en")}


@router.get("", dependencies=[Depends(ai_rate_limit)])
async def letter(user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    lang = user.lang if user.lang in ("ka", "en", "ru") else "en"
    week = sky_events.week_start(economy.today_utc())
    evs = [label(e, lang) for e in sky_events.events(week)]
    sign = astro.zodiac_sign(user.birth_date) if user.birth_date else None

    async def gen():
        system, prompt = P.letter_prompt(lang, sign, week.isoformat(), [f"{e['date']}: {e['en']}" for e in evs])
        return (await get_ai().complete_json(system, prompt, P.LetterAI, max_tokens=900)).model_dump()

    text, _ = await cached_ai(session, "letter", f"{week.isoformat()}:{sign or 'all'}:{lang}", gen)
    s = get_settings()
    return {"week": week.isoformat(), "sign": sign and {"id": sign, "name": astro.SIGN_NAMES[sign][lang], "emoji": astro.SIGN_EMOJI[sign]},
            "events": [{k: e[k] for k in ("date", "kind", "icon", "text")} for e in evs], "letter": text,
            "invite": f"https://t.me/{s.bot_username}/{s.mini_app_short_name}?startapp=ref_{user.telegram_id}"}
