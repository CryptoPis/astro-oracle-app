"""The wish candle (app/api/wish.py): one candle at a time, burns 24 h, then "did it come true?", the history, privacy."""
import asyncio
from datetime import timedelta

from tests.test_api import auth, client, offline_geocoding  # noqa: F401  (fixtures + helpers)
from tests.test_economy import _keep_client, balance, person, sql  # noqa: F401


def later(monkeypatch, hours: float) -> None:
    from app.services import economy
    real = economy._now_utc()
    monkeypatch.setattr(economy, "_now_utc", lambda: real + timedelta(hours=hours))


def test_light_burn_then_answer(client, monkeypatch):
    uid = person(0, birth=False)
    s = client.get("/api/wish", headers=auth(uid)).json()
    assert s["current"] is None and s["can_light"] and s["hours"] == 24 and s["history"] == []
    r = client.post("/api/wish", headers=auth(uid), json={"wish": "  a  new   flat "})
    assert r.status_code == 200, r.text
    cur = r.json()["current"]
    assert cur["wish"] == "a new flat" and cur["burning"] and not cur["ask"] and r.json()["can_light"] is False
    # one at a time; no answer while it burns
    assert client.post("/api/wish", headers=auth(uid), json={}).json()["detail"]["code"] == "wish_burning"
    a = client.post(f"/api/wish/{cur['id']}/answer", headers=auth(uid), json={"outcome": "yes"})
    assert a.status_code == 409 and a.json()["detail"]["code"] == "wish_still_burning"
    later(monkeypatch, 24.1)
    s = client.get("/api/wish", headers=auth(uid)).json()
    assert s["current"]["ask"] and not s["current"]["burning"] and not s["can_light"]
    assert client.post("/api/wish", headers=auth(uid), json={}).json()["detail"]["code"] == "wish_ask_first"
    a = client.post(f"/api/wish/{cur['id']}/answer", headers=auth(uid), json={"outcome": "yes"}).json()
    assert a["current"] is None and a["can_light"] and a["history"][0]["outcome"] == "yes" and a["counts"] == {"yes": 1, "not_yet": 0, "no": 0}
    assert client.post(f"/api/wish/{cur['id']}/answer", headers=auth(uid), json={"outcome": "no"}).json()["detail"]["code"] == "wish_answered"
    assert balance(uid) == 0   # free


def test_a_bad_outcome_and_someone_elses_candle(client, monkeypatch):
    a, b = person(0, birth=False), person(0, birth=False)
    cid = client.post("/api/wish", headers=auth(a), json={"wish": "mine"}).json()["current"]["id"]
    later(monkeypatch, 25)
    assert client.post(f"/api/wish/{cid}/answer", headers=auth(a), json={"outcome": "maybe"}).status_code == 422
    assert client.post(f"/api/wish/{cid}/answer", headers=auth(b), json={"outcome": "yes"}).status_code == 404
    assert client.get("/api/wish", headers=auth(b)).json()["current"] is None   # b never sees a's wish
    assert client.delete(f"/api/wish/{cid}", headers=auth(b)).status_code == 404


def test_put_out_a_burning_candle(client):
    uid = person(0, birth=False)
    cid = client.post("/api/wish", headers=auth(uid), json={}).json()["current"]["id"]
    r = client.delete(f"/api/wish/{cid}", headers=auth(uid))
    assert r.status_code == 200 and r.json()["can_light"] and r.json()["history"] == []
    assert client.post("/api/wish", headers=auth(uid), json={"wish": "x" * 201}).status_code == 422


def test_deleting_the_person_deletes_their_wishes(client):
    from app.db import SessionLocal
    from app.services import erasure
    uid = person(0, birth=False)
    client.post("/api/wish", headers=auth(uid), json={"wish": "secret"})

    async def go():
        async with SessionLocal() as s:
            res = await erasure.delete_personal_data(s, uid)
            await s.commit()
            return res
    assert asyncio.run(go())["removed"]["wish_candles"] == 1
    assert sql("SELECT count(*) FROM wish_candles WHERE wish = 'secret'") == [(0,)]


def test_next_station_is_wired():
    """/next: the wish candle's room spot (no overlap), its module and json, every wc_ key in ka/en/ru, its clip in media.js."""
    import json
    import re
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    ch = root / "static" / "next" / "chamber"
    hot = {h["id"]: h for h in json.loads((ch / "room2" / "room3.json").read_text(encoding="utf-8"))["hotspots"]}
    c = hot["wish"]
    assert c["station"] == "wish" and c["w"] * 390 >= 34
    for h in hot.values():
        if h["id"] != "wish":
            apart = c["x"] + c["w"] <= h["x"] or h["x"] + h["w"] <= c["x"] or c["y"] + c["h"] <= h["y"] or h["y"] + h["h"] <= c["y"]
            assert apart, h["id"]
    assert 'wish: "wish2"' in (ch / "main.js").read_text(encoding="utf-8")
    assert '"cat", "wish"' in (ch / "room2.js").read_text(encoding="utf-8")
    mod = (ch / "wish2.js").read_text(encoding="utf-8")
    keys = set(re.findall(r'"(wc_[A-Za-z]+)"', mod)) | {f"wc_{p}_{k}" for p in ("a", "t", "tl") for k in ("yes", "not_yet", "no")} \
        | {"st_wish", "sub_wish", "motto_wish", "tour_wish", "wc_s_wish", "wc_s_burn", "wc_s_answer"}
    st = (ch / "stations.js").read_text(encoding="utf-8")
    block = st[st.index("const TX5"):]
    for lang in ("ka", "en", "ru"):
        part = block[block.index(f"  {lang}: {{"):]
        part = part[:part.index("\n  },")]
        missing = [k for k in keys if f"{k}:" not in part]
        assert not missing, (lang, missing)
    media = (ch / "media.js").read_text(encoding="utf-8")
    m = re.search(r'"wish":\{[^}]*"clips":\["(/static/next/media/wish-loop(?:-a)?\.[0-9a-f]{10}\.mp4)"\]', media)
    assert m and (root / m.group(1).lstrip("/")).is_file()
