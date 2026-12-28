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
from app.models import NewYearWish, User
from app.services import content, economy

log = logging.getLogger(__name__)
HEADER = {"ka": "🌅 შენი დილის ჰოროსკოპი", "ru": "🌅 Твой утренний гороскоп", "en": "🌅 Your morning horoscope"}
# 1 January: people who sealed a New Year wish (app/api/newyear.py) hear that Medea has opened it
WISH_OPENED = {"ka": "🎄 მედეამ შენი საახალწლო სურვილი გახსნა. შემოდი ოთახში და წაიკითხე, რა გიპასუხა.",
               "ru": "🎄 Медея открыла твоё новогоднее желание. Загляни в комнату и прочти её ответ.",
               "en": "🎄 Medea has opened your New Year wish. Come to the room and read her answer."}


async def warm_cache(session, pairs, day) -> None:
    """Pre-generates today's horoscope and energy for each (sign, language) that someone actually has, so the first
    person to open the app in the morning doesn't wait for the AI. Only the pairs in use: 12 signs x 3 languages x 2
    texts would be 72 AI calls every morning, most of a free daily AI quota, for signs nobody reads."""
    for sign, lang in sorted(pairs):
        for job in (content.get_horoscope(session, sign, "day", lang, day), content.get_daily_energy(session, sign, lang, day)):
            try:
                await job
            except Exception:
                log.warning("warm-up failed for %s/%s", sign, lang, exc_info=True)


async def _pairs_in_use(session) -> set[tuple[str, str]]:
    """(sign, language) of everyone with a birth date: the texts the morning message and the app will ask for."""
    rows = (await session.execute(select(User.lang, User.birth_date).where(User.birth_date.is_not(None),
                                                                           User.is_blocked.is_(False)))).all()
    return {(astro.zodiac_sign(b), l if l in LANGUAGES else DEFAULT_LANG) for l, b in rows}


async def send_morning_horoscopes(bot: Bot) -> None:
    day = economy.today_utc()
    async with SessionLocal() as session:
        await warm_cache(session, await _pairs_in_use(session), day)
        users = (await session.execute(select(User.telegram_id, User.lang, User.birth_date)
                                       .where(User.birth_date.is_not(None), User.is_blocked.is_(False),
                                              User.push_blocked.is_(False)))).all()
        wished: set[int] = set()
        if day.month == 1 and day.day == 1:
            wished = set((await session.scalars(select(NewYearWish.user_id).where(NewYearWish.year == day.year))).all())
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
            if uid in wished:
                text += f"\n\n{pick(WISH_OPENED, lang)}"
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
