"""Morning horoscope push (legacy send_daily_horoscopes, ported).

Changes: it reuses the shared horoscope cache (36 AI calls at most, not one
per user), sends a short teaser with an "open app" button instead of a wall
of Markdown, and no longer gives free coins to every user just for receiving
a message.
"""
import asyncio
import html
import logging

from aiogram import Bot
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy import select

from app.bot.delivery import send_safely, set_push_blocked
from app.bot.handlers import open_app_kb
from app.config import get_settings
from app.core import astro
from app.db import SessionLocal
from app.i18n import DEFAULT_LANG, LANGUAGES, pick
from app.locales import add_rows
from app.models import User
from app.services import content, economy

log = logging.getLogger(__name__)
HEADER = add_rows({"ka": "🌅 შენი დილის ჰოროსკოპი", "ru": "🌅 Твой утренний гороскоп", "en": "🌅 Your morning horoscope"}, "bot.HEADER")


async def warm_cache(session, langs: set[str], day) -> None:
    """Pre-generates today's horoscope and energy for every sign in every language in use, so the
    first person to open the app in the morning doesn't wait for the AI."""
    for lang in sorted(langs):
        for sign in astro.SIGNS:
            for job in (content.get_horoscope(session, sign, "day", lang, day), content.get_daily_energy(session, sign, lang, day)):
                try:
                    await job
                except Exception:
                    log.warning("warm-up failed for %s/%s", sign, lang, exc_info=True)


async def send_morning_horoscopes(bot: Bot) -> None:
    day = economy.today_utc()
    async with SessionLocal() as session:
        langs = set((await session.scalars(select(User.lang).distinct())).all()) or {DEFAULT_LANG}
        await warm_cache(session, {l for l in langs if l in LANGUAGES}, day)
        users = (await session.execute(select(User.telegram_id, User.lang, User.birth_date)
                                       .where(User.birth_date.is_not(None), User.is_blocked.is_(False),
                                              User.push_blocked.is_(False)))).all()
        sent, gone = 0, []
        for uid, lang, bdate in users:
            sign = astro.zodiac_sign(bdate)
            try:
                h, _ = await content.get_horoscope(session, sign, "day", lang, day)
            except Exception:
                log.exception("horoscope generation failed for %s/%s", sign, lang)
                continue
            text = (f"<b>{pick(HEADER, lang)}</b>\n"
                    f"{astro.SIGN_EMOJI[sign]} <b>{html.escape(astro.SIGN_NAMES[sign][lang])}</b>\n\n"
                    f"<i>{html.escape(h['title'])}</i>\n{html.escape(h['summary'])}")
            outcome = await send_safely(bot, uid, text, reply_markup=open_app_kb(lang))
            sent += outcome == "sent"
            if outcome == "blocked":   # blocked the bot: not tried again until they write to it
                gone.append(uid)
            await asyncio.sleep(0.05)
    await set_push_blocked(gone, True)
    log.info("morning push: %s sent, %s blocked the bot", sent, len(gone))


def start_scheduler(bot: Bot) -> AsyncIOScheduler | None:
    s = get_settings()
    if s.morning_push_mode != "internal":
        return None
    sched = AsyncIOScheduler(timezone=s.scheduler_timezone)
    sched.add_job(send_morning_horoscopes, "cron", hour=s.morning_push_hour, minute=0, args=[bot],
                  id="morning_push", coalesce=True, misfire_grace_time=3600)
    sched.start()
    return sched
