#!/usr/bin/env python3
"""organism refresh [walls|patches|surprises|archive] — rebuild the dashboards (all four by default).

  walls/state.json      counts by status, per channel (pending, oldest pending age, last write), per member
                        (inbound pending, sent), malformed walls, reply fraction
  patches/state.json    bundles by status
  surprises/state.json  open surprises critical -> elevated -> routine, 7-day arrival vs integration rate (SW-4)
  archive/state.json    per member: snapshot count, first / latest snapshot, lines added / removed, rule citations
Every dashboard carries generated_at so a stale one is visible (SW-10).
"""
from __future__ import annotations

import json
import statistics
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pil  # noqa: E402
from pil import oc  # noqa: E402


def walls_state(root: Path) -> dict:
    by_status, channels, members, malformed = Counter(), {}, {}, []
    pairs = set()
    for ch, f, w in pil.iter_walls(root):
        src, _, dst = ch.partition("-to-")
        pairs.add((src, dst))
        c = channels.setdefault(ch, {"files": 0, "pending": 0, "oldest_pending_h": None, "last_write": None})
        c["files"] += 1
        if pil.wall_problems(w):
            malformed.append(str(f.relative_to(root)))
        if not isinstance(w, dict):
            continue
        st = w.get("status", "?")
        by_status[st] += 1
        created = w.get("created_at")
        if created and (c["last_write"] is None or created > c["last_write"]):
            c["last_write"] = created
        if st in ("PENDING", "RETRY"):
            c["pending"] += 1
            age = pil.age_hours(created)
            if age is not None and (c["oldest_pending_h"] is None or age > c["oldest_pending_h"]):
                c["oldest_pending_h"] = age
            members.setdefault(dst, {"inbound_pending": 0, "sent": 0})["inbound_pending"] += 1
        members.setdefault(src, {"inbound_pending": 0, "sent": 0})["sent"] += 1
    replied = sum(1 for s, d in pairs if (d, s) in pairs)
    return {"generated_at": oc.utc_now(), "total": sum(by_status.values()), "by_status": dict(by_status),
            "channels": channels, "members": members, "malformed": malformed,
            "reply_fraction": round(replied / len(pairs), 3) if pairs else None}


def patches_state(root: Path) -> dict:
    import patch
    rows = [{"bundle": str(d.relative_to(root)), "status": m.get("status"), "source": m.get("source"),
             "target": m.get("target"), "created_at": m.get("created_at")} for d, m in patch.bundles(root, True)]
    return {"generated_at": oc.utc_now(), "by_status": dict(Counter(r["status"] for r in rows)), "bundles": rows}


def surprises_state(root: Path) -> dict:
    import surprise
    rows, arrivals, integrated, ages = [], 0, 0, []
    for f, s in surprise.iter_surprises(root):
        age = pil.age_hours(s.get("created_at")) or 0
        if age <= 24 * 7:
            arrivals += 1
        for h in s.get("history", []):
            ha = pil.age_hours(h.get("at"))
            if h.get("status") == "INTEGRATED" and ha is not None and ha <= 24 * 7:
                integrated += 1
        if s.get("status") in surprise.OPEN:
            ages.append(age)
            rows.append({"file": str(f.relative_to(root)), "urgency": s.get("urgency"), "status": s.get("status"),
                         "originator": s.get("originator"), "count": s.get("count", 1), "age_h": age,
                         "direction": s.get("payload", {}).get("disturbance_direction", "")[:200]})
    rank = {u: i for i, u in enumerate(reversed(pil.URGENCY))}
    rows.sort(key=lambda r: (rank.get(r["urgency"], 9), -r["age_h"]))
    return {"generated_at": oc.utc_now(), "open": len(rows),
            "open_by_urgency": dict(Counter(r["urgency"] for r in rows)),
            "median_open_age_h": round(statistics.median(ages), 1) if ages else None,
            "arrivals_7d": arrivals, "integrated_7d": integrated,
            "sw4_integrating": integrated >= arrivals or not rows, "items": rows}


def archive_state(root: Path) -> dict:
    per = {}
    idx = root / "archive" / "index.jsonl"
    for line in (idx.read_text().splitlines() if idx.exists() else []):
        try:
            e = json.loads(line)
        except ValueError:
            continue
        p = per.setdefault(e["member"], {"snapshot_count": 0, "first_snapshot": e["stamp"], "latest_snapshot": None,
                                         "lines_added": 0, "lines_removed": 0, "rule_citations": 0})
        p["snapshot_count"] += 1
        p["latest_snapshot"] = e["stamp"]
        p["lines_added"] += e.get("lines_added", 0)
        p["lines_removed"] += e.get("lines_removed", 0)
        p["rule_citations"] = e.get("rule_citations", 0)
    top = sorted(per, key=lambda k: -(per[k]["lines_added"] + per[k]["lines_removed"]))[:10]
    return {"generated_at": oc.utc_now(), "members": per, "velocity_top10": top}


BUILD = {"walls": walls_state, "patches": patches_state, "surprises": surprises_state, "archive": archive_state}


def refresh_all(root: Path, which=None) -> None:
    for k in which or BUILD:
        (root / k).mkdir(exist_ok=True)
        pil.write_json(root / k / "state.json", BUILD[k](root))


def main(argv: list[str]) -> int:
    if argv and argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    which = [a for a in argv if a in BUILD] or None
    bad = [a for a in argv if a not in BUILD]
    if bad:
        oc.die(f"unknown dashboard(s): {bad}")
    root = oc.org_root()
    refresh_all(root, which)
    for k in which or BUILD:
        print(f"refresh: {k}/state.json")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
