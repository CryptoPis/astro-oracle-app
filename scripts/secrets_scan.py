"""Scans tracked files for key-like strings. Prints file:line and the TYPE only, never the value.

    python -m scripts.secrets_scan          # exit 1 if anything is found
A line that ends with `# secrets-ok` (or contains `secrets-ok`) is ignored: use it for deliberate fake values.
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PATTERNS = {
    "groq key": re.compile(r"\bgsk_[A-Za-z0-9]{20,}"),
    "telegram bot token": re.compile(r"\b\d{8,10}:[A-Za-z0-9_-]{35}\b"),
    "database url with password": re.compile(r"postgres(?:ql)?(?:\+\w+)?://[^:\s/'\"]+:(?!(?:pass|password|PASSWORD|x+|\*+|•+|<)[^\w]*@)[^@\s'\"]{3,}@"),
    "openai/anthropic style key": re.compile(r"\bsk-[A-Za-z0-9_-]{20,}"),
    "aws access key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "private key block": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "hard-coded secret": re.compile(r"""(?i)\b(?:secret|token|api[_-]?key|password)\w*\s*[=:]\s*['"][A-Za-z0-9_\-/+=]{20,}['"]"""),
}
SKIP_SUFFIX = {".png", ".jpg", ".jpeg", ".webp", ".mp4", ".webm", ".m4a", ".mp3", ".ogg", ".woff", ".woff2", ".ttf", ".ico", ".gif", ".dump"}


def tracked_files() -> list[Path]:
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return [ROOT / p for p in out.splitlines() if p]


def scan() -> list[tuple[str, int, str]]:
    found = []
    for path in tracked_files():
        if path.suffix.lower() in SKIP_SUFFIX or not path.is_file() or path.stat().st_size > 3_000_000:
            continue
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except (UnicodeDecodeError, OSError):
            continue
        for n, line in enumerate(lines, 1):
            if "secrets-ok" in line:
                continue
            for kind, rx in PATTERNS.items():
                if rx.search(line):
                    found.append((path.relative_to(ROOT).as_posix(), n, kind))
    return found


def main() -> int:
    hits = scan()
    for f, n, kind in hits:
        print(f"{f}:{n}: {kind}")
    print(f"{len(hits)} suspicious line(s)")
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main())
