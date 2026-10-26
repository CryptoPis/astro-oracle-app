"""Slim Telegram bot. All features now live in the Mini App; the bot is the
entry point (/start plus menu button), handles legacy referral links, sends
notifications, and keeps the admin commands."""
import asyncio
import html

from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import ChatMemberUpdated, InlineKeyboardButton, InlineKeyboardMarkup, Message, WebAppInfo
from sqlalchemy import func, select

from app.bot.delivery import send_safely, set_push_blocked
from app.config import get_settings
from app.db import SessionLocal
from app.i18n import pick
from app.models import User
from app.services.users import apply_referral, get_or_create, parse_ref

settings = get_settings()
router = Router()

WELCOME = {
    "ka": "✨ <b>კეთილი იყოს შენი მობრძანება Astro Room-ში!</b>\n\nმისნის ოთახი, სადაც ყოველი საგანი ერთი პრაქტიკაა: ჰოროსკოპი, ტარო, სიზმრების წიგნი, აურის სარკე და 🪐 $AST მონეტები.",
    "ru": "✨ <b>Добро пожаловать в Astro Room!</b>\n\nКомната оракула, где каждый предмет это практика: гороскоп, таро, книга снов, зеркало ауры и монеты 🪐 $AST.",
    "en": "✨ <b>Welcome to Astro Room!</b>\n\nAn oracle's room where every object is a practice: horoscope, tarot, the book of dreams, the aura mirror and 🪐 $AST coins.",
}
OPEN_BTN = {"ka": "🔮 Astro Room-ის გახსნა", "ru": "🔮 Открыть Astro Room", "en": "🔮 Open Astro Room"}


def open_app_kb(lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=pick(OPEN_BTN, lang), web_app=WebAppInfo(url=settings.webapp_url))]])


def is_admin(m: Message) -> bool:
    return m.from_user is not None and m.from_user.id in settings.admin_ids


@router.message(CommandStart())
async def cmd_start(message: Message, command: CommandObject):
    async with SessionLocal() as session:
        user, is_new = await get_or_create(session, message.from_user.model_dump())
        user.push_blocked = False   # writing to the bot means it can message them again
        if is_new:  # legacy links: t.me/astrogm2026bot?start=<inviter_id>
            await apply_referral(session, user, parse_ref(command.args))
        await session.commit()
        lang = user.lang
    await message.answer(pick(WELCOME, lang), reply_markup=open_app_kb(lang))


@router.message(Command("stats"), F.func(is_admin))
async def cmd_stats(message: Message):
    from app.services import report
    async with SessionLocal() as s:
        data = await report.build(s)
    await message.answer(report.format_text(data))


@router.message(Command("send"), F.func(is_admin))
async def cmd_broadcast(message: Message, command: CommandObject, bot: Bot):
    text = (command.args or "").strip()
    if not text:
        return await message.answer("Usage: /send your text")
    async with SessionLocal() as s:
        ids = (await s.scalars(select(User.telegram_id).where(User.is_blocked.is_(False), User.push_blocked.is_(False)))).all()
    ok = fail = 0
    gone: list[int] = []
    status = await message.answer(f"⏳ Sending to {len(ids)}…")
    for uid in ids:
        outcome = await send_safely(bot, uid, html.escape(text))
        ok += outcome == "sent"
        fail += outcome != "sent"
        if outcome == "blocked":
            gone.append(uid)
        await asyncio.sleep(0.05)  # stay under Telegram's ~30 msg/s limit
    await set_push_blocked(gone, True)
    await status.edit_text(f"✅ Sent: <b>{ok}</b>\n❌ Failed/blocked: <b>{fail}</b> (blocked the bot: {len(gone)}, skipped from now on)")


@router.my_chat_member()
async def on_my_chat_member(event: ChatMemberUpdated):
    """The person blocks or unblocks the bot in their private chat: remember it, so pushes skip them."""
    if event.chat.type != "private":
        return
    from app.bot.delivery import set_push_blocked
    await set_push_blocked([event.chat.id], event.new_chat_member.status in ("kicked", "left"))


@router.message(Command("purge_cache"), F.func(is_admin))
async def cmd_purge_cache(message: Message, command: CommandObject):
    """/purge_cache = dry run; /purge_cache apply = delete the shared AI texts that fail the quality guard.
    /purge_cache old = count the texts from before the current cache version; /purge_cache old apply = delete them.
    Replaces the Render Shell (not available on the free plan). User readings are never touched."""
    from app.services.cache_quality import format_old, format_scan, scan_bad_cache, scan_old_versions
    args = (command.args or "").strip().lower().split()
    old, apply = "old" in args, "apply" in args
    async with SessionLocal() as session:
        if old:
            text = format_old(await scan_old_versions(session, apply=apply), applied=apply)
        else:
            text = format_scan(await scan_bad_cache(session, apply=apply), applied=apply)
    await message.answer(html.escape(text))


@router.message(Command("diag"), F.func(is_admin))
async def cmd_diag(message: Message, bot: Bot):
    from app.services.diag import format_report, run_checks
    status = await message.answer("🔎 Checking keys and services…")
    await status.edit_text(format_report(await run_checks(bot), html=True))


def build_bot() -> tuple[Bot, Dispatcher]:
    bot = Bot(token=settings.bot_token, default=DefaultBotProperties(parse_mode="HTML"))
    dp = Dispatcher()
    dp.include_router(router)
    return bot, dp
