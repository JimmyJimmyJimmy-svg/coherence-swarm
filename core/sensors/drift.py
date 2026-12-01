#!/usr/bin/env python3
"""organism sensors drift [--days 7] [--no-file] — discipline-drift sensor over the walls each member writes.

For every member with at least ORGANISM_DRIFT_MIN_WALLS (default 3) walls written in the window, measures:
  anti_binder share  walls with a complete anti_binder (F-DRIFT-5); floor ORGANISM_DRIFT_AB_FLOOR (default 0.8)
  citation share     walls whose citations name a rule id (F-DRIFT-3); floor ORGANISM_DRIFT_CITE_FLOOR (default 0.5)
A member below a floor gets ONE open surprise per condition (key drift:<member>:<condition>; repeats raise its
count instead of filing again). When at least half of the measured members breach, the drift is organism-wide;
the report groups breaches by pipe, because correlated drift on one pipe points at the pipe, not the members.
Floors are fixed (not rolling) so a slow decline is caught. Constants are CONVENTIONS.
"""
from __future__ import annotations

import os
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
KIT = HERE.parents[1]
sys.path[:0] = [str(KIT / "lib"), str(KIT / "core" / "registry"), str(KIT / "core" / "pillars")]
import organism_common as oc  # noqa: E402
import reg  # noqa: E402
import pil  # noqa: E402
import surprise  # noqa: E402


def measure(root: Path, days: float) -> dict:
    per = defaultdict(lambda: {"n": 0, "ab": 0, "cite": 0})
    for ch, f, w in pil.iter_walls(root):
        if not isinstance(w, dict):
            continue
        age = pil.age_hours(w.get("created_at"))
        if age is None or age > days * 24:
            continue
        src = w.get("source") or ch.partition("-to-")[0]
        p = per[src]
        p["n"] += 1
        p["ab"] += pil.anti_binder_ok(w.get("anti_binder"))
        p["cite"] += any(pil.RULE_ID_RX.search(str(c)) for c in (w.get("citations") or []))
    return per


def main(argv: list[str]) -> int:
    if argv and argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    days = float(argv[argv.index("--days") + 1]) if "--days" in argv else 7.0
    min_n = int(os.environ.get("ORGANISM_DRIFT_MIN_WALLS", 3))
    ab_floor = float(os.environ.get("ORGANISM_DRIFT_AB_FLOOR", 0.8))
    cite_floor = float(os.environ.get("ORGANISM_DRIFT_CITE_FLOOR", 0.5))
    root = oc.org_root()
    r = reg.load(root)
    per = measure(root, days)
    measured, breaches = 0, []
    for mid, p in sorted(per.items()):
        m = reg.get(r, mid)
        if m is None or p["n"] < min_n:
            continue
        measured += 1
        ab, ci = p["ab"] / p["n"], p["cite"] / p["n"]
        conds = [c for c, bad in (("anti_binder", ab < ab_floor), ("citations", ci < cite_floor)) if bad]
        print(f"drift: {mid:<24} pipe={m['pipe']:<12} walls={p['n']:<4} anti_binder={ab:.2f} citations={ci:.2f}"
              f"{'  BREACH ' + ','.join(conds) if conds else ''}")
        for c in conds:
            breaches.append((mid, m["pipe"], c, ab if c == "anti_binder" else ci))
    wide = measured > 1 and len({b[0] for b in breaches}) * 2 >= measured
    by_pipe = defaultdict(set)
    for mid, pipe, _, _ in breaches:
        by_pipe[pipe].add(mid)
    if wide:
        print(f"drift: ORGANISM-WIDE ({len({b[0] for b in breaches})}/{measured} members); by pipe: "
              + ", ".join(f"{p}={sorted(v)}" for p, v in by_pipe.items()))
    if "--no-file" not in argv:
        for mid, pipe, cond, val in breaches:
            m = reg.get(r, mid)
            surprise.file_surprise(
                root, "root", f"{mid} ({pipe} pipe) wall {cond} share {val:.2f} below floor over {days:g} days"
                + (" — organism-wide, check the pipe" if wide else ""),
                "elevated" if (m.get("pipe_locked") or wide) else "routine", mid,
                {"statement": "treat the drop as noise", "why_rejected": "fixed floors exist so slow decline is caught",
                 "resurrection_condition": "the floor is shown to flag healthy members repeatedly"},
                citations=["SW-10: sensor on the boundary layer", "F-DRIFT-3", "F-DRIFT-5"],
                key=f"drift:{mid}:{cond}", desc=f"drift-{mid}-{cond.replace('_', '-')}"[:48])
    print(f"drift: {measured} member(s) measured, {len(breaches)} breach(es)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
