"""The rug (app/api/meditation.py): a breathing practice counted per day, no coins, private."""
from tests.test_api import auth, client, offline_geocoding  # noqa: F401  (fixtures + helpers)
from tests.test_economy import _keep_client, balance, person  # noqa: F401


def test_a_finished_practice_is_counted_and_pays_nothing(client):
    uid = person(0, birth=False)
    s = client.get("/api/meditation", headers=auth(uid)).json()
    assert s == {"today": 0, "week_days": 0, "days": 0, "total": 0, "minutes": [1, 3]}
    r = client.post("/api/meditation", headers=auth(uid), json={"minutes": 1}).json()
    assert r["counted"] and r["today"] == 1 and r["days"] == 1 and r["week_days"] == 1 and r["total"] == 1
    r = client.post("/api/meditation", headers=auth(uid), json={"minutes": 3}).json()
    assert r["today"] == 2 and r["days"] == 1 and r["total"] == 2
    assert balance(uid) == 0
    assert client.post("/api/meditation", headers=auth(uid), json={"minutes": 9}).status_code == 422


def test_the_count_moves_with_the_days_and_is_ones_own(client, monkeypatch):
    from datetime import timedelta

    from app.services import economy
    a, b = person(0, birth=False), person(0, birth=False)
    real = economy._now_utc
    monkeypatch.setattr(economy, "_now_utc", lambda: real() - timedelta(days=10))
    client.post("/api/meditation", headers=auth(a), json={"minutes": 1})
    monkeypatch.setattr(economy, "_now_utc", real)
    r = client.post("/api/meditation", headers=auth(a), json={"minutes": 1}).json()
    assert r["days"] == 2 and r["week_days"] == 1 and r["today"] == 1 and r["total"] == 2
    assert client.get("/api/meditation", headers=auth(b)).json()["total"] == 0


def test_next_station_is_wired():
    """/next: the rug's room spot (no overlap), its module and json, every md_ key in ka/en/ru, its clip in media.js."""
    import json
    import re
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    ch = root / "static" / "next" / "chamber"
    hot = {h["id"]: h for h in json.loads((ch / "room2" / "room3.json").read_text(encoding="utf-8"))["hotspots"]}
    c = hot["meditation"]
    assert c["station"] == "meditation" and c["w"] * 390 >= 34
    for h in hot.values():
        if h["id"] != "meditation":
            apart = c["x"] + c["w"] <= h["x"] or h["x"] + h["w"] <= c["x"] or c["y"] + c["h"] <= h["y"] or h["y"] + h["h"] <= c["y"]
            assert apart, h["id"]
    assert 'meditation: "meditation2"' in (ch / "main.js").read_text(encoding="utf-8")
    mod = (ch / "meditation2.js").read_text(encoding="utf-8")
    keys = {k for k in re.findall(r'"(md_[A-Za-z_]+)"', mod) if not k.endswith("_")} | {f"md_{k}" for k in ("in", "hold", "out")} \
        | {"st_meditation", "sub_meditation", "motto_meditation", "tour_meditation", "md_s_choose", "md_s_breathe", "md_s_done"}
    st = (ch / "stations.js").read_text(encoding="utf-8")
    block = st[st.index("const TX8"):]
    for lang in ("ka", "en", "ru"):
        part = block[block.index(f"  {lang}: {{"):]
        part = part[:part.index("\n  },")]
        missing = [k for k in keys if f"{k}:" not in part]
        assert not missing, (lang, missing)
    media = (ch / "media.js").read_text(encoding="utf-8")
    m = re.search(r'"meditation":\{[^}]*"clips":\["(/static/next/media/meditation-loop(?:-a)?\.[0-9a-f]{10}\.mp4)"\]', media)
    assert m and (root / m.group(1).lstrip("/")).is_file()
