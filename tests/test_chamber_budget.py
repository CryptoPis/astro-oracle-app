"""Oracle chamber: the download budget of the hero assets (static/chamber/budget.js, run in Node) and the real files.

- Data Saver / 2G fetch nothing, 3G plans like Medium; the station in view loads first, then its neighbours
- the plan never passes the level's cap (High 4 MB, Medium 1.5 MB, gzip, everything the chamber downloads)
- the manifest written by scripts/hero/build.mjs matches the files on disk
- the first paint (the page, three.js, the chamber's boot modules and CSS) stays under 1.5 MB (High) / 0.8 MB (Medium)
"""
import gzip
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
CH = ROOT / "static" / "chamber"
HERO = CH / "hero"
NODE = shutil.which("node")
BOOT = ["main", "stations", "tier", "adapt", "tex", "fx", "room", "full", "post", "shell"]   # what main.js loads before the first frame of FULL
# what the room has cost before the hero assets start: the first paint plus the photographic set of the level
PHOTO = {"high": 1262550, "medium": 596972}


def run(js: str):
    if not NODE:
        pytest.skip("node is not installed")
    src = f"import * as G from {json.dumps((CH / 'budget.js').as_uri())};\n{js}"
    out = subprocess.run([NODE, "--input-type=module", "-e", src], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def gz(p: Path) -> int:
    return len(gzip.compress(p.read_bytes(), 9))


def first_paint() -> int:
    files = [ROOT / "static" / "index.html", ROOT / "static" / "vendor" / "three-0.160.0.module.min.js", CH / "chamber.css"] + [CH / f"{m}.js" for m in BOOT]
    return sum(gz(f) for f in files)


def test_connection_classes():
    r = run("""console.log(JSON.stringify([G.connection(null), G.connection({ saveData: true, effectiveType: "4g" }), G.connection({ effectiveType: "2g" }),
      G.connection({ effectiveType: "slow-2g" }), G.connection({ effectiveType: "3g" }), G.connection({ effectiveType: "4g", downlink: .8 }), G.connection({ effectiveType: "4g", downlink: 10 })]));""")
    assert r == ["ok", "save", "save", "save", "slow", "slow", "ok"]


def test_station_order_starts_in_view_then_neighbours():
    r = run("""const S = ["tarot","sphere","moon","advisor","dream","num","chart","aura","coffee","gift"].map((id, slot) => ({ id, slot }));
      console.log(JSON.stringify([G.stationOrder(S, 0), G.stationOrder(S, 9).slice(0, 3), G.stationOrder(S, 12).slice(0, 3)]));""")
    assert r[0][:5] == ["tarot", "sphere", "gift", "moon", "coffee"] and len(r[0]) == 10
    assert r[1] == ["gift", "tarot", "coffee"] and r[2] == ["moon", "advisor", "sphere"]


def test_sent_bytes_counts_uncompressed_text_as_gzip_and_cached_as_nothing():
    r = run("""console.log(JSON.stringify([G.sentBytes({ name: "a.js", transferSize: 1000, encodedBodySize: 990, decodedBodySize: 990, initiatorType: "script" }),
      G.sentBytes({ name: "a.js", transferSize: 300, encodedBodySize: 290, decodedBodySize: 990, initiatorType: "script" }),
      G.sentBytes({ name: "b.webp", transferSize: 5000, encodedBodySize: 4990, decodedBodySize: 4990, initiatorType: "img" }),
      G.sentBytes({ name: "c.glb", transferSize: 0, encodedBodySize: 4990, decodedBodySize: 4990 }),
      G.sentBytes({ name: "http://x/preview.html", transferSize: 2300000, encodedBodySize: 2299000, decodedBodySize: 2299000, initiatorType: "navigation" })]));""")
    assert r == [280, 300, 5000, 0, 160000]


def test_save_data_fetches_nothing_and_3g_plans_medium():
    m = (HERO / "manifest.json").as_uri()
    r = run(f"""const m = await (await import("node:fs")).promises.readFile(new URL({json.dumps(m)}), "utf8").then(JSON.parse);
      const a = G.plan(m, "high", {{ conn: "save" }}), b = G.plan(m, "high", {{ conn: "slow" }});
      console.log(JSON.stringify([a.items.length, a.variant, b.variant, b.maps]));""")
    assert r == [0, None, "medium", 256]


@pytest.mark.parametrize("level", ["high", "medium"])
def test_plan_respects_the_cap_and_the_order(level):
    spent = first_paint() + PHOTO[level]
    m = (HERO / "manifest.json").as_uri()
    r = run(f"""const m = JSON.parse(await (await import("node:fs")).promises.readFile(new URL({json.dumps(m)}), "utf8"));
      const order = ["gift", "tarot", "coffee", "sphere", "aura", "moon", "chart", "advisor", "num", "dream"];
      const p = G.plan(m, {json.dumps(level)}, {{ spent: {spent}, order }});
      console.log(JSON.stringify({{ total: p.total, cap: G.CAP[{json.dumps(level)}], items: p.items, skipped: p.skipped, variant: p.variant }}));""")
    assert r["total"] <= r["cap"]
    assets = [x["station"] for x in r["items"] if x["kind"] == "asset"]
    assert assets, "nothing planned"
    order = ["gift", "tarot", "coffee", "sphere", "aura", "moon", "chart", "advisor", "num", "dream"]
    assert assets == sorted(assets, key=order.index)                      # in view first, then the neighbours
    assert r["items"][0]["kind"] == "loader"                              # the glTF loader comes once, first
    paths = [x["path"] for x in r["items"]]
    assert len(paths) == len(set(paths))                                  # a shared map is fetched once
    assert all((x["kind"] != "asset") or x["path"].endswith(".glb" if r["variant"] == "high" else "-m.glb") for x in r["items"])


def test_manifest_matches_the_files():
    m = json.loads((HERO / "manifest.json").read_text(encoding="utf-8"))
    for a in m["assets"]:
        for lv in ("high", "medium"):
            f = HERO / a[lv]["path"]
            assert f.exists() and f.stat().st_size == a[lv]["bytes"], f
        assert a["station"] and a["mats"]
    for size, maps in m["maps"].items():
        for x in maps:
            f = HERO / x["path"]
            assert f.exists() and f.stat().st_size == x["bytes"], f
    loader = (HERO / m["loader"]["path"]).resolve()
    assert loader.exists() and loader.stat().st_size == m["loader"]["bytes"]


def test_first_paint_is_within_budget():
    fp = first_paint()
    assert fp <= 800_000, fp          # the Medium cap (and so the High one too)


def test_hero_assets_hold_no_reference_images():
    # only generated runtime files live under hero/: GLB models, WebP maps, the manifest
    for f in HERO.rglob("*"):
        if f.is_file():
            assert f.suffix in (".glb", ".webp", ".json"), f
