"""Slim Telegram bot. All features now live in the Mini App; the bot is the
entry point (/start plus menu button), handles legacy referral links, sends
notifications, and keeps the admin commands."""
import asyncio
import html

from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import CallbackQuery, ChatMemberUpdated, InlineKeyboardButton, InlineKeyboardMarkup, Message, WebAppInfo
from sqlalchemy import func, select

from app.bot.delivery import send_safely, set_push_blocked
from app.config import get_settings
from app.db import SessionLocal
from app.i18n import normalize, pick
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


# ───────── privacy, terms, deleting one's data ─────────
LEGAL_OPEN = {"en": "Open", "ka": "გახსნა", "ru": "Открыть"}
LEGAL_SOON = {
    "privacy": {"en": "The privacy policy is being prepared and will be published here before launch.",
                "ka": "კონფიდენციალურობის პოლიტიკა მზადდება და გაშვებამდე აქვე გამოქვეყნდება.",
                "ru": "Политика конфиденциальности готовится и будет опубликована здесь до запуска."},
    "terms": {"en": "The terms of use are being prepared and will be published here before launch.",
              "ka": "გამოყენების პირობები მზადდება და გაშვებამდე აქვე გამოქვეყნდება.",
              "ru": "Условия использования готовятся и будут опубликованы здесь до запуска."},
}
LEGAL_TITLE = {
    "privacy": {"en": "Privacy policy", "ka": "კონფიდენციალურობის პოლიტიკა", "ru": "Политика конфиденциальности"},
    "terms": {"en": "Terms of use", "ka": "გამოყენების პირობები", "ru": "Условия использования"},
}
DELETE_ASK = {
    "en": "This permanently deletes your profile, birth details, readings and dream journal from Astro Room. Your coins are lost "
          "and cannot be restored. Only anonymous coin and payment records are kept for accounting.\n\nDelete everything?",
    "ka": "ეს სამუდამოდ წაშლის შენს პროფილს, დაბადების მონაცემებს, მკითხაობებს და სიზმრების დღიურს Astro Room-იდან. შენი "
          "ქოინები დაიკარგება და აღდგენა შეუძლებელია. ბუღალტრული აღრიცხვისთვის რჩება მხოლოდ ანონიმური ქოინებისა და გადახდების ჩანაწერები.\n\nწავშალო ყველაფერი?",
    "ru": "Это навсегда удалит твой профиль, данные рождения, гадания и дневник снов из Astro Room. Монеты пропадут и их нельзя "
          "вернуть. Для учёта остаются только анонимные записи о монетах и платежах.\n\nУдалить всё?",
}
DELETE_YES = {"en": "Yes, delete everything", "ka": "დიახ, წაშალე ყველაფერი", "ru": "Да, удалить всё"}
DELETE_NO = {"en": "Cancel", "ka": "გაუქმება", "ru": "Отмена"}
DELETE_DONE = {"en": "Done. Your data has been deleted. You are welcome to return as a new guest.",
               "ka": "მზადაა. შენი მონაცემები წაიშალა. შეგიძლია ახალ სტუმრად დაბრუნდე.",
               "ru": "Готово. Твои данные удалены. Ты можешь вернуться как новый гость."}
DELETE_CANCELLED = {"en": "Cancelled. Nothing was deleted.", "ka": "გაუქმდა. არაფერი წაშლილა.", "ru": "Отменено. Ничего не удалено."}
DELETE_NONE = {"en": "There is nothing to delete.", "ka": "წასაშლელი არაფერია.", "ru": "Удалять нечего."}


async def _lang_of(tg_user) -> str:
    async with SessionLocal() as session:
        user = await session.get(User, tg_user.id)
    return user.lang if user else normalize(getattr(tg_user, "language_code", None))


async def _legal(message: Message, which: str):
    lang = await _lang_of(message.from_user)
    url = getattr(settings, f"{which}_url")
    if not url.startswith("https://"):
        return await message.answer(pick(LEGAL_SOON[which], lang))
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=pick(LEGAL_OPEN, lang), url=url)]])
    await message.answer(f"<b>{pick(LEGAL_TITLE[which], lang)}</b>", reply_markup=kb)


@router.message(Command("privacy"))
async def cmd_privacy(message: Message):
    await _legal(message, "privacy")


@router.message(Command("terms"))
async def cmd_terms(message: Message):
    await _legal(message, "terms")


@router.message(Command("delete_me"))
async def cmd_delete_me(message: Message):
    """Asks first; the data goes only when the person taps the confirmation button in their own chat."""
    if message.chat.type != "private":
        return
    lang = await _lang_of(message.from_user)
    kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=pick(DELETE_YES, lang), callback_data="del:yes"),
        InlineKeyboardButton(text=pick(DELETE_NO, lang), callback_data="del:no")]])
    await message.answer(pick(DELETE_ASK, lang), reply_markup=kb)


@router.callback_query(F.data.in_({"del:yes", "del:no"}))
async def on_delete_choice(query: CallbackQuery):
    from app.services import erasure
    lang = await _lang_of(query.from_user)
    if query.data == "del:no":
        text = pick(DELETE_CANCELLED, lang)
    else:
        async with SessionLocal() as session:
            result = await erasure.delete_personal_data(session, query.from_user.id)
            await session.commit()
        text = pick(DELETE_DONE if result is not None else DELETE_NONE, lang)
    if query.message:
        await query.message.edit_text(text)
    await query.answer()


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
