"""Ghosting at every scene's idle-loop seam (the room + 11 stations), measured on the encoded files.

A cross-dissolve of two different poses of a creature (two cats, a two-headed raven, the old eyes of a cat that has
turned its head) makes frames that the clip never had. So, inside each creature / face region (json hotspots cat,
raven, owl, woman): every frame of the idle's dissolve (video.idle.mid .. its end) is compared with its NEAREST real
frame (the intro + the idle before its dissolve): |grey difference| at 180 px wide, the mean of the region's worst
10 % of pixels (so a cat's ears and eyes count, not the window around it); ghost = the worst frame.
A region held still, or two near-identical poses, stays near the codec's noise. Also the jumps: the idle's last
frame -> its first (the loop: a real seam, fails above JUMP_MAX beyond the region's own motion) and the intro's last ->
the idle's first (the swap: always a real consecutive pair, so never a ghost; WARN when a held creature is moving fast
there: it settles over loop_seams.EASE frames instead of stopping dead).

    %LOCALAPPDATA%\\astro-tools\\Scripts\\python -m scripts.seam_check             # the files as they are
    ... -m scripts.seam_check --ref HEAD                                           # as committed (before / after)
REPORT ONLY: a region whose ghost > GHOST_MAX or whose loop jump > max(JUMP_MAX, its p95 step) is a WARN (both mp4 and
webm are measured); the exit code is always 0. Creatures are never frozen to pass it: a seam that ghosts needs a clip
whose last frame equals its first (docs/REGEN_LIST.md).
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

from scripts.alive_tails import NAMES
from scripts.loop_seams import decode, regions, small, top

ROOT = Path(__file__).resolve().parent.parent
REL = "static/chamber/room2"
GHOST_MAX = 6.0     # grey levels (0-255), the mean of a region's worst 10 % of pixels (the codec's noise ~1.5-3)
JUMP_MAX = 6.0      # a loop / swap jump: no more than this, or than the region's own p95 frame-to-frame change in the intro


def files(ref, name, tmp):
    """(json, {ext: (intro, idle)}) from the working tree or from a git revision"""
    if not ref:
        d = ROOT / REL
        return json.loads((d / f"{name}.json").read_text(encoding="utf-8")), {e: (d / name / f"{name}.{e}", d / name / f"{name}-idle.{e}") for e in ("mp4", "webm")}
    show = lambda p: subprocess.run(["git", "show", f"{ref}:{REL}/{p}"], cwd=ROOT, check=True, capture_output=True).stdout
    j = json.loads(show(f"{name}.json").decode("utf-8")); out = {}
    for e in ("mp4", "webm"):
        pair = []
        for f in (f"{name}.{e}", f"{name}-idle.{e}"):
            p = tmp / f"{ref.replace('/', '_')}-{f}"; p.write_bytes(show(f"{name}/{f}")); pair.append(p)
        out[e] = tuple(pair)
    return j, out


def measure(j, intro_p, idle_p):
    intro, idle = small(decode(intro_p)), small(decode(idle_p))
    regs = regions(j, *idle.shape[1:])
    m = round(j["video"]["idle"]["mid"] * 24)
    ref = np.concatenate([intro, idle[:m]]); test = idle[m:]
    res = {}
    for nm, _, box in regs:
        sel = box > 0
        R = ref[:, sel]; T = test[:, sel]
        ghost = max(float(top(np.abs(R - t)).min()) for t in T)
        steps = top(np.abs(np.diff(intro[:, sel], axis=0))); step = float(np.percentile(steps, 95))
        loop = float(top(np.abs(idle[-1, sel] - idle[0, sel]))); swap = float(top(np.abs(intro[-1, sel] - idle[0, sel])))
        res[nm] = dict(ghost=round(ghost, 2), loop=round(loop, 2), swap=round(swap, 2), step=round(step, 2))
    return res


def main(ref=None, names=None):
    report, bad = {}, []
    with tempfile.TemporaryDirectory() as t:
        for name in names or NAMES:
            j, fs = files(ref, name, Path(t))
            per = {e: measure(j, *fs[e]) for e in fs}
            worst = {nm: {k: max(per[e][nm][k] for e in per) for k in ("ghost", "loop", "swap", "step")} for nm in per["mp4"]}
            I = j["video"]["idle"]
            report[name] = dict(blend=I["blend"], idle=I["dur"], still=I.get("still", []), regions=worst)
            g = max((v["ghost"] for v in worst.values()), default=0); jp = max((v["loop"] - max(0, v["step"] - JUMP_MAX) for v in worst.values()), default=0)   # the excess over its own motion
            stop = [nm for nm, v in worst.items() if v["swap"] - max(0, v["step"] - JUMP_MAX) > JUMP_MAX]   # moving fast where the idle begins
            flag = "OK" if g <= GHOST_MAX and jp <= JUMP_MAX and not stop else "WARN"
            if flag == "WARN": bad.append(name)
            print(f"{name:8} {flag:4} ghost {g:5.2f}  jump {jp:5.2f}  blend {I['blend']:.2f}s idle {I['dur']:.2f}s  still {','.join(I.get('still', [])) or '-':12}",
                  "  ".join(f"{nm} g{v['ghost']:.1f}/l{v['loop']:.1f}/s{v['swap']:.1f}/p{v['step']:.1f}" for nm, v in worst.items()), flush=True)
    out = ROOT / "dist" / "motion" / f"seam_check{'-' + ref.replace('/', '_') if ref else ''}.json"
    out.parent.mkdir(parents=True, exist_ok=True); out.write_text(json.dumps(report, indent=1), encoding="utf-8")
    print("WARN (report only):" if bad else "all seams clean", " ".join(bad))
    return report


if __name__ == "__main__":
    a = sys.argv[1:]
    ref = a[a.index("--ref") + 1] if "--ref" in a else None
    names = [x for x in a if not x.startswith("--") and x != ref]
    main(ref, names)
