"""The book of fate (app/api/fate.py): the foretelling readings, Medea's question, "did it come true?", privacy."""
import asyncio
from datetime import timedelta

from tests.test_api import auth, client, offline_geocoding  # noqa: F401  (fixtures + helpers)
from tests.test_economy import _keep_client, balance, person  # noqa: F401


def add(uid: int, kind: str, days_ago: int, variant=None, payload=None, question=None) -> int:
    from app.db import SessionLocal
    from app.models import Reading
    from app.services import economy

    async def go():
        async with SessionLocal() as s:
            r = Reading(user_id=uid, kind=kind, variant=variant, day=economy.today_utc() - timedelta(days=days_ago),
                        question=question, payload=payload or {})
            s.add(r)
            await s.commit()
            return r.id
    return asyncio.run(go())


def test_the_book_lists_what_foretells_and_asks_about_the_oldest(client):
    uid = person(0, birth=False)
    t = add(uid, "tarot", 10, "three", {"cards": [{"id": "the_star"}], "synthesis": "  A   bright road  "}, "Will I move?")
    add(uid, "horoscope", 5, "day", {"title": "day"})            # the day's horoscope: left out
    w = add(uid, "horoscope", 4, "week", {"title": "A busy week", "summary": "Work first."})
    add(uid, "numerology", 4, None, {"title": "7"})              # not a foretelling
    c = add(uid, "coffee", 0, None, {"title": "A bird", "future": "News comes."})
    add(uid, "tarot", 90, "daily", {"cards": []})                # too old to be asked about
    b = client.get("/api/fate", headers=auth(uid)).json()
    ids = [x["id"] for x in b["items"]]
    assert ids[:3] == [c, w, t] and b["total"] == 4 and b["counts"] == {"yes": 0, "partly": 0, "no": 0}
    first = b["items"][2]
    assert first["question"] == "Will I move?" and first["line"] == "A bright road" and first["cards"] and first["can_mark"]
    assert b["items"][0]["can_mark"] is False   # today's: not yet
    assert b["ask"]["id"] == t                  # the oldest unmarked one from 3 to 60 days ago
    assert balance(uid) == 0


def test_marking_once_and_the_counts(client):
    uid = person(0, birth=False)
    t, w = add(uid, "tarot", 10, "single"), add(uid, "horoscope", 4, "month")
    today = add(uid, "coffee", 0)
    r = client.post(f"/api/fate/{t}", headers=auth(uid), json={"verdict": "yes"})
    assert r.status_code == 200 and r.json()["fate"] == "yes"
    assert client.post(f"/api/fate/{t}", headers=auth(uid), json={"verdict": "no"}).json()["detail"]["code"] == "fate_marked"
    assert client.post(f"/api/fate/{today}", headers=auth(uid), json={"verdict": "no"}).json()["detail"]["code"] == "fate_too_soon"
    assert client.post(f"/api/fate/{w}", headers=auth(uid), json={"verdict": "maybe"}).status_code == 422
    client.post(f"/api/fate/{w}", headers=auth(uid), json={"verdict": "partly"})
    b = client.get("/api/fate", headers=auth(uid)).json()
    assert b["counts"] == {"yes": 1, "partly": 1, "no": 0} and b["ask"] is None


def test_someone_elses_reading_is_not_in_the_book(client):
    a, b = person(0, birth=False), person(0, birth=False)
    t = add(a, "tarot", 10)
    n = add(a, "numerology", 10)
    assert client.get("/api/fate", headers=auth(b)).json()["items"] == []
    assert client.post(f"/api/fate/{t}", headers=auth(b), json={"verdict": "yes"}).status_code == 404
    assert client.post(f"/api/fate/{n}", headers=auth(a), json={"verdict": "yes"}).status_code == 404   # not a foretelling


def test_next_station_is_wired():
    """/next: the skull's room spot (no overlap), its module and json, every bf_ key in ka/en/ru, its clip in media.js."""
    import json
    import re
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    ch = root / "static" / "next" / "chamber"
    hot = {h["id"]: h for h in json.loads((ch / "room2" / "room3.json").read_text(encoding="utf-8"))["hotspots"]}
    c = hot["fate"]
    assert c["station"] == "fate" and c["w"] * 390 >= 34
    for h in hot.values():
        if h["id"] != "fate":
            apart = c["x"] + c["w"] <= h["x"] or h["x"] + h["w"] <= c["x"] or c["y"] + c["h"] <= h["y"] or h["y"] + h["h"] <= c["y"]
            assert apart, h["id"]
    assert 'fate: "fate2"' in (ch / "main.js").read_text(encoding="utf-8")
    mod = (ch / "fate2.js").read_text(encoding="utf-8")
    keys = {k for k in re.findall(r'"(bf_[A-Za-z_]+)"', mod) if not k.endswith("_")} \
        | {f"bf_{x}_{k}" for x in ("v", "t", "r") for k in ("yes", "partly", "no")} | {f"bf_k_{k}" for k in ("tarot", "coffee", "compat", "horoscope_week", "horoscope_month")} \
        | {"st_fate", "sub_fate", "motto_fate", "tour_fate", "bf_s_open", "bf_s_remember", "bf_s_answer"}
    st = (ch / "stations.js").read_text(encoding="utf-8")
    block = st[st.index("const TX6"):]
    for lang in ("ka", "en", "ru"):
        part = block[block.index(f"  {lang}: {{"):]
        part = part[:part.index("\n  },")]
        missing = [k for k in keys if f"{k}:" not in part]
        assert not missing, (lang, missing)
    media = (ch / "media.js").read_text(encoding="utf-8")
    m = re.search(r'"fate":\{[^}]*"clips":\["(/static/next/media/fate-loop(?:-a)?\.[0-9a-f]{10}\.mp4)"\]', media)
    assert m and (root / m.group(1).lstrip("/")).is_file()
