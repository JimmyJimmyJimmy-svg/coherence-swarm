#!/usr/bin/env python3
"""organism prune [--days 7] [--dry-run] — keep the live channels small enough to read (SW-9).

Moves (never deletes) walls whose status is COMPLETED or FAILED and that have not changed for --days days, and
delivered URGENT copies in walls/consumed/ older than --days, into walls/.pruned/<YYYY-MM>/<channel>/.
"""
from __future__ import annotations

import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pil  # noqa: E402
from pil import oc  # noqa: E402


def prune(root: Path, days: float, dry: bool) -> list[Path]:
    cutoff = time.time() - days * 86400
    month = time.strftime("%Y-%m", time.gmtime())
    moved = []
    targets = []
    for ch, f, w in pil.iter_walls(root):
        if isinstance(w, dict) and w.get("status") in ("COMPLETED", "FAILED") and f.stat().st_mtime < cutoff:
            targets.append((ch, f))
    cons = root / "walls" / "consumed"
    for f in (cons.glob("*.json") if cons.is_dir() else []):
        if f.stat().st_mtime < cutoff:
            targets.append(("consumed", f))
    for ch, f in targets:
        dest = root / "walls" / ".pruned" / month / ch / f.name
        moved.append(dest)
        if not dry:
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(f), dest)
    return moved


def main(argv: list[str]) -> int:
    if argv and argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    days = float(argv[argv.index("--days") + 1]) if "--days" in argv else 7.0
    dry = "--dry-run" in argv
    root = oc.org_root()
    moved = prune(root, days, dry)
    for m in moved:
        print(f"prune: {'would move' if dry else 'moved'} -> {m.relative_to(root)}")
    print(f"prune: {len(moved)} file(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
