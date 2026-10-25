"""Numerology and the magic sphere."""

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai import prompts as P
from app.ai.provider import get_ai
from app.core import astro
from app.core import sphere as sphere_core
from app.api.limits import ai_rate_limit
from app.db import get_session
from app.models import Reading, User
from app.security import current_user
from app.services import economy
from app.services.content import cached_ai

router = APIRouter(prefix="/api", tags=["practices"])


@router.get("/numerology", dependencies=[Depends(ai_rate_limit)])
async def numerology(user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    if not user.birth_date:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, {"code": "needs_birth_date"})
    lp = astro.life_path_number(user.birth_date)
    year = economy.today_utc().year
    py = astro.personal_year_number(user.birth_date, year)
    lang = user.lang

    async def gen_lp():
        system, prompt = P.numerology_prompt(lang, lp)
        return (await get_ai().complete_json(system, prompt, P.NumerologyAI, max_tokens=900)).model_dump()

    async def gen_py():
        system, prompt = P.personal_year_prompt(lang, py, year)
        return (await get_ai().complete_json(system, prompt, P.PersonalYearAI, fast=True, max_tokens=400)).model_dump()

    # Shared by everyone with the same number and language: 12 numbers x 3 languages in total.
    # Paid once per life path number; re-opening it (any year, any language) is free.
    owned = await economy.owns(session, user.telegram_id, "numerology", str(lp))
    async with economy.bill(session, user.telegram_id, "numerology", owned=owned) as b:
        reading, _ = await cached_ai(session, "numerology", f"lp:{lp}:{lang}", gen_lp)
        year_reading, _ = await cached_ai(session, "pyear", f"py:{py}:{year}:{lang}", gen_py)
        b.ok()
    if not owned:
        session.add(Reading(user_id=user.telegram_id, kind="numerology", variant=str(lp), day=economy.today_utc(),
                            payload={"personal_year": py, "year": year}))
    await session.commit()
    return {"life_path": lp, "is_master": lp in (11, 22, 33), "personal_year": py, "year": year,
            "reading": reading, "year_reading": year_reading, "charge": b.receipt}




class SphereRequest(BaseModel):
    question: str | None = Field(None, max_length=200)


@router.post("/sphere", dependencies=[Depends(ai_rate_limit)])
async def sphere(body: SphereRequest, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    if not await economy.bump_counter(session, user.telegram_id, "use:sphere", 50):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, {"code": "daily_quota"})
    async with economy.bill(session, user.telegram_id, "sphere") as b:   # one free a day, then a price
        result = sphere_core.ask(user.lang, body.question)   # hand-written answer + topic advice, no AI call
        b.ok()
    await session.commit()
    return {**result, "question": body.question, "charge": b.receipt}
