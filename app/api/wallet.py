"""The wallet: what each reading costs today for this person, and the free ways to earn coins (quests, share)."""
import logging

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core import astro
from app.db import get_session
from app.models import User
from app.security import current_user
from app.services import economy

log = logging.getLogger(__name__)
router = APIRouter(tags=["wallet"])


def channel_url() -> str | None:
    ch = get_settings().quest_channel.strip()
    return f"https://t.me/{ch.lstrip('@')}" if ch else None


def profile_complete(user: User) -> bool:
    return bool(user.birth_date and user.birth_time and user.birth_city)


async def wallet(session: AsyncSession, user: User) -> dict:
    uid, today = user.telegram_id, economy.today_utc()
    owned = {f"horoscope_{p}": await economy.owns(session, uid, "horoscope", p, economy.period_start(p, today))
             for p in ("week", "month")}
    owned["numerology"] = bool(user.birth_date) and await economy.owns(
        session, uid, "numerology", str(astro.life_path_number(user.birth_date)))
    owned["kundli"] = bool(user.birth_date) and await economy.owns(session, uid, "kundli", economy.birth_key(user))
    quests = [{"id": "profile", "reward": economy.QUESTS["profile"], "done": await economy.claimed_once(session, uid, "quest_profile"),
               "ready": profile_complete(user)}]
    if channel_url():
        quests.append({"id": "channel", "reward": economy.QUESTS["channel"], "url": channel_url(),
                       "done": await economy.claimed_once(session, uid, "quest_channel")})
    s = get_settings()
    return {
        "balance": await economy.balance_of(session, uid),
        "charging": economy.charging_on(),
        "prices": economy.PRICES, "free_daily": economy.FREE_DAILY, "always_free": list(economy.ALWAYS_FREE),
        "free_left": await economy.free_left(session, uid),
        "owned": owned,
        "soon": economy.COMING_SOON,
        "stars": {"enabled": s.stars_enabled, "packs": [{"id": k, **v} for k, v in economy.PACKS.items()] if s.stars_enabled else []},
        "earn": {
            "chest": {"available": economy.daily_available(user), "min": economy.CHEST_MIN, "max": economy.CHEST_MAX,
                      "streak_rewards": economy.STREAK_REWARDS},
            "invite": {"reward": (rr := economy.referral_rewards())["inviter"], "friend_reward": rr["new"], "boosted": rr["boosted"],
                       "link": f"https://t.me/{s.bot_username}/{s.mini_app_short_name}?startapp=ref_{uid}"},
            "quests": quests,
            "share": {"reward": economy.SHARE_REWARD,
                      "available": await economy.counter_value(session, uid, "earn:share") == 0},
        },
    }


@router.get("/api/user/wallet")
async def get_wallet(user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    return await wallet(session, user)


@router.post("/api/quests/{quest}/claim")
async def claim_quest(quest: str, request: Request, user: User = Depends(current_user),
                      session: AsyncSession = Depends(get_session)):
    uid = user.telegram_id
    if quest == "profile":
        if not profile_complete(user):
            raise HTTPException(status.HTTP_409_CONFLICT, {"code": "not_ready", "message": "Fill in the birth date, time and city first."})
    elif quest == "channel" and channel_url():
        bot = getattr(request.app.state, "bot", None)
        if bot is None:
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, {"code": "unavailable"})
        try:
            member = await bot.get_chat_member(chat_id=get_settings().quest_channel.strip(), user_id=uid)
        except Exception:
            log.warning("channel quest: membership check failed")
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, {"code": "unavailable"})
        if getattr(member, "status", "") not in ("member", "administrator", "creator", "restricted"):
            raise HTTPException(status.HTTP_409_CONFLICT, {"code": "not_ready", "message": "Join the channel first."})
    else:
        raise HTTPException(status.HTTP_404_NOT_FOUND, {"code": "no_such_quest"})
    paid = await economy.claim_once(session, uid, f"quest_{quest}", economy.QUESTS[quest], f"quest_{quest}")
    await session.commit()
    return {"ok": paid, "already": not paid, "reward": {"coins_earned": economy.QUESTS[quest] if paid else 0,
                                                       "balance": await economy.balance_of(session, uid)}}
