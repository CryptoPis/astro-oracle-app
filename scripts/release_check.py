"""One command before a release: runs the checks and prints a PASS / FAIL table. It changes nothing and deploys nothing.

    python -m scripts.release_check            # everything (about 15 minutes: the browser regression is slow)
    python -m scripts.release_check --quick    # no browser steps (chamber_check, room stations regression)

Steps: build_frontend, pytest, chamber_check, the room regression (360x780 and 412x915, FULL and LITE), size budget,
secrets scan (file:line only), env documentation (.env.example and render.yaml against the app's settings), migration guards.
The browser steps need Playwright; they run with the first Python that has it ($BROWSER_PYTHON, this one, `python`, then
every interpreter `py -0p` lists, e.g. 3.13), so the whole check is one command from the project's venv.
Exit code 1 if any step fails.
"""
import gzip
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CH = ROOT / "static" / "chamber"
sys.path.insert(0, str(ROOT))

# ── size budget (gzip where it travels compressed). Raise a number only on purpose. ──
BUDGET = {
    "first paint (index.html + chamber.css + boot modules, gzip)": 200_000,
    "chamber JavaScript, all modules (gzip)": 150_000,
    "chamber CSS (gzip)": 30_000,
    "index.html (raw)": 400_000,
    "largest video (.webm)": 2_000_000,
    "all videos (.webm)": 15_000_000,
    "largest picture (.webp)": 200_000,
    "all sounds (.m4a)": 3_000_000,
    "/next's sounds (.m4a)": 3_000_000,
}
NEXT_ONLY = lambda p: p.stem.startswith("owl-") or p.stem == "music-next"   # /next's own owl and music bed: "/" never fetches them
BOOT = ["main", "stations", "budget", "room2", "living", "tour", "magic"]   # what main.js loads before the Room shows


def gz(p: Path) -> int:
    return len(gzip.compress(p.read_bytes(), 9))


def sizes() -> dict[str, int]:
    vids = [p.stat().st_size for p in CH.rglob("*.webm")] or [0]
    pics = [p.stat().st_size for p in CH.rglob("*.webp")] or [0]
    return {
        "first paint (index.html + chamber.css + boot modules, gzip)":
            gz(ROOT / "static" / "index.html") + gz(CH / "chamber.css") + sum(gz(CH / f"{m}.js") for m in BOOT),
        "chamber JavaScript, all modules (gzip)": sum(gz(p) for p in CH.glob("*.js")),
        "chamber CSS (gzip)": sum(gz(p) for p in CH.glob("*.css")),
        "index.html (raw)": (ROOT / "static" / "index.html").stat().st_size,
        "largest video (.webm)": max(vids), "all videos (.webm)": sum(vids),
        "largest picture (.webp)": max(pics),
        "all sounds (.m4a)": sum(p.stat().st_size for p in CH.rglob("*.m4a") if not NEXT_ONLY(p)),
        "/next's sounds (.m4a)": sum(p.stat().st_size for p in CH.rglob("*.m4a") if NEXT_ONLY(p) or p.stem.startswith(("sfx-", "amb-wind"))),
    }


def run(cmd: list[str], tail: int = 1) -> tuple[bool, str]:
    t = time.time()
    res = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    lines = [l for l in (res.stdout + res.stderr).strip().splitlines() if l.strip()]
    return res.returncode == 0, f"{' | '.join(lines[-tail:])[:150]} ({time.time() - t:.0f}s)"


_BROWSER_PY: list = []


def browser_python() -> str | None:
    """The first Python with Playwright: $BROWSER_PYTHON if set, this one, `python`, then every interpreter the Windows
    launcher knows (`py -0p`: the default one may lack it while e.g. 3.13 has it). Found once, then remembered."""
    if _BROWSER_PY:
        return _BROWSER_PY[0]
    cands = [os.environ.get("BROWSER_PYTHON"), sys.executable, shutil.which("python")]
    if py := shutil.which("py"):
        try:
            out = subprocess.run([py, "-0p"], capture_output=True, text=True, timeout=20).stdout
            cands += [m.group(1).strip() for m in re.finditer(r"^\s*-V:\S+\s+\*?\s*(.+?\.exe)\s*$", out, re.M)]
        except (OSError, subprocess.SubprocessError):
            pass
    for cand in dict.fromkeys(c for c in cands if c):
        if subprocess.run([cand, "-c", "import playwright"], capture_output=True).returncode == 0:
            _BROWSER_PY.append(cand)
            return cand
    return None


# ── the steps ──
def step_build():
    return run([sys.executable, "-m", "scripts.build_frontend"])


def step_pytest():
    return run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"], tail=1)


def step_chamber():
    py = browser_python()
    if not py:
        return False, "Playwright is not installed for any Python"
    ok, msg = run([py, "-m", "scripts.chamber_check"])
    return ok and "passed" in msg, msg


def step_regression():
    py = browser_python()
    if not py:
        return False, "Playwright is not installed for any Python"
    ok, msg = run([py, "-m", "scripts.room2_stations", "--check"])
    return ok and "all stations passed" in msg, msg


def step_budget():
    got, over = sizes(), []
    for name, limit in BUDGET.items():
        if got[name] > limit:
            over.append(f"{name}: {got[name]:,} > {limit:,}")
    head = got["first paint (index.html + chamber.css + boot modules, gzip)"]
    return not over, ("; ".join(over) if over else f"first paint {head / 1000:.0f} KB gzip, videos {got['all videos (.webm)'] / 1e6:.1f} MB, {len(BUDGET)} limits kept")


def step_secrets():
    from scripts.secrets_scan import scan
    hits = scan()
    return not hits, (", ".join(f"{f}:{n} ({k})" for f, n, k in hits[:4]) if hits else "no key-like strings in tracked files")


def env_names_in_example() -> set[str]:
    text = (ROOT / ".env.example").read_text(encoding="utf-8")
    return set(re.findall(r"^\s*#?\s*([A-Z][A-Z0-9_]+)\s*=", text, re.M))


def render_env() -> dict[str, dict]:
    """envVars of render.yaml: name -> {value, sync, generate}. A light parser (the file is simple and flat)."""
    out, cur = {}, None
    for raw in (ROOT / "render.yaml").read_text(encoding="utf-8").splitlines():
        line = raw.split("#", 1)[0].rstrip()
        if m := re.match(r"\s*-\s*key:\s*(\S+)", line):
            cur = out.setdefault(m.group(1), {})
        elif cur is not None and (m := re.match(r"\s+(value|sync|generateValue):\s*(.+)", line)):
            cur[m.group(1)] = m.group(2).strip().strip('"')
    return out


SECRET_NAME = re.compile(r"(TOKEN|KEY|SECRET|PASSWORD|DATABASE_URL)$")
RENDER_ONLY = {"PYTHON_VERSION", "RENDER_EXTERNAL_URL"}   # Render's own, not app settings


def step_env_docs():
    from app.config import Settings
    names = {n.upper() for n in Settings.model_fields}
    problems = []
    documented = env_names_in_example()
    if missing := sorted(names - documented - {"DB_NULL_POOL"}):   # DB_NULL_POOL: test-suite only, deliberately undocumented
        problems.append(f".env.example lacks {', '.join(missing)}")
    render = render_env()
    if unknown := sorted(set(render) - names - RENDER_ONLY):
        problems.append(f"render.yaml sets unknown {', '.join(unknown)}")
    for name, spec in render.items():
        if SECRET_NAME.search(name) and "value" in spec and "generateValue" not in spec:
            problems.append(f"render.yaml has a literal value for the secret {name}")
    for needed in ("BOT_TOKEN", "GROQ_API_KEY", "DATABASE_URL", "ADMIN_IDS", "WEBHOOK_SECRET", "CRON_SECRET"):
        if needed not in render:
            problems.append(f"render.yaml does not declare {needed}")
    for flag, want in (("STARS_ENABLED", "false"), ("ECONOMY_CHARGING", "true")):
        if flag in names and render.get(flag, {}).get("value") != want:
            problems.append(f"render.yaml should set {flag} to {want}")
    if "plan: free" not in (ROOT / "render.yaml").read_text(encoding="utf-8") or "healthCheckPath: /healthz" not in (ROOT / "render.yaml").read_text(encoding="utf-8"):
        problems.append("render.yaml: plan free / healthCheckPath /healthz missing")
    return not problems, ("; ".join(problems) if problems else f"{len(names)} settings documented, {len(render)} Render variables checked")


def step_migrations():
    from app import models  # noqa: F401
    from app.db import ADDED_COLUMNS, ADDED_INDEXES, Base
    problems = []
    for table, cols in ADDED_COLUMNS.items():
        have = {c.name for c in Base.metadata.tables[table].columns}
        problems += [f"{table}.{c} is guarded but not in the model" for c in cols if c not in have]
        problems += [f"{table}.{c} is NOT NULL without a DEFAULT in its guard" for c, ddl in cols.items()
                     if "NOT NULL" in ddl.upper() and "DEFAULT" not in ddl.upper()]
    problems += [f"index {n} is not in the model" for n, (t, _) in ADDED_INDEXES.items()
                 if n not in {i.name for i in Base.metadata.tables[t].indexes}]
    if problems:
        return False, "; ".join(problems)
    ok, msg = run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests/test_migrations.py"])
    return ok, f"{sum(len(c) for c in ADDED_COLUMNS.values())} guarded columns, {len(ADDED_INDEXES)} index; {msg}"


STEPS = [("build_frontend", step_build, False), ("pytest", step_pytest, False), ("chamber_check", step_chamber, True),
         ("room regression (360x780, 412x915, FULL+LITE)", step_regression, True), ("size budget", step_budget, False),
         ("secrets scan", step_secrets, False), ("env docs (.env.example, render.yaml)", step_env_docs, False),
         ("migration guards", step_migrations, False)]


def main(argv: list[str]) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    quick = "--quick" in argv
    rows = []
    for name, fn, browser in STEPS:
        if browser and quick:
            rows.append((name, "SKIP", "--quick"))
            continue
        print(f"... {name}", flush=True)
        try:
            ok, detail = fn()
        except Exception as e:   # noqa: BLE001 - a step that crashes is a failed step
            ok, detail = False, f"{type(e).__name__}: {str(e)[:120]}"
        rows.append((name, "PASS" if ok else "FAIL", detail))
    width = max(len(r[0]) for r in rows)
    print("\n" + "=" * (width + 12))
    for name, status, detail in rows:
        print(f"{status:<5} {name:<{width}}  {detail}")
    failed = [r for r in rows if r[1] == "FAIL"]
    print("=" * (width + 12) + f"\n{'RELEASE CHECK FAILED: ' + str(len(failed)) + ' step(s)' if failed else 'ALL CHECKS PASSED' + (' (browser steps skipped)' if quick else '')}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
