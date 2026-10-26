"""A compact, PII-free report of an error that happened in the Mini App (a script error or an unhandled promise rejection).

The page sends only WHERE it happened (a file and line inside our own code), which screen was open and which build. No
message text (it could hold what a person typed), no stack arguments, no user id. They are counted per day in the same
counters as the AI calls and shown by the admin /stats. Rate-limited per IP; anyone can send one, even before logging in.
"""
import asyncio
import re
from typing import Literal

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, Field

from app.ai import stats
from app.guard import IpLimiter

router = APIRouter(tags=["telemetry"])
limiter = IpLimiter(10, 10)                      # reports a minute per IP
_SRC = re.compile(r"^(static/[\w./-]{1,70}|index\.html|preview\.html)(:\d{1,5}){0,2}$")
_VIEW = re.compile(r"^[a-z0-9_-]{1,20}$")
_BUILD = re.compile(r"^[0-9a-f]{4,16}$")
_known: set[str] = set()                         # at most this many different places a day-process remembers
MAX_PLACES = 60
_tasks: set[asyncio.Task] = set()


class ClientError(BaseModel):
    kind: Literal["error", "rejection"] = "error"
    src: str = Field("", max_length=120)
    view: str = Field("", max_length=24)
    v: str = Field("", max_length=24)


def place_of(body: ClientError) -> str:
    """'static/chamber/dream2.js:104' when it is a place in our code, else 'elsewhere' (extensions, other origins)."""
    src = body.src.split("?")[0].strip()
    src = re.sub(r"^https?://[^/]+/", "", src)
    return src if _SRC.match(src) and ".." not in src else "elsewhere"


@router.post("/api/client-error", include_in_schema=False)
async def client_error(body: ClientError, request: Request) -> Response:
    ip = request.client.host if request.client else "?"
    if not limiter.allow(ip):
        return Response(status_code=429)
    where = place_of(body)
    view = body.view if _VIEW.match(body.view) else "?"
    build = body.v if _BUILD.match(body.v) else "?"
    key = f"{body.kind}:{where}:{view}:{build}"
    if key not in _known and len(_known) >= MAX_PLACES:
        key = f"{body.kind}:other"
    _known.add(key)
    stats.count("cerr_total")
    stats.count("cerr:" + key)
    task = asyncio.create_task(stats.flush())
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)
    return Response(status_code=204)
