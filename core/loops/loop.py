#!/usr/bin/env python3
"""organism loop — work that goes round: give it a limit, record every lap, see whether it is getting anywhere.

  organism loop open <id> --waits-for "what ends it" --deadline 90m|6h|2d|<UTC time>
                          --on-success "..." --on-failure "..." --on-timeout "..."
                          [--measure "what you count"] [--limit 5] [--left N] [--item NAME ...] [--request ID|none]
  organism loop lap <id> [--left N] [--item NAME ...] [--note "..."]     exit 4: the limit is reached, stop and escalate
  organism loop close <id> --outcome success|failure|timeout|stopped [--note "..."]
  organism loop list [--member M] [--all] [--json]                       the ones that need a decision come first
  organism loop show <id> [--member M] [--json]

--left is how much is still open, counted the same way every lap; 0 means done. --item names what is open (repeat it;
use the same name every lap). Give --left and --item to `open` too: that is the starting point.

Verdicts, from the laps:
  closer      a new lowest count within the last ORGANISM_LOOP_STALL_LAPS laps (default 2)
  stalled     no new lowest count in those laps
  circling    stalled, and something that had been fixed is open again
  early       too few laps to tell          unmeasured  no count to judge by          done  nothing left
A count alone cannot show circling: it is one number per lap, and its changes say nothing about cycles (F-CT-15). So
"circling" is only reported when a named item comes back; without --item a loop that goes nowhere reads "stalled".

From 75% of the month's spend limit on, a member opens no new loops (exit 5; organism spend show).

A member records only its own loops ($ORGANISM_MEMBER, or --member outside a session), at most 5 open at a time. The
record is .swarms/loops.jsonl, append-only; `active_loops` in .swarms/state.json is rewritten from it, so do not edit
those entries by hand. Limits and thresholds are CONVENTIONS.
"""
from __future__ import annotations

import argparse
import fcntl
import json
import math
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "pillars"), str(HERE.parent / "spend")]
import pil  # noqa: E402
from pil import oc  # noqa: E402
import reg  # noqa: E402
import spend  # noqa: E402

MAX_OPEN = 5
OUTCOMES = ("success", "failure", "timeout", "stopped")
FIELDS = ("waits_for", "deadline", "on_success", "on_failure", "on_timeout", "measure", "limit", "request")


# --- reading ---

def judge(laps: list[dict], measured: bool) -> tuple[str, list[str]]:
    """(verdict, items that were fixed and are open again)."""
    if not measured:
        return "unmeasured", []
    seen = [x for x in laps if x.get("left") is not None]
    if seen and seen[-1]["left"] == 0:
        return "done", []
    try:
        window = max(1, int(os.environ.get("ORGANISM_LOOP_STALL_LAPS", 2)))
    except ValueError:
        window = 2
    if len(seen) >= 2 and min(x["left"] for x in seen[-window:]) < min(x["left"] for x in seen[:-window] or seen[:1]):
        return "closer", []
    if len(seen) <= window:
        return "early", []
    back = []
    for c in range(len(seen) - window, len(seen)):
        for item in seen[c].get("items") or []:
            # fixed = missing from a lap that named everything still open, after an earlier lap had it
            gone = [b for b in range(1, c) if len(seen[b].get("items") or []) >= seen[b]["left"]
                    and item not in (seen[b].get("items") or [])]
            if item not in back and any(item in (seen[a].get("items") or []) for b in gone for a in range(b)):
                back.append(item)
    return ("circling" if back else "stalled"), back


def _derive(x: dict) -> dict:
    laps = x["laps"]
    x["lap"] = max((l["lap"] for l in laps), default=0)
    x["left"] = laps[-1]["left"] if laps else None
    x["verdict"], x["back"] = judge(laps, bool(x.get("measure")))
    x["at_limit"] = bool(x.get("limit")) and x["lap"] >= x["limit"] and x["verdict"] != "done"
    return x


def read_log(d: Path) -> list[dict]:
    """Every loop ever recorded in a member's directory, oldest first, rebuilt from .swarms/loops.jsonl."""
    f, out = d / ".swarms" / "loops.jsonl", []
    current: dict[str, dict] = {}
    for line in (f.read_text(encoding="utf-8", errors="replace").splitlines() if f.exists() else []):
        try:
            e = json.loads(line)
            kind, lid = e["event"], e["loop"]
        except (ValueError, KeyError, TypeError):
            continue
        if kind == "open":
            current[lid] = {"id": lid, **{k: e.get(k) for k in FIELDS}, "opened_at": e["at"], "laps": [],
                            "status": "open", "outcome": None, "closed_at": None}
            out.append(current[lid])
        x = current.get(lid)
        if x is None:
            continue
        if kind == "lap" or (kind == "open" and e.get("left") is not None):
            n = 0 if kind == "open" else 1 + max((l["lap"] for l in x["laps"]), default=0)
            x["laps"].append({"lap": n, "at": e["at"], "left": e.get("left"), "items": e.get("items"),
                              **({"note": e["note"]} if e.get("note") else {})})
        elif kind == "close":
            x.update(status="closed", outcome=e.get("outcome"), closed_at=e["at"], close_note=e.get("note"))
            current.pop(lid)
    return [_derive(x) for x in out]


def by_hand(d: Path, recorded: list[dict]) -> list:
    """active_loops entries that this tool did not write (older organisms, or edited in by hand)."""
    st = pil.read_json(d / ".swarms" / "state.json")
    ids = {x["id"] for x in recorded}
    have = st.get("active_loops") if isinstance(st, dict) else None
    return [x for x in (have if isinstance(have, list) else []) if not (isinstance(x, dict) and x.get("id") in ids)]


def overdue(x: dict) -> bool:
    t = pil.parse_ts(x.get("deadline")) if isinstance(x.get("deadline"), str) else None
    return x["status"] == "open" and t is not None and t < datetime.now(timezone.utc)


def rank(x: dict) -> int:
    return 9 if x["status"] == "closed" else 0 if x["at_limit"] else {"circling": 1, "stalled": 2}.get(
        x["verdict"], 3 if x["overdue"] else 4)


def all_loops(root: Path, member: str | None = None, closed: bool = False) -> list[dict]:
    out = []
    for m in reg.load(root)["members"]:
        if member not in (None, m["id"]) or (m.get("status") == "RETIRED" and not closed):
            continue
        d = reg.member_dir(root, m)
        log = read_log(d)
        rows = [x for x in log if closed or x["status"] == "open"]
        for h in by_hand(d, log):
            h = h if isinstance(h, dict) else {"id": str(h)}
            rows.append(_derive({"id": str(h.get("id") or "(no id)"), **{k: h.get(k) for k in FIELDS}, "measure": None,
                                 "limit": None, "opened_at": h.get("opened_at"), "laps": [], "status": "open",
                                 "outcome": None, "closed_at": None, "by_hand": True}))
        for x in rows:
            x["member"], x["overdue"] = m["id"], overdue(x)
            out.append(x)
    return sorted(out, key=rank)


def line(x: dict) -> str:
    s = f"{x['id']}  lap {x['lap']}{' of ' + str(x['limit']) if x.get('limit') else ''}"
    if x["left"] is not None:
        s += f", {x['left']} left" + (f" ({x['measure']})" if x.get("measure") else "")
    s += f": {x['verdict']}" + (f", {', '.join(x['back'])} came back" if x["back"] else "")
    if x["status"] == "closed":
        return s + f"; closed, {x['outcome']}"
    return s + ("; LIMIT REACHED" if x["at_limit"] else "") + ("; past its deadline" if overdue(x) else "")


# --- writing ---

def _number(s: str):
    try:
        v = float(s)
    except ValueError:
        v = -1.0
    if not math.isfinite(v) or v < 0:
        raise argparse.ArgumentTypeError(f"{s!r} is not a count of what is left (0 or more)")
    return int(v) if v == int(v) else v


def _reading(left, items: list[str] | None) -> tuple:
    names = []
    for i in items or []:
        n = re.sub(r"[^a-z0-9]+", "-", i.lower()).strip("-")
        if n and n not in names:
            names.append(n)
    if left is None:
        left = len(names) if names else None
    elif names and left < len(names):
        oc.die(f"--left {left} but {len(names)} items named as open")
    return left, (names if names or left == 0 else None)


def _deadline(s: str) -> str:
    m = re.fullmatch(r"(\d{1,5})([mhd])", s)
    now = datetime.now(timezone.utc)
    t = now + timedelta(minutes=int(m[1]) * {"m": 1, "h": 60, "d": 1440}[m[2]]) if m else pil.parse_ts(s)
    if t is None:
        oc.die(f"--deadline {s!r}: use 90m, 6h, 2d or a UTC time like 2026-01-31T18:00:00Z")
    if t <= now:
        oc.die(f"--deadline {s} is already past")
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def _writer(root: Path, given: str | None) -> dict:
    me = os.environ.get("ORGANISM_MEMBER")
    if me and given and me != given:
        oc.die(f"a member records only its own loops (you are {me}); write a wall to {given}")
    if not (me or given):
        oc.die("whose loop? pass --member (inside a session it is known)")
    return reg.must_get(reg.load(root), given or me)


def record(root: Path, m: dict, event: dict, check) -> dict:
    """Append one event under a lock (check(open loops, all loops) may refuse it), then rewrite active_loops."""
    d = reg.member_dir(root, m)
    lock = root / ".organism" / "run" / "loops.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    with open(lock, "w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        log = read_log(d)
        check({x["id"]: x for x in log if x["status"] == "open"}, by_hand(d, log))
        f = d / ".swarms" / "loops.jsonl"
        f.parent.mkdir(parents=True, exist_ok=True)
        torn = f.exists() and f.stat().st_size > 0 and not f.read_bytes().endswith(b"\n")
        with open(f, "a", encoding="utf-8") as fh:      # a crash mid-write costs that line, not the next one
            fh.write(("\n" if torn else "") + json.dumps({"at": oc.utc_now(), **event}, ensure_ascii=False) + "\n")
        log = read_log(d)
        sp = d / ".swarms" / "state.json"
        st = pil.read_json(sp)
        if isinstance(st, dict):
            st["active_loops"] = by_hand(d, log) + [x for x in log if x["status"] == "open"]
            st["updated_at"] = oc.utc_now()
            pil.write_json(sp, st)
        else:
            oc.log(f"{sp} is not readable JSON: recorded in loops.jsonl only")
    return next(x for x in reversed(log) if x["id"] == event["loop"])


def _must_be_open(lid: str, extra=None):
    def check(open_, hand):
        if lid not in open_:
            oc.die(f"no open loop '{lid}' (open: {', '.join(open_) or 'none'})")
        if extra:
            extra(open_[lid])
    return check


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0 if argv else 2
    cmd, rest = argv[0], argv[1:]
    if cmd not in ("open", "lap", "close", "list", "show"):
        print(__doc__, file=sys.stderr)
        return 2
    ap = argparse.ArgumentParser(prog=f"organism loop {cmd}")
    if cmd != "list":
        ap.add_argument("id")
    ap.add_argument("--member")
    if cmd in ("list", "show"):
        ap.add_argument("--json", action="store_true")
    if cmd == "list":
        ap.add_argument("--all", action="store_true")
    if cmd in ("open", "lap"):
        ap.add_argument("--left", type=_number)
        ap.add_argument("--item", action="append")
    if cmd in ("lap", "close"):
        ap.add_argument("--note")
    if cmd == "close":
        ap.add_argument("--outcome", required=True, choices=OUTCOMES)
    if cmd == "open":
        for f in ("--waits-for", "--deadline", "--on-success", "--on-failure", "--on-timeout"):
            ap.add_argument(f, required=True)
        ap.add_argument("--measure")
        ap.add_argument("--limit", type=int, default=5)
        ap.add_argument("--request")
    a = ap.parse_args(rest)
    root = oc.org_root()

    if cmd == "list":
        if a.member:
            reg.must_get(reg.load(root), a.member)
        rows = all_loops(root, a.member, a.all)
        if a.json:
            print(json.dumps(rows, indent=2, ensure_ascii=False))
            return 0
        for x in rows:
            print(f"{x['member']:<24} {line(x)}")
        print(f"loops: {len(rows)}{'' if a.all else ' open'}")
        return 0
    if cmd == "show":
        hits = [x for x in all_loops(root, a.member or os.environ.get("ORGANISM_MEMBER"), True) if x["id"] == a.id]
        if not hits:
            oc.die(f"no loop '{a.id}'" + ("" if a.member else " (another member's? pass --member)"))
        if a.json:
            print(json.dumps(hits, indent=2, ensure_ascii=False))
            return 0
        for x in hits:
            print(f"{x['member']}  {line(x)}\n  waits for: {x['waits_for']}   deadline: {x['deadline']}"
                  + (f"   request: {x['request']}" if x.get("request") else ""))
            for l in x["laps"]:
                print(f"  {'start' if l['lap'] == 0 else 'lap ' + str(l['lap']):<7} {l['at']}  "
                      f"{'-' if l['left'] is None else l['left']} left"
                      + (f"  [{', '.join(l['items'])}]" if l.get("items") else "")
                      + (f"  {l['note']}" if l.get("note") else ""))
        return 0

    m = _writer(root, a.member)
    if cmd == "open":
        if not pil.DESC_RX.match(a.id):
            oc.die("a loop id is a short lowercase slug")
        blank = [f for f in ("waits_for", "on_success", "on_failure", "on_timeout") if not getattr(a, f).strip()]
        if blank:
            oc.die(f"--{blank[0].replace('_', '-')} is empty")
        if os.environ.get("ORGANISM_MEMBER") and (share := spend.Book(root).share()) >= spend.CONSERVE:
            oc.die(f"{share:.0%} of this month's spend limit is used: open no new loops, close the open ones", 5)
        if a.limit < 1:
            oc.die("--limit must be at least 1")
        left, items = _reading(a.left, a.item)
        if left is not None and not a.measure:
            oc.die("--left and --item need --measure: say what is being counted")
        if left == 0:
            oc.die("nothing is left: there is no loop to open")
        event = {"event": "open", "loop": a.id, "waits_for": a.waits_for, "deadline": _deadline(a.deadline),
                 "on_success": a.on_success, "on_failure": a.on_failure, "on_timeout": a.on_timeout,
                 "measure": a.measure, "limit": a.limit, "request": pil.pick_request(root, a.request),
                 "left": left, "items": items}

        def room(open_, hand):
            if a.id in open_ or any(isinstance(h, dict) and h.get("id") == a.id for h in hand):
                oc.die(f"loop '{a.id}' is already open")
            if len(open_) + len(hand) >= MAX_OPEN:
                oc.die(f"{MAX_OPEN} loops are open already: close one first")
        print(line(record(root, m, event, room)))
        return 0
    if cmd == "lap":
        left, items = _reading(a.left, a.item)

        def countable(x):
            if x["measure"] and left is None:
                oc.die(f"this loop counts {x['measure']!r}: pass --left N (or name what is open with --item)")
            if left is not None and not x["measure"]:
                oc.die("this loop was opened without --measure, so a count means nothing here: leave out --left and --item")
        x = record(root, m, {"event": "lap", "loop": a.id, "left": left, "items": items, "note": a.note},
                   _must_be_open(a.id, countable))
        print(line(x))
        if x["verdict"] == "done":
            print(f"  on success: {x['on_success']}  (then: organism loop close {a.id} --outcome success)")
        if x["at_limit"]:
            print(f"  stop here. on failure: {x['on_failure']}\n  (then: organism loop close {a.id} --outcome failure)")
            return 4
        return 0

    def honest(x):
        if a.outcome == "success" and x["measure"] and x["verdict"] != "done":
            oc.die("success needs a lap with 0 left"
                   + (f"; the last one had {x['left']}" if x["left"] is not None else "")
                   + ". Record that lap, or close it as stopped (F-CT-12)")
    print(line(record(root, m, {"event": "close", "loop": a.id, "outcome": a.outcome, "note": a.note},
                      _must_be_open(a.id, honest))))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
