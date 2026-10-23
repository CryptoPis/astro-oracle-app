"""The Room (the start screen): one painting of the whole room, its objects are tap areas (static/chamber/room-hotspots.js)."""
import re
from itertools import combinations
from pathlib import Path

from PIL import Image

from tests.test_chamber_static import _object_after

ROOT = Path(__file__).resolve().parent.parent
CH = ROOT / "static" / "chamber"
IW, IH = 941, 1672


def hotspots() -> list[dict]:
    src = (CH / "room-hotspots.js").read_text(encoding="utf-8")
    block = src[src.index("export const HOTSPOTS"):src.index("];", src.index("export const HOTSPOTS"))]
    out = []
    for m in re.finditer(r'\{ id: "(\w+)", x: ([\d.]+), y: ([\d.]+), w: ([\d.]+), h: ([\d.]+)(?:, grow: \[([\d.]+), ([\d.]+)\])? \}', block):
        h = {"id": m[1], "x": float(m[2]), "y": float(m[3]), "w": float(m[4]), "h": float(m[5])}
        if m[6]:
            h["grow"] = (float(m[6]), float(m[7]))
        out.append(h)
    assert len(out) == block.count("{ id:"), "every hotspot parses"
    return out


def scene_ids() -> set[str]:
    sc = (CH / "scenes.js").read_text(encoding="utf-8")
    conf = _object_after(sc, sc.index("export const CONF = {"))
    return set(re.findall(r"^  (\w+): \{", conf, re.M))


def overlap(a, b) -> bool:
    return a["x"] < b["x"] + b["w"] and b["x"] < a["x"] + a["w"] and a["y"] < b["y"] + b["h"] and b["y"] < a["y"] + a["h"]


def test_eleven_hotspots_one_per_station_of_scenes_js():
    hs = hotspots()
    ids = [h["id"] for h in hs]
    assert len(ids) == 11 and len(set(ids)) == 11, ids
    assert set(ids) == scene_ids(), set(ids) ^ scene_ids()
    stations = (CH / "stations.js").read_text(encoding="utf-8")
    for i in ids:
        assert f'id: "{i}"' in stations, i


def test_hotspots_never_overlap_and_stay_in_the_painting():
    hs = hotspots()
    for h in hs:
        assert 0 <= h["x"] and 0 <= h["y"] and h["x"] + h["w"] <= 1 and h["y"] + h["h"] <= 1, h
    clash = [(a["id"], b["id"]) for a, b in combinations(hs, 2) if overlap(a, b)]
    assert not clash, clash
    # the dome's column under the top bar (grow) is free of every other object down to a third of the painting
    for h in hs:
        if "grow" in h:
            col = {"x": h["grow"][0], "y": h["y"], "w": h["grow"][1] - h["grow"][0], "h": .33 - h["y"]}
            assert not [o["id"] for o in hs if o is not h and overlap(col, o)]


def test_every_hotspot_is_a_44px_target_on_a_360x780_phone():
    """The painting covers the screen (fit by height, the sides cropped); every object's middle stays on screen and its
    visible tap area is at least 44 css px each way (the dome hangs below the top bar in its column, roomview.js)."""
    W, H = 360, 780
    s = max(W / IW, H / IH)
    aw, ah = IW * s, IH * s
    ax, ay = (W - aw) / 2, (H - ah) / 2
    assert 1 - W / aw <= .2   # cover, not contain
    for h in hotspots():
        l, r = max(0, ax + h["x"] * aw), min(W, ax + (h["x"] + h["w"]) * aw)
        t, b = max(0, ay + h["y"] * ah), min(H, ay + (h["y"] + h["h"]) * ah)
        cx, cy = ax + (h["x"] + h["w"] / 2) * aw, ay + (h["y"] + h["h"] / 2) * ah
        assert 0 < cx < W and 0 < cy < H, h["id"]
        assert r - l >= 44 and (b - t >= 44 or "grow" in h), (h["id"], r - l, b - t)
        if "grow" in h:
            assert (h["grow"][1] - h["grow"][0]) * aw >= 44


def test_room_painting_is_small_and_the_original_stays_outside():
    full, lq = CH / "scene" / "room.webp", CH / "scene" / "room-lq.webp"
    with Image.open(full) as im:
        assert im.size == (IW, IH) and im.width <= 1080 and im.height <= 1920
    assert full.stat().st_size <= 350_000 and lq.stat().st_size <= 4000
    assert not list(ROOT.glob("**/room-master*")), "the original painting never enters the repo"
    room = (CH / "roomview.js").read_text(encoding="utf-8")
    assert "textContent" in room and "fillText" not in room   # the names are HTML, never drawn into the image


def test_back_goes_panel_station_room_and_a_missing_painting_falls_back():
    main = (CH / "main.js").read_text(encoding="utf-8")
    # Back: the panel closes to its station (the app's go("home")), a station goes to the Room, the Room hides the button
    assert "if (rview && !state.room && !state.panel && !state.stage && !engine.focused) { goRoom(); return true; }" in main
    assert "(!state.room && (!!engine.focused || engine.up || !!rview))" in main
    # the gold Room button on every station, translated
    assert 'id="chRoomBtn"' in main and '$("#chRoomLbl").textContent = T("room")' in main
    css = (CH / "chamber.css").read_text(encoding="utf-8")
    assert ".ch-roombtn[hidden], .room-on .ch-roombtn { display: none; }" in css
    # a painting that cannot load: no Room, the stations as before
    assert "if (r === false) { rview.dispose(); rview = null; }" in main and "function dropRoom()" in main
    assert '.catch((e) => { console.warn("room view", e); return null; })' in main
    # Data Saver, weak phones and reduced motion: the still painting
    assert 'BG.connection(navigator.connection) === "save"' in main and '"static"' in main
