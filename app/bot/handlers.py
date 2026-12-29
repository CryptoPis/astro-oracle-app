"""Slim Telegram bot. All features now live in the Mini App; the bot is the
entry point (/start plus menu button), handles legacy referral links, sends
notifications, and keeps the admin commands."""
import asyncio
import html
import logging
import secrets
import time

from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import (CallbackQuery, ChatMemberUpdated, ErrorEvent, InlineKeyboardButton, InlineKeyboardMarkup, Message,
                           PreCheckoutQuery, WebAppInfo)
from sqlalchemy import func, select

from app.bot.delivery import send_safely, set_push_blocked
from app.config import get_settings
from app.db import SessionLocal
from app.i18n import normalize, pick
from app.models import User
from app.services.users import apply_referral, get_or_create, parse_ref, parse_source

settings = get_settings()
router = Router()
log = logging.getLogger(__name__)

WELCOME = {
    "ka": "✨ <b>კეთილი იყოს შენი მოსვლა Astro Room-ში!</b>\n\nეს მედეას ოთახია. აქ ყოველი ნივთი თავის საიდუმლოს ინახავს: ჰოროსკოპი, ტარო, სიზმრების წიგნი, აურის სარკე და სხვა. მკითხაობებისთვის 🪐 $AST მონეტებს იყენებ.",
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
    "ka": "Astro Room-იდან სამუდამოდ წაიშლება შენი პროფილი, დაბადების მონაცემები, მკითხაობები და სიზმრების დღიური. შენი "
          "მონეტებიც დაიკარგება და მათი აღდგენა შეუძლებელი იქნება. ბუღალტრული აღრიცხვისთვის მხოლოდ მონეტებისა და გადახდების ანონიმური ჩანაწერები დარჩება.\n\nწავშალო ყველაფერი?",
    "ru": "Это навсегда удалит твой профиль, данные рождения, гадания и дневник снов из Astro Room. Монеты пропадут и их нельзя "
          "вернуть. Для учёта остаются только анонимные записи о монетах и платежах.\n\nУдалить всё?",
}
DELETE_YES = {"en": "Yes, delete everything", "ka": "დიახ, წაშალე ყველაფერი", "ru": "Да, удалить всё"}
DELETE_NO = {"en": "Cancel", "ka": "გაუქმება", "ru": "Отмена"}
DELETE_DONE = {"en": "Done. Your data has been deleted. You are welcome to return as a new guest.",
               "ka": "შესრულდა. შენი მონაცემები წაიშალა. როცა მოგინდება, ახალ სტუმრად დაბრუნდი.",
               "ru": "Готово. Твои данные удалены. Ты можешь вернуться как новый гость."}
DELETE_CANCELLED = {"en": "Cancelled. Nothing was deleted.", "ka": "გაუქმდა. არაფერი წაშლილა.", "ru": "Отменено. Ничего не удалено."}
DELETE_NONE = {"en": "There is nothing to delete.", "ka": "წასაშლელი არაფერია.", "ru": "Удалять нечего."}


async def _lang_of(tg_user) -> str:
    if tg_user is None:   # a channel post or an anonymous sender: no person to look up
        return "en"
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
    if message.chat.type != "private" or message.from_user is None:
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
    try:
        if query.message is None:
            raise LookupError("the message is gone")
        await query.message.edit_text(text)
    except Exception:   # noqa: BLE001 - too old to edit, deleted, inaccessible: the data is already gone, so say so anew
        try:
            await query.bot.send_message(query.from_user.id, text)
        except Exception:   # noqa: BLE001
            log.warning("delete_me: could not tell the person the result")
    await query.answer()


def open_app_kb(lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=pick(OPEN_BTN, lang), web_app=WebAppInfo(url=settings.webapp_url))]])


def is_admin(m: Message) -> bool:
    return m.from_user is not None and m.from_user.id in settings.admin_ids


@router.message(CommandStart())
async def cmd_start(message: Message, command: CommandObject):
    if message.from_user is None:
        return
    async with SessionLocal() as session:
        user, is_new = await get_or_create(session, message.from_user.model_dump())
        user.push_blocked = False   # writing to the bot means it can message them again
        if is_new:  # legacy links: t.me/astrogm2026bot?start=<inviter_id>; campaign links: ?start=src_<tag>
            referred = await apply_referral(session, user, parse_ref(command.args))
            user.source = parse_source(command.args) or ("ref" if referred else None)
        await session.commit()
        lang = user.lang
    await message.answer(pick(WELCOME, lang), reply_markup=open_app_kb(lang))


@router.message(Command("stats"), F.func(is_admin))
async def cmd_stats(message: Message):
    from app.services import report
    async with SessionLocal() as s:
        data = await report.build(s)
    await message.answer(report.format_text(data))


BROADCAST_TTL = 600        # seconds a /send preview stays valid
BROADCAST_PAUSE = 0.05     # stay under Telegram's ~30 msg/s limit
_pending_broadcasts: dict[str, tuple[int, str, float]] = {}   # token -> (admin id, text, created); one process, lost on restart


async def _broadcast_ids() -> list[int]:
    async with SessionLocal() as s:
        return list((await s.scalars(select(User.telegram_id).where(User.is_blocked.is_(False), User.push_blocked.is_(False)))).all())


@router.message(Command("send"), F.func(is_admin))
async def cmd_broadcast(message: Message, command: CommandObject):
    """/send <text> sends nothing: it shows the text, the number of recipients and two buttons. Only "Send" from the same
    admin, within BROADCAST_TTL, sends it, once."""
    text = (command.args or "").strip()
    if not text:
        return await message.answer("Usage: /send your text")
    now = time.monotonic()
    for k in [k for k, (_, _, t) in _pending_broadcasts.items() if now - t > BROADCAST_TTL]:
        del _pending_broadcasts[k]
    n = len(await _broadcast_ids())
    token = secrets.token_urlsafe(9)
    _pending_broadcasts[token] = (message.from_user.id, text, now)
    kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=f"Send to {n} users", callback_data=f"bc:go:{token}"),
        InlineKeyboardButton(text="Cancel", callback_data=f"bc:no:{token}")]])
    await message.answer(f"📣 <b>Preview</b> ({n} recipients, valid {BROADCAST_TTL // 60} min):\n\n{html.escape(text)}", reply_markup=kb)


@router.callback_query(F.data.startswith("bc:"))
async def on_broadcast_choice(query: CallbackQuery, bot: Bot):
    _, action, token = (query.data.split(":", 2) + ["", ""])[:3]
    pending = _pending_broadcasts.get(token)
    if pending is None or pending[0] != query.from_user.id or query.from_user.id not in settings.admin_ids:
        return await query.answer("Expired or not yours. Nothing was sent.", show_alert=True)
    del _pending_broadcasts[token]   # one-shot, whatever happens next
    _, text, created = pending
    if action != "go" or time.monotonic() - created > BROADCAST_TTL:
        await query.answer("Nothing was sent.")
        if query.message:
            await query.message.edit_text("❌ Cancelled or expired. Nothing was sent.")
        return
    await query.answer()
    ids = await _broadcast_ids()
    ok = fail = 0
    gone: list[int] = []
    status = await query.message.edit_text(f"⏳ Sending to {len(ids)}…") if query.message else None
    for uid in ids:
        outcome = await send_safely(bot, uid, html.escape(text))
        ok += outcome == "sent"
        fail += outcome != "sent"
        if outcome == "blocked":
            gone.append(uid)
        await asyncio.sleep(BROADCAST_PAUSE)
    await set_push_blocked(gone, True)
    report = f"✅ Sent: <b>{ok}</b>\n❌ Failed/blocked: <b>{fail}</b> (blocked the bot: {len(gone)}, skipped from now on)"
    if isinstance(status, Message):
        await status.edit_text(report)
    else:
        await bot.send_message(query.from_user.id, report)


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


# ───────── Telegram Stars: coin packs (services/stars.py) ─────────
PAY_REFUSED = {"en": "This purchase is not available right now. Nothing was charged.",
               "ka": "ამ ნივთის ყიდვა ახლა შეუძლებელია. თანხა არ ჩამოგეჭრა.", "ru": "Покупка сейчас недоступна. Ничего не списано."}
PAY_DONE = {"en": "✨ +{coins} coins are yours. Thank you.", "ka": "✨ +{coins} მონეტა დაგერიცხა. გმადლობთ!", "ru": "✨ +{coins} монет твои. Спасибо."}
PAY_REVIEW = {"en": "Your payment arrived but could not be matched to a pack. Support will look at it; you will not lose it. "
                    "Questions: /paysupport",
              "ka": "გადახდა მივიღეთ, მაგრამ ვერ გავიგეთ, რომელ პაკეტს ეკუთვნის. მხარდაჭერის გუნდი გადაამოწმებს და არაფერი დაგეკარგება. "
                    "შეკითხვები: /paysupport",
              "ru": "Платёж получен, но не удалось связать его с пакетом. Поддержка разберётся, ты ничего не потеряешь. "
                    "Вопросы: /paysupport"}


@router.pre_checkout_query()
async def on_pre_checkout(query: PreCheckoutQuery):
    """Telegram asks (within 10 seconds) whether to let the payment through: only a pack we sold this person, at its price."""
    from app.services import stars
    async with SessionLocal() as session:
        ok, why = await stars.check_pre_checkout(session, query.from_user.id, query.invoice_payload, query.currency, query.total_amount)
        lang = (await _lang_of(query.from_user)) if not ok else "en"
    await query.answer(ok=ok, error_message=None if ok else pick(PAY_REFUSED, lang))


@router.message(F.successful_payment)
async def on_successful_payment(message: Message):
    """Credits the coins exactly once (a unique charge id; a crash in between is finished by the next start)."""
    from app.services import stars
    if message.from_user is None:
        log.error("successful_payment without a sender: charge %s", message.successful_payment.telegram_payment_charge_id)
        return
    sp = message.successful_payment
    outcome, row = await stars.handle_successful_payment(SessionLocal, message.from_user.id, sp.invoice_payload, sp.telegram_payment_charge_id,
                                                         getattr(sp, "provider_payment_charge_id", None), sp.currency, sp.total_amount)
    lang = await _lang_of(message.from_user)
    if outcome == "credited":
        await message.answer(pick(PAY_DONE, lang).format(coins=row.coins))
    elif outcome == "review":
        await message.answer(pick(PAY_REVIEW, lang))


PAY_SUPPORT = {
    "en": "Questions about a purchase or a refund: write to {contact}. Include the date and the pack. Refunds follow Telegram's rules for Stars.",
    "ka": "ყიდვასთან ან თანხის დაბრუნებასთან დაკავშირებით მოგვწერე: {contact}. მიუთითე თარიღი და პაკეტი. თანხა Telegram-ის წესების მიხედვით ბრუნდება.",
    "ru": "Вопросы по покупке или возврату: пиши на {contact}. Укажи дату и пакет. Возвраты подчиняются правилам Telegram для Stars.",
}
PAY_SUPPORT_SOON = {"en": "Purchase support is being set up. For now there is nothing to buy.",
                    "ka": "ყიდვის მხარდაჭერა ჯერ მზადდება. ამჟამად საყიდელი არაფერია.", "ru": "Поддержка покупок готовится. Пока покупать нечего."}


@router.message(Command("paysupport"))
async def cmd_paysupport(message: Message):
    """Telegram requires every bot that takes payments to answer /paysupport."""
    lang = await _lang_of(message.from_user)
    contact = settings.support_contact.strip()
    await message.answer(pick(PAY_SUPPORT, lang).format(contact=html.escape(contact)) if contact else pick(PAY_SUPPORT_SOON, lang))


@router.message(Command("refund"), F.func(is_admin))
async def cmd_refund(message: Message, command: CommandObject, bot: Bot):
    """/refund <telegram_payment_charge_id>: gives the Stars back (refundStarPayment) and takes the coins back, never below 0."""
    from app.services import stars
    charge = (command.args or "").strip()
    if not charge:
        return await message.answer("Usage: /refund <charge id>  (the id Telegram shows for the payment)")
    result = await stars.refund(SessionLocal, bot, charge)
    await message.answer({"refunded": "✅ Refunded. The coins were taken back from the balance (never below 0).",
                          "unknown": "❌ No payment with that charge id.", "already": "ℹ️ Already refunded.",
                          "not_paid": "❌ That payment is not in the paid state.", "failed": "❌ Telegram refused the refund; nothing changed."}[result])


@router.message(Command("stars_audit"), F.func(is_admin))
async def cmd_stars_audit(message: Message, bot: Bot):
    """Lists Telegram's latest Star transactions this database does not know (money that arrived while the app was down)."""
    from app.services import stars
    try:
        res = await stars.audit(SessionLocal, bot)
    except Exception:
        return await message.answer("❌ Could not read Telegram's Star transactions.")
    done = await stars.reconcile(SessionLocal, bot)
    await message.answer(f"Checked {res['checked']} transactions (latest ids: {', '.join(res['latest'][:5]) or '-'}). Not in the database: {len(res['missing'])}"
                         + (": " + ", ".join(res["missing"][:10]) if res["missing"] else "") + f". Finished {done} half-done payment(s).")


@router.message(Command("canary"), F.func(is_admin))
async def cmd_canary(message: Message):
    """Hidden (not in the command menu): a button that opens the room-player canary at /canary."""
    await message.answer("Canary room player", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="Open canary", web_app=WebAppInfo(url=f"{settings.public_base_url}/canary"))]]))


@router.message(Command("next"), F.func(is_admin))
async def cmd_next(message: Message):
    """Hidden (not in the command menu): a button that opens the app on the canary room player at /next."""
    await message.answer("Next app (room player)", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="Open next", web_app=WebAppInfo(url=f"{settings.public_base_url}/next"))]]))


OOPS = {"en": "Something went wrong. Please try again.", "ka": "რაღაც შეცდომა მოხდა. სცადე ხელახლა.",
        "ru": "Что-то пошло не так. Попробуй ещё раз."}


async def on_error(event: ErrorEvent, bot: Bot | None = None) -> bool:
    """Any handler that raises: logged, and the person (when there is a chat) gets a short generic line instead of silence."""
    log.error("bot handler failed: %s", type(event.exception).__name__, exc_info=event.exception)
    upd = event.update
    msg = upd.message or (upd.callback_query.message if upd.callback_query else None)
    user = (upd.message.from_user if upd.message else None) or (upd.callback_query.from_user if upd.callback_query else None)
    chat_id = msg.chat.id if msg is not None else (user.id if user is not None else None)
    bot = bot or upd.bot
    if chat_id is not None and bot is not None:
        try:
            await bot.send_message(chat_id, pick(OOPS, normalize(getattr(user, "language_code", None))))
        except Exception:   # noqa: BLE001
            pass
    return True


def build_bot() -> tuple[Bot, Dispatcher]:
    bot = Bot(token=settings.bot_token, default=DefaultBotProperties(parse_mode="HTML"))
    dp = Dispatcher()
    dp.include_router(router)
    dp.errors.register(on_error)
    return bot, dp
