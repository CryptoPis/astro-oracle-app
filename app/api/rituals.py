"""The Book of rituals (room object: hanging herbs and jars; knowledge/claude/ROOM_OBJECTS.md).

GET /api/rituals   today's moon phase and its ritual (a candle colour, a herb, a crystal, three steps), the day's planet
                   (colour, stone, plant, from correspondences.json), and the book: herbs, crystals, candle colours.
Hand-written (app/astro_kb/rituals.json), no AI, free. Symbolic only: herbs for scent, a candle or a sachet, never to
drink, eat or use as medicine.
"""
from fastapi import APIRouter, Depends

from app.astro_kb import load
from app.core import astro
from app.models import User
from app.security import current_user
from app.services import economy

router = APIRouter(prefix="/api/rituals", tags=["rituals"])
LANGS = ("ka", "en", "ru")


def _lang(user: User) -> str:
    return user.lang if user.lang in LANGS else "en"


def _item(kind: str, key: str, lang: str) -> dict:
    it = load("rituals")[kind][key]
    out = {"id": key, **(it.get(lang) or it["en"])}
    for extra in ("emoji", "color"):
        if extra in it:
            out[extra] = it[extra]
    return out


def _planet_of(day) -> tuple[str, dict]:
    wd = day.weekday()
    pid, p = next((k, v) for k, v in load("correspondences").items() if v["weekday"] == wd)
    return pid, p


@router.get("")
async def book(user: User = Depends(current_user)):
    lang, kb = _lang(user), load("rituals")
    moon = astro.moon_phase(lang)
    ph = kb["phases"][moon["code"]]
    pid, p = _planet_of(economy.today_utc())
    lore = load("moon")[moon["code"]]
    return {
        "moon": {**moon, "lore": (lore.get(lang) or lore["en"])["lore"]},
        "ritual": {"phase": moon["code"], **(ph.get(lang) or ph["en"]),
                   "candle": _item("candles", ph["candle"], lang), "herb": _item("herbs", ph["herb"], lang),
                   "crystal": _item("crystals", ph["crystal"], lang)},
        "day": {"planet": pid, "color": p["color"], "color_name": (p.get(lang) or p["en"])["color_name"],
                "stone": (p["stones"].get(lang) or p["stones"]["en"])[0], "plant": (p["plants"].get(lang) or p["plants"]["en"])[0],
                "tip": (p.get(lang) or p["en"])["tip"]},
        "herbs": [_item("herbs", k, lang) for k in kb["herbs"]],
        "crystals": [_item("crystals", k, lang) for k in kb["crystals"]],
        "candles": [_item("candles", k, lang) for k in kb["candles"]],
        "note": kb["note"].get(lang) or kb["note"]["en"],
    }
