"""Edge protection that needs no database: request body caps, a per-IP request limit (with a tighter one for
failed logins) and secret redaction for the access log. One process on Render, so memory state is enough."""
import logging
import re
import time
from collections import deque

_UPLOAD_PATHS = ("/api/vision/", "/api/share/image")
UPLOAD_LIMIT = 9 * 1024 * 1024      # photos are capped at 8 MB in the handler; this is the multipart envelope
BODY_LIMIT = 64 * 1024              # every other request body (JSON) is tiny
WEBHOOK_LIMIT = 1024 * 1024         # Telegram updates (signed by the secret header)


def body_limit_for(path: str) -> int:
    if path.startswith(_UPLOAD_PATHS):
        return UPLOAD_LIMIT
    if path == "/telegram/webhook":
        return WEBHOOK_LIMIT
    if path == "/api/client-error":
        return 2048
    return BODY_LIMIT


class BodyLimitMiddleware:
    """Pure ASGI: rejects with 413 by Content-Length, or while streaming when the length is missing or lies."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] in ("GET", "HEAD", "OPTIONS"):
            return await self.app(scope, receive, send)
        limit = body_limit_for(scope["path"])
        declared = dict(scope["headers"]).get(b"content-length")
        if declared is not None and declared.isdigit() and int(declared) > limit:
            return await self._reject(send)
        seen = 0
        rejected = False

        async def counting_receive():
            nonlocal seen, rejected
            message = await receive()
            if message["type"] == "http.request":
                seen += len(message.get("body", b""))
                if seen > limit:
                    rejected = True
                    return {"type": "http.disconnect"}
            return message

        started = False

        async def guarded_send(message):
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
            if rejected and not started:
                return
            await send(message)

        await self.app(scope, counting_receive, guarded_send)
        if rejected and not started:
            await self._reject(send)

    @staticmethod
    async def _reject(send):
        body = b'{"detail":{"code":"too_large"}}'
        await send({"type": "http.response.start", "status": 413,
                    "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
        await send({"type": "http.response.body", "body": body})


def client_ip(scope, hops: int | None = None) -> str:
    """The client's address for rate limits. Uvicorn runs with --proxy-headers --forwarded-allow-ips '*', which puts the
    LEFTMOST X-Forwarded-For entry in scope["client"]: the client writes that one itself. Our own proxies append to the
    right, so we count `hops` entries from the right (TRUSTED_PROXY_HOPS) and never read what the client sent before them.
    On Render the chain is client -> Cloudflare edge -> Render internal proxy ("<client>, <cf-edge>, <10.x>"), so hops=3
    (measured live 2026-12-05).
    No X-Forwarded-For at all (local runs, tests) = the socket peer."""
    if hops is None:
        from app.config import get_settings
        hops = get_settings().trusted_proxy_hops
    raw = b",".join(v for k, v in scope.get("headers") or () if k == b"x-forwarded-for")
    entries = [e.strip() for e in raw.decode("latin-1").split(",") if e.strip()]
    if entries:
        return entries[-max(1, hops)] if len(entries) >= hops else entries[0]
    client = scope.get("client")
    return client[0] if client else "?"


class IpLimiter:
    """Sliding one-minute windows per client IP: all API traffic, and failures (401/403) on their own."""

    def __init__(self, per_minute: int, fail_per_minute: int):
        self.per_minute, self.fail_per_minute = per_minute, fail_per_minute
        self._hits: dict[str, deque] = {}
        self._fails: dict[str, deque] = {}

    @staticmethod
    def _trim(q: deque, now: float) -> None:
        while q and now - q[0] > 60:
            q.popleft()

    def _sweep(self, now: float) -> None:
        for book in (self._hits, self._fails):
            if len(book) > 5000:
                for ip in [i for i, q in book.items() if not q or now - q[-1] > 60]:
                    del book[ip]

    def allow(self, ip: str, now: float | None = None) -> bool:
        """Counts one request; False = over the limit."""
        if not self.per_minute:
            return True
        now = time.monotonic() if now is None else now
        hits, fails = self._hits.setdefault(ip, deque()), self._fails.setdefault(ip, deque())
        self._trim(hits, now); self._trim(fails, now)
        if len(fails) >= self.fail_per_minute or len(hits) >= self.per_minute:
            return False
        hits.append(now)
        self._sweep(now)
        return True

    def failed(self, ip: str, now: float | None = None) -> None:
        if self.per_minute:
            self._fails.setdefault(ip, deque()).append(time.monotonic() if now is None else now)


_SECRET_QS = re.compile(r"(?i)([?&](?:key|token|secret|hash)=)[^&\s\"']+")


def redact(text: str) -> str:
    """Hides secret-looking query values and credentials inside URLs."""
    text = _SECRET_QS.sub(r"\1***", text)
    return re.sub(r"(?i)(\w+://[^:/\s]+:)[^@\s]+@", r"\1***@", text)


class RedactFilter(logging.Filter):
    """Keeps /cron/morning?key=... out of the access log."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple):
            record.args = tuple(redact(a) if isinstance(a, str) else a for a in record.args)
        if isinstance(record.msg, str):
            record.msg = redact(record.msg)
        return True
