import re
from datetime import datetime, timezone

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core import astro
from app.i18n import normalize
from app.models import Referral, User
from app.security import InitData
from app.services import economy, erasure

guess_lang = normalize   # Telegram language_code -> a supported code, else English (app/i18n.py)


def parse_ref(start_param: str | None) -> int | None:
    """Accepts 'ref_123' (Mini App startapp) or a bare '123' (legacy bot /start links)."""
    if not start_param:
        return None
    raw = start_param[4:] if start_param.startswith("ref_") else start_param
    # ASCII digits only: str.isdigit() also accepts '²' and other digits int() refuses (a 500 on /start)
    if not (0 < len(raw) <= 19 and raw.isascii() and raw.isdigit()):
        return None
    value = int(raw)
    return value if 1 <= value <= 2**63 - 1 else None


async def candle_inviter(session: AsyncSession, start_param: str | None) -> int | None:
    """A new person who came by a Two candles link (startapp=c_<token>) is that candle's inviter's friend: the same
    referral as ref_<id> (paid after their first reading, once, never after a deletion)."""
    from app.api.candles import parse_candle   # the route module owns the link format
    from app.models import CandlePair
    token = parse_candle(start_param)
    if token is None:
        return None
    from sqlalchemy import select
    return await session.scalar(select(CandlePair.inviter_id).where(CandlePair.token == token))


_SOURCE_TAG = re.compile(r"[a-z0-9_-]{1,24}")


def parse_source(start_param: str | None) -> str | None:
    """'src_<tag>' (a campaign link: t.me/<bot>/<app>?startapp=src_tiktok or the bot's ?start=src_tiktok) -> 'tiktok'.
    Lowercase letters, digits, '_' and '-', at most 24 characters; anything else is no source."""
    if not start_param or not start_param.startswith("src_"):
        return None
    tag = start_param[4:].lower()
    return tag if _SOURCE_TAG.fullmatch(tag) else None


async def apply_referral(session: AsyncSession, invitee: User, inviter_id: int | None) -> bool:
    if not inviter_id or inviter_id == invitee.telegram_id or invitee.referred_by:
        return False
    if await erasure.was_deleted(session, invitee.telegram_id):   # deleted their data and came back: not a new friend,
        return False                                              # else /delete_me + the same link pays the inviter again
    inviter = await session.get(User, inviter_id)
    if inviter is None:
        return False
    invitee.referred_by = inviter_id
    session.add(Referral(invitee_id=invitee.telegram_id, inviter_id=inviter_id))
    await session.flush()   # paid later, when the friend finishes a first reading (economy.pay_referral)
    return True


async def get_or_create(session: AsyncSession, tg_user: dict) -> tuple[User, bool]:
    uid = int(tg_user["id"])
    user = await session.get(User, uid)
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    if user is None:
        user = User(telegram_id=uid, lang=guess_lang(tg_user.get("language_code")), astro_coins=0,
                    streak=0, last_seen_at=now)
        session.add(user)
        await session.flush()
        if not await erasure.was_deleted(session, uid):   # someone who deleted their data and came back gets no second welcome gift
            await economy.credit(session, uid, economy.WELCOME_BONUS, "welcome")
        is_new = True
    else:
        is_new = False
        user.last_seen_at = now
    user.username = tg_user.get("username") or user.username
    user.first_name = tg_user.get("first_name") or user.first_name
    user.photo_url = tg_user.get("photo_url") or user.photo_url
    user.is_premium = bool(tg_user.get("is_premium", False))
    return user, is_new


async def upsert_user(session: AsyncSession, init: InitData, with_referral: bool = True):
    try:
        user, is_new = await get_or_create(session, init.user)
    except IntegrityError:   # the same new person's first requests at once: another one created the row (and the gift)
        await session.rollback()
        user, is_new = await get_or_create(session, init.user)
    referred = False
    if is_new and with_referral:
        candle = await candle_inviter(session, init.start_param)
        referred = await apply_referral(session, user, parse_ref(init.start_param) or candle)
        user.source = parse_source(init.start_param) or ("candle" if candle else "ref" if referred else None)
    await session.flush()
    await session.refresh(user)
    return user, {"is_new": is_new, "referral_applied": referred}


def serialize_profile(user: User) -> dict:
    s = get_settings()
    sign = astro.zodiac_sign(user.birth_date) if user.birth_date else None
    return {
        "telegram_id": user.telegram_id,
        "username": user.username,
        "first_name": user.first_name,
        "photo_url": user.photo_url,
        "lang": user.lang,
        "lang_chosen": bool(user.lang_chosen),
        "timezone": user.tz,
        "birth_date": user.birth_date.isoformat() if user.birth_date else None,
        "birth_time": user.birth_time.strftime("%H:%M") if user.birth_time else None,
        "birth_city": user.birth_city,
        "sign": sign and {"id": sign, "name": astro.SIGN_NAMES[sign][user.lang],
                          "emoji": astro.SIGN_EMOJI[sign], "element": astro.SIGN_ELEMENT[sign]},
        "life_path": astro.life_path_number(user.birth_date) if user.birth_date else None,
        "coins": user.astro_coins,
        "streak": economy.effective_streak(user),
        "daily_reward_available": economy.daily_available(user),
        "needs_onboarding": user.birth_date is None,
        "referral_link": f"https://t.me/{s.bot_username}/{s.mini_app_short_name}?startapp=ref_{user.telegram_id}",
    }


async def profile_payload(session: AsyncSession, user: User) -> dict:
    """The one user shape the Mini App receives (verify, GET and PATCH profile): the stored profile plus the
    streak as it should be shown today (weekly freeze included) and whether the daily gift is available."""
    return {**serialize_profile(user), **await economy.streak_state(session, user)}
