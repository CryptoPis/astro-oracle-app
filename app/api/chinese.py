"""The Chinese horoscope station (knowledge/claude/CHINESE_STATION.md, v1: the birth date only).

GET  /api/chinese          my animal, year element, yin/yang, the animal's fixed element, the current Chinese year and
                           my outlook in it, with a short reading (AI phrased, shared cache: one text per animal-year x
                           current year x language)
POST /api/chinese/compat   {partner_birth_date}: both animals, relation, percent (code), a short text (shared cache)
Free (no coins), the usual AI rate limits. For entertainment only.
"""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, field_validator
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai import prompts as P
from app.ai.provider import get_ai
from app.api.limits import ai_rate_limit
from app.astro_kb import load
from app.core import chinese as C
from app.db import get_session
from app.models import User
from app.security import current_user
from app.services import economy
from app.services.content import cached_ai

router = APIRouter(prefix="/api/chinese", tags=["chinese"])


def _need_birth(user: User) -> None:
    if not user.birth_date:
        raise HTTPException(status.HTTP_409_CONFLICT, {"code": "needs_birth_date"})


def _named(f: dict, lang: str) -> dict:
    kb = load("chinese")
    an = kb["animals"][f["animal"]]
    return {**f, "animal_name": an.get(lang) or an["en"], "emoji": an["emoji"],
            "element_name": kb["elements"][f["element"]].get(lang) or kb["elements"][f["element"]]["en"],
            "fixed_element_name": kb["elements"][f["fixed_element"]].get(lang) or kb["elements"][f["fixed_element"]]["en"],
            "yin_yang_name": kb["yin_yang"][f["yin_yang"]].get(lang) or kb["yin_yang"][f["yin_yang"]]["en"]}


@router.get("", dependencies=[Depends(ai_rate_limit)])
async def mine(user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    _need_birth(user)
    me, cur = C.of_date(user.birth_date), C.of_date(economy.today_utc())
    outlook = C.year_outlook(me["animal"], cur["animal"])

    async def gen():
        system, prompt = P.chinese_prompt(user.lang, me, cur, outlook, load("chinese"))
        return (await get_ai().complete_json(system, prompt, P.ChineseAI, max_tokens=900)).model_dump()

    key = f"{me['year'] % 60}:{cur['year']}:{user.lang}"   # the 60-year cycle: animal + element + yin/yang
    reading, _ = await cached_ai(session, "chinese", key, gen)
    out = {"me": _named(me, user.lang), "year": _named(cur, user.lang), "outlook": outlook, "reading": reading}
    # the coming year (the New Year season: 2027's Fire Goat from 6 February): its facts, my outlook in it, a short text
    if (nxt := C.upcoming(economy.today_utc())) is not None:
        n_out = C.year_outlook(me["animal"], nxt["animal"])

        async def gen_next():
            system, prompt = P.chinese_year_prompt(user.lang, me, nxt, n_out, load("chinese"))
            return (await get_ai().complete_json(system, prompt, P.ChineseYearAI, max_tokens=500)).model_dump()

        n_key = f"{me['year'] % 60}:{nxt['year']}:{user.lang}"
        n_reading, _ = await cached_ai(session, "chinese_next", n_key, gen_next)
        out["next"] = {"year": _named(nxt, user.lang), "outlook": n_out, "reading": n_reading}
    return out


class CompatBody(BaseModel):
    partner_birth_date: date

    @field_validator("partner_birth_date")
    @classmethod
    def _sane(cls, v: date):
        if not (date(1900, 2, 1) <= v <= economy.today_utc()):
            raise ValueError("partner_birth_date out of range")
        return v


@router.post("/compat", dependencies=[Depends(ai_rate_limit)])
async def compat(body: CompatBody, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    _need_birth(user)
    me, other = C.of_date(user.birth_date), C.of_date(body.partner_birth_date)
    res = C.compat(me, other)
    a, b = sorted([me, other], key=lambda f: (C.ANIMALS.index(f["animal"]), f["element"]))

    async def gen():
        system, prompt = P.chinese_compat_prompt(user.lang, a, b, res, load("chinese"))
        return (await get_ai().complete_json(system, prompt, P.ChineseCompatAI, max_tokens=700)).model_dump()

    key = f"{a['animal']}-{a['element']}:{b['animal']}-{b['element']}:{user.lang}"
    reading, _ = await cached_ai(session, "chinese_compat", key, gen)
    return {"me": _named(me, user.lang), "partner": _named(other, user.lang), **res, "reading": reading}
