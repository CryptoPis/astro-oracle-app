"""Dead CSS in the room's stylesheet (dev tool): a rule whose every selector names a class or an id that no script or
markup uses any more is reported, or removed with --write. Classes and ids inside :is() / :not() / :where() never decide
(the selector stays); @media blocks left empty go; @keyframes that nothing names go.

    python -m scripts.css_prune            # report
    python -m scripts.css_prune --write    # rewrite static/chamber/chamber.css
    python -m scripts.css_prune --app [--write]   # the same for the app's own <style> in frontend/app.html
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSS = ROOT / "static" / "chamber" / "chamber.css"


def sources():
    app = (ROOT / "frontend" / "app.html").read_text(encoding="utf-8")
    app = re.sub(r"<style>.*?</style>", "", app, flags=re.S)   # its own CSS proves nothing
    js = "".join(p.read_text(encoding="utf-8") for p in (ROOT / "static" / "chamber").glob("*.js"))
    return app + js


def words(text):
    return set(re.findall(r"[A-Za-z_][\w-]*", text))


def blocks(s):
    """Top-level items: (prelude, body or None, raw)."""
    out, i, n = [], 0, len(s)
    while i < n:
        if s.startswith("/*", i):
            j = s.index("*/", i) + 2; out.append(("comment", None, s[i:j])); i = j; continue
        if s[i].isspace():
            j = i
            while j < n and s[j].isspace(): j += 1
            out.append(("ws", None, s[i:j])); i = j; continue
        j = s.find("{", i)
        semi = s.find(";", i)
        if semi != -1 and (j == -1 or semi < j):   # @import, @charset
            out.append(("stmt", None, s[i:semi + 1])); i = semi + 1; continue
        depth, k = 0, j
        while True:
            if s.startswith("/*", k):
                k = s.index("*/", k) + 2; continue
            c = s[k]
            if c == "{": depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0: break
            k += 1
        out.append((s[i:j], s[j + 1:k], s[i:k + 1])); i = k + 1
    return out


def split_selectors(prelude):
    parts, depth, cur = [], 0, ""
    for c in prelude:
        if c in "([": depth += 1
        elif c in ")]": depth -= 1
        if c == "," and depth == 0:
            parts.append(cur); cur = ""
        else:
            cur += c
    parts.append(cur)
    return parts


def outside_parens(sel):
    out, depth = "", 0
    for c in sel:
        if c in "([": depth += 1
        elif c in ")]": depth -= 1
        elif depth == 0: out += c
    return out


PREFIXES = set()   # classes made at run time: "t2-hand g-" + h.g, `x2 x2-${name}`


def dead_selector(sel, live):
    plain = re.sub(r"::?[\w-]+", "", outside_parens(sel))   # pseudo names are not classes
    names = re.findall(r"[.#]([A-Za-z_][\w-]*)", plain)
    return any(n not in live and not any(n.startswith(p) for p in PREFIXES) for n in names)


def prune(css, live, removed):
    out = []
    for prelude, body, raw in blocks(css):
        if body is None:
            out.append(raw); continue
        p = prelude.strip()
        if p.startswith("@media") or p.startswith("@supports"):
            inner = prune(body, live, removed)
            if inner.strip():
                out.append(f"{prelude}{{{inner}}}")
            else:
                removed.append(p)
            continue
        if p.startswith("@"):
            out.append(raw); continue
        sels = split_selectors(prelude)
        keep = [x for x in sels if not dead_selector(x, live)]
        if not keep:
            removed.append(p); continue
        if len(keep) < len(sels):
            removed.extend(x.strip() for x in sels if x not in keep)
            lead = prelude[:len(prelude) - len(prelude.lstrip())]
            out.append(lead + ", ".join(x.strip() for x in keep) + " {" + body + "}")
        else:
            out.append(raw)
    return "".join(out)


def drop_keyframes(css, js, removed):
    used = set(re.findall(r"animation(?:-name)?\s*:\s*([^;}]+)", css))
    used_names = words(" ".join(used)) | words(js)
    def keep(m):
        if m.group(1) in used_names: return m.group(0)
        removed.append("@keyframes " + m.group(1)); return ""
    return re.sub(r"@keyframes ([\w-]+) \{(?:[^{}]*\{[^{}]*\})*[^{}]*\}\n?", keep, css)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    src = sources(); live = words(src)
    PREFIXES.update(re.findall(r"([A-Za-z][\w-]*-)(?:[\"']\s*\+|\$\{)", src))
    print("made at run time:", sorted(PREFIXES))
    app_mode = "--app" in sys.argv   # the app's own <style> block in frontend/app.html
    page = (ROOT / "frontend" / "app.html").read_text(encoding="utf-8") if app_mode else None
    if app_mode:
        i = page.index("<style>") + len("<style>"); j = page.index("</style>", i); css = page[i:j]
    else:
        css = CSS.read_text(encoding="utf-8")
    removed = []
    new = prune(css, live, removed)
    new = drop_keyframes(new, src, removed)
    new = re.sub(r"\n{3,}", "\n\n", new)
    for r in removed:
        print("-", r[:150])
    print(f"{len(removed)} selectors/rules; {len(css)} -> {len(new)} bytes")
    if "--write" in sys.argv:
        if app_mode:
            (ROOT / "frontend" / "app.html").write_text(page[:i] + new + page[j:], encoding="utf-8", newline="")
        else:
            CSS.write_text(new, encoding="utf-8", newline="")


if __name__ == "__main__":
    main()
