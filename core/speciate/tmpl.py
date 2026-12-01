"""tmpl.py — fill `{{NAME}}` placeholders in a toolkit template. Unknown or unfilled placeholders are an error."""
from __future__ import annotations

import re
from pathlib import Path

KIT = Path(__file__).resolve().parents[2]
_RX = re.compile(r"\{\{([A-Z_]+)\}\}")


def fill(text: str, values: dict) -> str:
    missing = sorted({m for m in _RX.findall(text) if m not in values})
    if missing:
        raise KeyError(f"template placeholders without a value: {', '.join(missing)}")
    return _RX.sub(lambda m: str(values[m.group(1)]), text)


def render(name: str, values: dict) -> str:
    return fill((KIT / "templates" / name).read_text(encoding="utf-8"), values)
