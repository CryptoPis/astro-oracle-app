import os
from functools import lru_cache
from typing import Annotated, Literal
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


def normalize_database_url(url: str) -> tuple[str, dict]:
    """Turns a Neon/Render style URL into an async SQLAlchemy URL plus asyncpg connect args.

    postgresql://u:p@ep-x-pooler.eu-central-1.aws.neon.tech/neondb?sslmode=require&channel_binding=require
      -> postgresql+asyncpg://u:p@ep-x-pooler.../neondb  +  {"ssl": "require", ...}
    asyncpg does not understand libpq's sslmode/channel_binding, so they become connect args.
    """
    url = url.strip()
    if not url.startswith(("postgres://", "postgresql://", "postgresql+asyncpg://")):
        return url, {}
    parts = urlsplit(url)
    query = dict(parse_qsl(parts.query))
    sslmode = query.pop("sslmode", None)
    query.pop("channel_binding", None)
    host = parts.hostname or ""
    connect_args: dict = {}
    if sslmode in ("require", "verify-ca", "verify-full") or host.endswith(".neon.tech"):
        connect_args["ssl"] = "require"
    if "-pooler" in host or "pgbouncer" in host:
        # PgBouncer in transaction mode cannot keep prepared statements between transactions.
        connect_args["statement_cache_size"] = 0
        query["prepared_statement_cache_size"] = "0"
    return urlunsplit(("postgresql+asyncpg", parts.netloc, parts.path, urlencode(query), "")), connect_args


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    env: str = "production"
    log_level: str = "INFO"

    bot_token: str
    bot_username: str = "astrogm2026bot"
    mini_app_short_name: str = "app"
    admin_ids: Annotated[list[int], NoDecode] = []
    # Public HTTPS address. On Render it is filled automatically from RENDER_EXTERNAL_URL.
    public_base_url: str = ""
    webhook_secret: str = ""
    cron_secret: str = ""
    # true = /cron/morning still accepts the old GET (?key= or header), with a warning. Set false once the cron job uses POST.
    cron_allow_get: bool = True
    # which app "/" serves: next = the new room (static/next/index.html, also at /next); classic = the old page
    # (static/index.html, also at /classic). Set ROOT_APP=classic in Render to roll back without a code change.
    root_app: Literal["next", "classic"] = "next"
    init_data_max_age: int = 86400

    database_url: str = "sqlite+aiosqlite:///./data/astro.db"
    # true = no connection pool (every query connects anew). Only for the test suite against PostgreSQL: its tests start
    # several event loops and an asyncpg connection cannot move between loops. Never set it in production.
    db_null_pool: bool = False

    ai_provider: str = "groq"
    groq_api_key: str = ""
    # Groq retired the Llama 3.x / Llama 4 models on the free tier in 2026; these are the current ones.
    groq_text_model: str = "openai/gpt-oss-120b"
    groq_fast_model: str = "openai/gpt-oss-20b"
    groq_vision_model: str = "qwen/qwen3.8-27b"
    # Tried in order if a model is retired or unavailable (comma-separated).
    groq_fallback_models: Annotated[list[str], NoDecode] = ["openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3.8-27b"]
    ai_timeout_seconds: float = 25        # one request to the model
    ai_total_timeout_seconds: float = 50  # the whole answer: retries and model fallbacks included
    ai_max_concurrency: int = 3           # Groq requests in flight at once, across the whole app (free tier is org-wide)
    # Per-language Groq model (empty = the text/fast models above). Picked with scripts/ai_benchmark.py.
    groq_model_ka: str = ""
    groq_model_ru: str = ""
    # Per-language provider: "" or groq = the default; anthropic | openai | gemini = a paid provider for that
    # language only (needs its key below; gemini is implemented in app/ai/gemini.py, the others are stubs).
    ai_provider_ka: str = ""
    ai_provider_ru: str = ""
    anthropic_api_key: str = ""
    openai_api_key: str = ""
    gemini_api_key: str = ""
    # Gemini models (AI_PROVIDER_KA=gemini). Flash-Lite is the cheap one; gemini-3.8-flash writes better but costs ~3x.
    gemini_text_model: str = "gemini-3.5-flash-lite"
    gemini_fast_model: str = "gemini-3.5-flash-lite"
    gemini_vision_model: str = "gemini-3.5-flash-lite"

    cors_origins: Annotated[list[str], NoDecode] = []

    # The paid economy's kill switch: false = every reading is free (no charge, no 402), nothing else changes.
    economy_charging: bool = True
    # Anti-abuse on the AI readings, per person: calls a minute and a hard daily total (each reading also has its cap)
    # Per client IP (0 = off): API requests a minute, and failed logins a minute (401/403)
    ip_rate_per_minute: int = 600
    ip_fail_per_minute: int = 60
    # How many X-Forwarded-For entries, counted from the right, our own proxies add (app/guard.py:client_ip).
    # Render: client -> Cloudflare edge -> Render internal proxy, so the client is the 3rd from the right.
    trusted_proxy_hops: int = 3
    # Key of the hashes in deleted_accounts (services/erasure.py). Required when ENV=production; never rotate it.
    erasure_salt: str = ""
    ai_rate_per_minute: int = 8
    # The whole app's raw model requests a day (UTC), retries included: past it every reading answers "Medea is busy"
    # until midnight UTC and nothing is charged. A ceiling on the AI bill if many accounts are made; 0 = off.
    ai_daily_requests_cap: int = 1500
    ai_daily_total: int = 80
    # Coin packs for Telegram Stars (services/stars.py). false = no invoice can be created and the packs show "coming soon".
    # Turn it on only after docs/STARS_ENABLE.md.
    stars_enabled: bool = False
    # Who a buyer writes to about a purchase (shown by /paysupport, which Telegram requires of bots that take payments):
    # an @username or an email. Empty = the command says support is being prepared.
    support_contact: str = ""
    # The channel of the "join the channel" quest, e.g. @medea_room (empty = no such quest). The bot must be an
    # admin there to check membership.
    quest_channel: str = ""

    # Public pages (https://...) for the policy and the terms: shown in the app and by /privacy and /terms.
    # Empty = our own pages, PUBLIC_BASE_URL + /privacy and /terms (served by app/api/legal.py).
    privacy_url: str = ""
    terms_url: str = ""

    bot_enabled: bool = True          # false = API only (tests, frontend dev)
    # internal = APScheduler inside the app; external = an outside cron (cron-job.org) calls /cron/morning;
    # off = no morning push.
    morning_push_mode: str = "internal"
    morning_push_hour: int = 9
    scheduler_timezone: str = "Asia/Tbilisi"

    dev_auth_bypass: bool = False
    dev_user_id: int = 1

    @field_validator("admin_ids", "cors_origins", "groq_fallback_models", mode="before")
    @classmethod
    def _split_csv(cls, v):
        if isinstance(v, str):
            return [x.strip() for x in v.split(",") if x.strip()]
        if isinstance(v, int):
            return [v]
        return v

    @model_validator(mode="after")
    def _defaults(self):
        if not self.public_base_url:
            self.public_base_url = os.environ.get("RENDER_EXTERNAL_URL", "http://localhost:8000")
        self.public_base_url = self.public_base_url.rstrip("/")
        # Empty = our own pages (app/api/legal.py); still offered only when the base is https:// (the links check that)
        self.privacy_url = self.privacy_url.strip() or f"{self.public_base_url}/privacy"
        self.terms_url = self.terms_url.strip() or f"{self.public_base_url}/terms"
        return self

    def check_production(self) -> None:
        """Called at startup: production refuses to run without the secrets it needs."""
        if self.env.lower() != "production":
            return
        if not self.erasure_salt.strip():
            raise RuntimeError("ERASURE_SALT must be set when ENV=production")
        if self.bot_enabled and not self.webhook_enabled:   # never a silent fall back to long polling in production
            raise RuntimeError("ENV=production with the bot on needs WEBHOOK_SECRET and an https:// PUBLIC_BASE_URL")

    @property
    def is_dev(self) -> bool:
        return self.env.lower() == "development"

    @property
    def webhook_enabled(self) -> bool:
        return self.public_base_url.startswith("https://") and bool(self.webhook_secret)

    @property
    def webapp_url(self) -> str:
        return f"{self.public_base_url}/"

    @property
    def db(self) -> tuple[str, dict]:
        return normalize_database_url(self.database_url)


@lru_cache
def get_settings() -> Settings:
    return Settings()
