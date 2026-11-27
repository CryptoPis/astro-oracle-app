"""The Playwright checks' shared launcher (dev tools): a fresh Chrome for each part, and an exit that never hangs.

One long-lived headless Chrome crashes its renderer after many pages on the dev PC (GPU on or off), and Playwright's
teardown then waits on the dead browser forever. So:

    from scripts.pwrun import ARGS, parts, finish, guard
    fails = parts(items, lambda browser, item: run(browser, base, item), name=lambda item: "360x780 full")
    finish(fails, "everything ok")          # prints, then os._exit(0 / 1)

parts(): each item on its own Chrome; a crash is a failure (the run goes on); a part that takes longer than `limit`
seconds ends the run (exit 3, "HUNG: <part>"). Command-line words pick parts: `python -m scripts.X 360 lite` runs only
the parts whose name holds "360" and "lite"; `~geometry` leaves those out (a long check can be run in pieces).
guard(main): for a check with its own launch (one context): the same watchdog and os._exit, nothing else changes.
"""
import os
import sys
import threading
import traceback

from playwright.sync_api import sync_playwright

ARGS = ["--enable-gpu", "--ignore-gpu-blocklist", "--use-angle=d3d11", "--enable-unsafe-swiftshader",
        "--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"]   # a test pattern as the camera (the aura selfie is live only)

_pw = None


def _watch(limit, what):
    def boom():
        print(f"\nHUNG: {what} still running after {limit} s: exit", flush=True)
        os._exit(3)
    t = threading.Timer(limit, boom)
    t.daemon = True
    t.start()
    return t


def launch(args=None):
    """a fresh headless Chrome (the Playwright driver is started once and never stopped: os._exit ends it)"""
    global _pw
    if _pw is None:
        _pw = sync_playwright().start()
    return _pw.chromium.launch(channel="chrome", headless=True, args=args or ARGS)


def picked(name, words=None):
    """every word in the part's name; a word ~x: x not in it (`360 ~geometry`); --options are ignored"""
    words = [w for w in (sys.argv[1:] if words is None else words) if not w.startswith("--")]
    return all((w[1:] not in name) if w.startswith("~") else (w in name) for w in words)


def parts(items, fn, name=str, limit=420, args=None, words=None):
    """fn(browser, item) -> a list of failures (None: none) for every item picked, each on its own Chrome"""
    sys.stdout.reconfigure(encoding="utf-8")
    fails = []
    for it in items:
        cur = name(it)
        if not picked(cur, words):
            continue
        t = _watch(limit, cur)
        b = launch(args)
        try:
            fails += fn(b, it) or []
            b.close()   # never after a crash: that is where it hung
        except Exception as e:   # noqa: BLE001
            fails.append(f"{cur}: crashed: {str(e).splitlines()[0][:200]}")
            print(fails[-1], flush=True)
        finally:
            t.cancel()
    return fails


def finish(fails, ok_msg):
    print("\n".join(fails) or ok_msg, flush=True)
    sys.stdout.flush(); sys.stderr.flush()
    os._exit(1 if fails else 0)


def guard(main, limit=900):
    """run main() (its return value or SystemExit is the exit code) under a watchdog; exit with os._exit"""
    t = _watch(limit, "the check")
    code = 1
    try:
        code = main()
    except SystemExit as e:
        code = e.code
    except BaseException:   # noqa: BLE001
        traceback.print_exc()
        code = 1
    t.cancel()
    sys.stdout.flush(); sys.stderr.flush()
    os._exit(code if isinstance(code, int) else (0 if code is None else 1))
