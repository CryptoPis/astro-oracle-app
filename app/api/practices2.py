"""Moon ritual, compatibility, AI astrologer, aura and coffee photo readings."""
import io
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai import prompts as P
from app.ai import stats as ai_stats
from app.ai.provider import AIError, get_ai
from app.api.common import quota_exceeded, sign_info
from app.core import astro
from app.api.limits import ai_rate_limit
from app.db import get_session
from app.models import Reading, User
from app.security import current_user
from app.services import economy
from app.services.content import cached_ai

router = APIRouter(prefix="/api", tags=["practices"])


def _need_birth(user: User) -> None:
    if not user.birth_date:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, {"code": "needs_birth_date"})


# ───────────────────────── Moon ritual ─────────────────────────
@router.get("/moon/ritual", dependencies=[Depends(ai_rate_limit)])
async def moon_ritual(user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    day = economy.today_utc()
    moon_en, moon = astro.moon_phase("en"), astro.moon_phase(user.lang)

    async def gen():
        system, prompt = P.moon_ritual_prompt(user.lang, moon_en["name"], moon_en["illumination"], day.isoformat(), moon_en["code"])
        return (await get_ai().complete_json(system, prompt, P.MoonRitualAI, max_tokens=700)).model_dump()

    async with economy.bill(session, user.telegram_id, "moon") as b:   # always free
        ritual, _ = await cached_ai(session, "moon", f"{moon['code']}:{day.isoformat()}:{user.lang}", gen)
        b.ok()
    await session.commit()
    return {"moon": moon, "ritual": ritual, "charge": b.receipt}


# ───────────────────────── Compatibility ─────────────────────────
_ELEMENT_BASE = {frozenset(["fire"]): 84, frozenset(["earth"]): 82, frozenset(["air"]): 83, frozenset(["water"]): 86,
                 frozenset(["fire", "air"]): 80, frozenset(["earth", "water"]): 81,
                 frozenset(["fire", "earth"]): 58, frozenset(["air", "water"]): 60,
                 frozenset(["fire", "water"]): 54, frozenset(["air", "earth"]): 56}
_ASPECT = {0: 2, 1: -4, 2: 6, 3: -8, 4: 9, 5: -5, 6: 3}  # distance in signs -> bonus (trine best, square hardest)


def compat_percent(a: str, b: str) -> int:
    base = _ELEMENT_BASE[frozenset([astro.SIGN_ELEMENT[a], astro.SIGN_ELEMENT[b]])]
    d = abs(astro.SIGNS.index(a) - astro.SIGNS.index(b)) % 12
    return max(35, min(97, base + _ASPECT[min(d, 12 - d)]))


class CompatRequest(BaseModel):
    partner_birth_date: date
    partner_name: str | None = Field(None, max_length=40)

    @field_validator("partner_birth_date")
    @classmethod
    def _sane(cls, v: date):
        if not (date(1900, 1, 1) <= v <= economy.today_utc()):
            raise ValueError("partner_birth_date out of range")
        return v


@router.post("/compatibility", dependencies=[Depends(ai_rate_limit)])
async def compatibility(body: CompatRequest, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    _need_birth(user)
    me, other = astro.zodiac_sign(user.birth_date), astro.zodiac_sign(body.partner_birth_date)
    a, b = sorted([me, other], key=astro.SIGNS.index)
    percent = compat_percent(a, b)

    async def gen():
        system, prompt = P.compat_prompt(user.lang, a, b, percent)
        return (await get_ai().complete_json(system, prompt, P.CompatAI, max_tokens=900)).model_dump()

    # Paid once per partner (their birth date); asking about the same partner again is free.
    partner = f"p:{body.partner_birth_date.isoformat()}"
    owned = await economy.owns(session, user.telegram_id, "compat", partner)
    async with economy.bill(session, user.telegram_id, "compat", owned=owned) as bill:
        reading, _ = await cached_ai(session, "compat", f"{a}:{b}:{user.lang}", gen)  # 78 pairs x 3 languages at most
        bill.ok()
    name = (body.partner_name or "").strip() or None
    if not owned:
        session.add(Reading(user_id=user.telegram_id, kind="compat", variant=partner, day=economy.today_utc(),
                            question=name, payload={"percent": percent, "pair": f"{me}-{other}", **reading}))
    await session.commit()
    return {"you": sign_info(me, user.lang), "partner": {**sign_info(other, user.lang), "name": name},
            "percent": percent, "reading": reading, "charge": bill.receipt}


# ───────────────────────── AI astrologer ─────────────────────────
class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    text: str = Field(max_length=1500)


class AdvisorRequest(BaseModel):
    message: str = Field(min_length=2, max_length=600)
    history: list[ChatTurn] = Field(default_factory=list, max_length=8)


@router.post("/advisor", dependencies=[Depends(ai_rate_limit)])
async def advisor(body: AdvisorRequest, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    uid = user.telegram_id
    async with economy.bill(session, uid, "advisor") as b:   # one free question a day, then a price
        if not await economy.consume_ai_quota(session, uid, "advisor"):
            raise quota_exceeded("advisor")
        await session.commit()
        ai = await _advise(session, user, body)
        b.ok()
    left = economy.AI_DAILY_CAPS["advisor"] - await economy.counter_value(session, uid, "ai:advisor")
    await session.commit()
    return {**ai.model_dump(), "messages_left": left, "charge": b.receipt}


async def _advise(session: AsyncSession, user: User, body: AdvisorRequest):
    uid = user.telegram_id
    moon = astro.moon_phase("en")
    if user.birth_date:
        sign = astro.zodiac_sign(user.birth_date)
        profile = (f"sun sign {sign} ({astro.SIGN_ELEMENT[sign]}), born {user.birth_date.isoformat()}"
                   f"{', ' + P.clean_user_text(user.birth_city, 128) if user.birth_city else ''}, life path {astro.life_path_number(user.birth_date)}")
    else:
        profile = "birth date unknown"
    profile += f"; today {economy.today_utc().isoformat()}, moon: {moon['name']}"
    system, prompt = P.advisor_prompt(user.lang, profile, [t.model_dump() for t in body.history[-8:]], body.message.strip())
    try:
        ai = await get_ai().complete_json(system, prompt, P.AdvisorAI, max_tokens=700)
    except AIError:
        await economy.release_counter(session, uid, "ai:advisor")
        await session.commit()
        raise
    return ai


# ───────────────────────── Photo readings ─────────────────────────
MAX_UPLOAD = 8 * 1024 * 1024
MAX_PIXELS = 40_000_000   # ~ a 7000x5700 photo; phone cameras stay well below
VISION = {"aura": (P.aura_prompt, P.AuraAI), "coffee": (P.coffee_prompt, P.CoffeeAI)}


def prepare_image(raw: bytes) -> bytes:
    """Validates the upload and re-encodes it as a ≤1024px JPEG (strips EXIF/location data)."""
    from PIL import Image, ImageOps, UnidentifiedImageError
    try:
        im = Image.open(io.BytesIO(raw))
        if im.width * im.height > MAX_PIXELS or min(im.size) < 8:   # checked before any decoding: no decompression bombs
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, {"code": "bad_photo", "message": "Image size is not supported."})
        im.verify()
        im = ImageOps.exif_transpose(Image.open(io.BytesIO(raw))).convert("RGB")
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, {"code": "bad_photo", "message": "Not an image."}) from e
    im.thumbnail((1024, 1024))
    out = io.BytesIO()
    im.save(out, "JPEG", quality=85)
    return out.getvalue()


@router.post("/vision/{kind}", dependencies=[Depends(ai_rate_limit)])
async def vision(kind: Literal["aura", "coffee"], file: UploadFile = File(...), source: str = Form(""), liveness: str = Form(""),
                 user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    if kind == "aura":   # the aura selfie is the live camera only (a marker the client sets; a deterrent, the face check below stays strict)
        if source != "live":
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, {"code": "bad_source", "message": "The aura reading needs a live camera photo."})
        if liveness == "unavailable":   # the on-device head-turn check could not load: counted for the admin /stats (counts only)
            ai_stats.count("liveness_unavailable")
        elif liveness == "ok":
            ai_stats.count("liveness_ok")
    raw = await file.read(MAX_UPLOAD + 1)
    if len(raw) > MAX_UPLOAD:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, {"code": "too_large", "message": "Photo is larger than 8 MB."})
    image = prepare_image(raw)
    uid = user.telegram_id
    async with economy.bill(session, uid, kind) as b:   # a refused photo or an AI error costs nothing
        if not await economy.consume_ai_quota(session, uid, "vision"):
            raise quota_exceeded(kind)
        await session.commit()
        prompt_fn, schema = VISION[kind]
        system, prompt = prompt_fn(user.lang)
        try:
            ai = await get_ai().complete_json(system, prompt, schema, max_tokens=900, image=image)
        except AIError:
            await economy.release_counter(session, uid, "ai:vision")
            await session.commit()
            raise
        if not P.photo_accepted(kind, ai):
            await economy.release_counter(session, uid, "ai:vision")
            await session.commit()
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, {"code": "bad_photo", "message": "Photo does not fit this reading."})
        b.ok()
    payload = ai.model_dump(exclude={"image_ok", "subject"})
    session.add(Reading(user_id=uid, kind=kind, variant=None, day=economy.today_utc(), payload=payload))  # the photo itself is not stored
    await session.commit()
    return {"kind": kind, "reading": payload, "charge": b.receipt}
