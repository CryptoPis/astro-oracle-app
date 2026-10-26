"""Phase 8: the global error net (what is reported, what never is), its limits, and its place in /stats."""
import asyncio
from pathlib import Path

import pytest

from tests.test_api import auth, client, offline_geocoding  # noqa: F401  (fixtures)
from tests.test_i18n import node

APP = Path(__file__).resolve().parent.parent / "frontend" / "app.html"


def test_errwatch_extracts_only_a_place_in_our_code():
    src = APP.read_text(encoding="utf-8")
    block = src[src.index("/* ERRWATCH:"):src.index("/* /ERRWATCH */")]
    out = node("""
      const S = { demo: true, view: "home" }; const CHAMBER_URL = "./static/chamber/main.js?v=abc123";
      const addEventListener = () => {}; const fetch = () => Promise.resolve();
      """ + block + """
      console.log(JSON.stringify([
        ErrWatch.place("https://x.app/static/chamber/dream2.js?v=abc", 104),
        ErrWatch.place("https://x.app/", 5),
        ErrWatch.place("chrome-extension://abc/content.js", 9),
        ErrWatch.fromStack("TypeError: secret text typed by a person\\n    at f (https://x.app/static/chamber/tarot2.js?v=1:77:13)\\n    at g (https://x.app/static/chamber/main.js:5:1)"),
        ErrWatch.fromStack("Error: no stack"), ErrWatch.fromStack(undefined)]));""")
    assert out == ["static/chamber/dream2.js:104", "", "", "static/chamber/tarot2.js:77", "", ""]
    # nothing but where/which screen/which build leaves the page
    assert 'body: JSON.stringify({ kind, src, view:' in src and "e.message" not in block and "e.reason.message" not in block


def post(client, **body):
    return client.post("/api/client-error", json=body)


def test_client_errors_are_counted_without_any_text(client, monkeypatch):
    from app.api import client_error as C
    from app.ai import stats
    from app.guard import IpLimiter
    monkeypatch.setattr(C, "limiter", IpLimiter(100, 100))
    C._known.clear()
    r = post(client, kind="error", src="https://x.app/static/chamber/dream2.js:104", view="dream", v="abc123")
    assert r.status_code == 204 and r.content == b""
    post(client, kind="rejection", src="static/chamber/tarot2.js:77", view="tarot", v="abc123")
    # text that could be personal is never kept: it is just "elsewhere"
    post(client, kind="error", src="TypeError: Cannot read my dream about Anna", view="Dream about Anna!", v="not-hex")
    post(client, kind="error", src="static/chamber/../../etc/passwd", view="x", v="")
    assert post(client, kind="boom", src="x").status_code == 422
    assert client.post("/api/client-error", json={"kind": "error", "src": "a" * 5000}).status_code in (413, 422)

    async def look():
        await asyncio.sleep(0.3)
        await stats.flush()
        return await stats.today()
    today = asyncio.run(look())
    keys = [k for k in today if k.startswith("cerr:")]
    assert "cerr:error:static/chamber/dream2.js:104:dream:abc123" in keys and "cerr:rejection:static/chamber/tarot2.js:77:tarot:abc123" in keys
    assert "cerr:error:elsewhere:?:?" in keys and today["cerr_total"] >= 4
    assert not [k for k in keys if "Anna" in k or "dream about" in k.lower() or "passwd" in k]
    assert all(len(k) < 120 for k in keys)


def test_client_errors_are_rate_limited_and_bounded(client, monkeypatch):
    from app.api import client_error as C
    from app.guard import IpLimiter
    monkeypatch.setattr(C, "limiter", IpLimiter(3, 3))
    codes = [post(client, kind="error", src="static/chamber/a.js:1", view="x", v="abc123").status_code for _ in range(5)]
    assert codes == [204, 204, 204, 429, 429]
    monkeypatch.setattr(C, "limiter", IpLimiter(1000, 1000))
    C._known.clear()
    for i in range(C.MAX_PLACES + 20):
        post(client, kind="error", src=f"static/chamber/f{i}.js:{i}", view="x", v="abc123")
    assert len(C._known) <= C.MAX_PLACES + 1                   # a flood of different places cannot grow the counters without end


def test_stats_report_shows_client_errors_as_counts(client, monkeypatch):
    from app.api import client_error as C
    from app.db import SessionLocal
    from app.guard import IpLimiter
    from app.services import report
    monkeypatch.setattr(C, "limiter", IpLimiter(100, 100))
    post(client, kind="error", src="static/chamber/moon2.js:9", view="moon", v="abc123")

    async def go():
        await asyncio.sleep(0.3)
        async with SessionLocal() as s:
            return await report.build(s)
    data = asyncio.run(go())
    top = data["client_errors"]["top"]
    assert data["client_errors"]["total"] >= 1 and top and top == sorted(top, key=lambda x: -x[1])
    assert "App errors today" in report.format_text(data)
