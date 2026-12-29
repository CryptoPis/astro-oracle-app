"""Astro Room: FastAPI backend + aiogram bot in one process.

Run:  uvicorn app.main:app --host 0.0.0.0 --port 8000
Render: see render.yaml (single worker; the bot dispatcher and the scheduler live in this process).
"""
import asyncio
import contextlib
import hmac
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.ai.provider import AIBusy, AIError
from app.api import academy, candles, chinese, letters, newyear, rituals, meditation, cat, client_error, dreams, horoscope, kundli, legal, practices, practices2, share, sky, stars, tarot, user, wallet, wish, fate
from app.config import get_settings
from app.db import init_models, ping
from app.guard import BodyLimitMiddleware, IpLimiter, RedactFilter, client_ip
from app.services import economy

settings = get_settings()
logging.basicConfig(level=settings.log_level, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("astro")
for _name in ("uvicorn.access", "uvicorn.error", "astro"):
    logging.getLogger(_name).addFilter(RedactFilter())   # /cron/morning?key=... must not reach the logs
ip_limiter = IpLimiter(settings.ip_rate_per_minute, settings.ip_fail_per_minute)

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
WEBHOOK_PATH = "/telegram/webhook"
_background: set[asyncio.Task] = set()


def run_in_background(coro) -> None:
    task = asyncio.create_task(coro)
    _background.add(task)
    task.add_done_callback(_background.discard)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.check_production()   # refuses to start without the secrets production needs
    await init_models()
    bot = dp = sched = polling = None
    if settings.bot_enabled:
        from aiogram.types import MenuButtonWebApp, WebAppInfo
        from app.bot.handlers import build_bot
        from app.bot.scheduler import start_scheduler

        bot, dp = build_bot()
        app.state.bot, app.state.dp = bot, dp
        try:   # a Stars payment recorded but not yet credited when the last process stopped: finish it (idempotent)
            from app.db import SessionLocal
            from app.services import stars as stars_service
            if (n := await stars_service.reconcile(SessionLocal, bot)):
                log.warning("finished %s payment(s) or refund(s) left unfinished by a restart", n)
        except Exception:
            log.exception("payment reconcile failed")
        if settings.webhook_enabled:
            url = f"{settings.public_base_url}{WEBHOOK_PATH}"
            try:
                await bot.set_webhook(url, secret_token=settings.webhook_secret,
                                      allowed_updates=dp.resolve_used_update_types())
                log.info("Webhook set to %s", url)
            except Exception:
                log.exception("Could not set the Telegram webhook (check BOT_TOKEN)")
        else:  # local dev without HTTPS: fall back to long polling
            await bot.delete_webhook(drop_pending_updates=False)
            polling = asyncio.create_task(dp.start_polling(bot, handle_signals=False))
            log.warning("PUBLIC_BASE_URL is not https:// - using long polling (dev only)")
        if settings.webapp_url.startswith("https://"):
            with contextlib.suppress(Exception):
                await bot.set_chat_menu_button(menu_button=MenuButtonWebApp(
                    text="🔮 Astro Room", web_app=WebAppInfo(url=settings.webapp_url)))
        if settings.morning_push_mode == "internal":
            sched = start_scheduler(bot)
    yield
    if sched:
        sched.shutdown(wait=False)
    if polling:
        await dp.stop_polling()
        polling.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await polling
    if bot:
        await bot.session.close()


app = FastAPI(title="Astro Room API", version="2.0.0", lifespan=lifespan,
              docs_url="/docs" if settings.is_dev else None, redoc_url=None)

app.add_middleware(GZipMiddleware, minimum_size=1024)   # index.html ~100 KB -> ~25 KB
app.add_middleware(BodyLimitMiddleware)                  # 413 for oversized bodies (photos 9 MB, JSON 64 KB)

if settings.cors_origins:
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=False,
                       allow_methods=["GET", "POST", "PATCH", "DELETE"], allow_headers=["Authorization", "Content-Type", "X-Timezone"])


CHAMBER_MEDIA = (".mp4", ".webm", ".webp", ".m4a")


_LIMITED = ("/api/", "/share/", "/cron/")
HTTPS_ONLY = settings.public_base_url.startswith("https://")
PAGE_PATHS = {"/", "/next", "/classic", "/canary", "/privacy", "/terms"}
OWNER_PAGES = {"/canary", "/next"}
# Inline scripts stay allowed (the pages are built with them); outside scripts only from telegram.org. frame-ancestors:
# Telegram Web (web.telegram.org) shows the app in an iframe; the phone and desktop apps open it top-level.
PAGE_CSP = "; ".join((
    "default-src 'self'",
    "script-src 'self' 'unsafe-inline' https://telegram.org",
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
    "font-src 'self' data: https://fonts.gstatic.com",
    "img-src 'self' data: blob: https://t.me https://*.t.me https://telegram.org https://*.telegram.org"
    " https://*.telesco.pe",   # t.me profile photos redirect to cdnN.telesco.pe
    "media-src 'self' blob: data:",
    "connect-src 'self'",
    "worker-src 'self' blob:",
    "frame-src 'none'",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'self' https://web.telegram.org https://*.telegram.org",
))


@app.middleware("http")
async def security_headers(request: Request, call_next):
    path = request.url.path
    ip = client_ip(request.scope)
    guarded = path.startswith(_LIMITED)
    if guarded and not ip_limiter.allow(ip):
        return JSONResponse(status_code=429, headers={"Retry-After": "30"},
                            content={"detail": {"code": "slow_down", "retry_after": 30, "message": "Too many requests."}})
    response = await call_next(request)
    if guarded and response.status_code in (401, 403):
        ip_limiter.failed(ip)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    if HTTPS_ONLY:   # the browser keeps to https:// for a year (never sent on a local http:// run)
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
    # The app pages get the full policy (only our own code, Telegram's script and Google Fonts; framed only by
    # Telegram Web); everything else (JSON, media) keeps the short one.
    page = path in PAGE_PATHS or response.headers.get("content-type", "").startswith("text/html")
    response.headers.setdefault("Content-Security-Policy", PAGE_CSP if page else "object-src 'none'; base-uri 'self'")
    if path in OWNER_PAGES:   # the owner's test pages: never in search results
        response.headers.setdefault("X-Robots-Tag", "noindex, nofollow")
    if path.startswith("/api/"):
        response.headers.setdefault("Cache-Control", "no-store")
    elif path.startswith("/static/img/"):
        # art never changes under the same name: let phones keep it for a week
        response.headers["Cache-Control"] = "public, max-age=604800, stale-while-revalidate=86400"
    elif path.startswith("/static/chamber/vendor/") and request.query_params.get("v"):
        # the self-hosted libraries (the aura selfie's head-turn check): a year, immutable: a changed file has a new ?v= URL
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    elif path.startswith("/static/chamber/") and path.endswith((".js", ".css", ".json")):
        # the room's code and data: always revalidated (an ETag check), so a phone never runs a stale module even
        # when a URL lost its ?v= content hash
        response.headers["Cache-Control"] = "no-cache"
    elif path.startswith("/static/chamber/") and path.endswith(CHAMBER_MEDIA) and request.query_params.get("v"):
        # the room's videos, posters and sounds are fetched with the build's content hash (?v=, scripts/build_frontend.py:
        # it changes with any chamber file), so a changed file has a new URL; unversioned requests get no long cache
        response.headers["Cache-Control"] = "public, max-age=604800"
    elif path.startswith("/static/canary/media/"):
        # owner-only canary: every media file name carries its content hash, so a changed file has a new name
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    elif path.startswith("/static/next/media/"):
        # owner-only /next's own clips (slowed smoke/moon, full-ring horo): content-hashed names, as the canary's
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    elif path.startswith("/static/next/") and path.endswith((".js", ".css", ".json")):
        # owner-only /next: its room code and data, always revalidated (as /static/chamber/)
        response.headers["Cache-Control"] = "no-cache"
    return response


BUSY_TEXT = {   # Medea, when the free AI is rate-limited: short, in her voice, never an error code
    "en": "Medea is with other guests right now. Ask again in a minute.",
    "ka": "მედეა ახლა სხვა სტუმრებთანაა. ერთ წუთში ისევ სცადე.",
    "ru": "Медея сейчас с другими гостями. Спроси снова через минуту.",
}


@app.exception_handler(AIError)
async def ai_error_handler(request: Request, exc: AIError):
    """503 with a distinct code: ai_busy / ai_timeout (rate limits, queue, time budget: retry soon) or ai_unavailable.
    Nothing was charged and the free slot was given back before this runs (economy.bill)."""
    if isinstance(exc, AIBusy):
        lang = getattr(request.state, "lang", "en")
        return JSONResponse(status_code=503, headers={"Retry-After": str(min(exc.retry_after, 120))}, content={"detail": {
            "code": exc.code, "retry_after": min(exc.retry_after, 120), "message": BUSY_TEXT.get(lang, BUSY_TEXT["en"])}})
    return JSONResponse(status_code=503, content={"detail": {
        "code": "ai_unavailable", "message": "The stars are clouded right now. Please try again in a moment."}})


@app.exception_handler(economy.NotEnoughCoins)
async def not_enough_coins_handler(_: Request, exc: economy.NotEnoughCoins):
    return JSONResponse(status_code=402, content={"detail": {
        "code": "not_enough_coins", "item": exc.item, "price": exc.price, "balance": exc.balance,
        "missing": exc.price - exc.balance, "message": "Not enough coins for this reading."}})


@app.exception_handler(economy.InProgress)
async def in_progress_handler(_: Request, exc: economy.InProgress):
    return JSONResponse(status_code=409, content={"detail": {"code": "in_progress", "message": "Already reading this."}})


for r in (candles.router, chinese.router, newyear.router, rituals.router, letters.router, cat.router, wish.router, fate.router, academy.router, meditation.router, user.auth_router, user.user_router, horoscope.router, tarot.router, dreams.router, practices.router, practices2.router, kundli.router, sky.router, share.router, wallet.router, client_error.router, stars.router, legal.router):
    app.include_router(r)


@app.post(WEBHOOK_PATH, include_in_schema=False)
async def telegram_webhook(request: Request):
    token = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
    if not settings.webhook_secret or not hmac.compare_digest(token.encode(), settings.webhook_secret.encode()):
        raise HTTPException(403)
    from aiogram.types import Update
    bot, dp = getattr(request.app.state, "bot", None), getattr(request.app.state, "dp", None)
    try:
        update = Update.model_validate(await request.json(), context={"bot": bot})
    except ValueError as e:   # bad JSON or not an Update (pydantic's ValidationError is a ValueError): a 500 is resent forever
        log.warning("webhook: dropped an update that does not parse: %s", type(e).__name__)
        return {"ok": True}
    if dp is None:
        return {"ok": True}   # the bot is off in this process
    # Answer Telegram at once; slow handlers (e.g. /send to all users) must not make Telegram resend the update.
    run_in_background(dp.feed_update(bot, update))
    return {"ok": True}


@app.get("/healthz", include_in_schema=False)
async def health(deep: bool = False):
    """Light check for uptime pings (cron-job.org). ?deep=1 also checks the database."""
    if not deep:
        return {"ok": True}
    try:
        await ping()
        return {"ok": True, "db": "ok"}
    except Exception as e:
        log.exception("database ping failed")
        return JSONResponse(status_code=503, content={"ok": False, "db": type(e).__name__})


def _check_cron(key: str) -> None:
    if not settings.cron_secret or not hmac.compare_digest((key or "").encode(), settings.cron_secret.encode()):
        raise HTTPException(403)


@app.api_route("/cron/morning", methods=["GET", "POST"], include_in_schema=False)
async def cron_morning(request: Request, key: str = ""):
    """Called once a day by an outside cron (cron-job.org): sends the morning horoscope and warms the AI cache.
    Returns immediately; the work continues in the background.
    POST with the secret in the X-Cron-Key header. The old GET (header or ?key=) works only while CRON_ALLOW_GET is true,
    and logs a warning: a ?key= in the URL ends up in the cron service's history. POST never reads ?key=."""
    if request.method == "GET":
        if not settings.cron_allow_get or await _cron_post_seen():
            # once the job has called with POST, the old GET (and its ?key= in a URL) is refused for good
            raise HTTPException(405, headers={"Allow": "POST"})
        _check_cron(request.headers.get("X-Cron-Key") or key)
        log.warning("cron via GET is deprecated: set the job to POST with the X-Cron-Key header, then CRON_ALLOW_GET=false")
    else:
        _check_cron(request.headers.get("X-Cron-Key", ""))
        await _mark_cron_post()
    from app.bot.scheduler import send_morning_horoscopes
    bot = getattr(app.state, "bot", None)
    if bot is None:
        raise HTTPException(503, "bot disabled")
    if not await _claim_morning(economy.today_utc()):
        # a retry by the cron service, or a second job: never send everyone the morning message twice
        log.warning("cron/morning called again today: skipped")
        return JSONResponse(status_code=200, content={"ok": True, "started": False, "reason": "already_sent_today"})
    run_in_background(send_morning_horoscopes(bot))
    return JSONResponse(status_code=202, content={"ok": True, "started": True})


CRON_POST_KEY = "post_seen"   # ai_cache row (kind "cron"): the cron job has used POST with the right key at least once


async def _cron_post_seen() -> bool:
    from sqlalchemy import select
    from app.db import SessionLocal
    from app.models import AICache
    try:
        async with SessionLocal() as session:
            return await session.scalar(select(AICache.id).where(AICache.kind == "cron", AICache.cache_key == CRON_POST_KEY)) is not None
    except Exception:
        log.exception("cron: could not read the POST mark")
        return False


async def _mark_cron_post() -> None:
    from sqlalchemy.exc import IntegrityError
    from app.db import SessionLocal
    from app.models import AICache
    if await _cron_post_seen():
        return
    async with SessionLocal() as session:
        session.add(AICache(kind="cron", cache_key=CRON_POST_KEY, payload={"post": True}))
        try:
            await session.commit()
            log.info("cron: the job uses POST now; GET /cron/morning is refused from here on")
        except IntegrityError:
            await session.rollback()


async def _claim_morning(day) -> bool:
    """True once per day: a unique row in ai_cache (kind "cron", key "morning:<day>") marks the morning push as started."""
    from sqlalchemy.exc import IntegrityError
    from app.db import SessionLocal
    from app.models import AICache
    async with SessionLocal() as session:
        session.add(AICache(kind="cron", cache_key=f"morning:{day.isoformat()}", payload={"started": True}))
        try:
            await session.commit()
            return True
        except IntegrityError:
            await session.rollback()
            return False


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


CLASSIC_PAGE, NEXT_PAGE = STATIC_DIR / "index.html", STATIC_DIR / "next" / "index.html"


@app.get("/", include_in_schema=False)
async def index():
    """The app everyone opens. ROOT_APP=next (default): the new room (the /next build); ROOT_APP=classic: the old page.
    Flipping the env var in Render is the rollback; no code change. Both pages use ./static/... paths, so they work here."""
    page = NEXT_PAGE if settings.root_app == "next" and NEXT_PAGE.exists() else CLASSIC_PAGE
    if not page.exists():
        return JSONResponse({"detail": "Put your index.html in /static"}, status_code=404)
    return FileResponse(page, headers={"Cache-Control": "no-cache"})


@app.get("/classic", include_in_schema=False)
async def classic_app():
    """The old page, always: kept reachable for comparison and as the rollback target (ROOT_APP=classic serves it at /)."""
    if not CLASSIC_PAGE.exists():
        raise HTTPException(404)
    return FileResponse(CLASSIC_PAGE, headers={"Cache-Control": "no-cache"})


@app.get("/canary", include_in_schema=False)
async def canary():
    """Owner-only canary of the room player (opened from the hidden admin /canary bot command; not linked anywhere)."""
    page = STATIC_DIR / "canary" / "index.html"
    if not page.exists():
        raise HTTPException(404)
    return FileResponse(page, headers={"Cache-Control": "no-cache"})


@app.get("/next", include_in_schema=False)
async def next_app():
    """Owner-only copy of the app on the canary room player (opened from the hidden admin /next bot command)."""
    page = STATIC_DIR / "next" / "index.html"
    if not page.exists():
        raise HTTPException(404)
    return FileResponse(page, headers={"Cache-Control": "no-cache"})
