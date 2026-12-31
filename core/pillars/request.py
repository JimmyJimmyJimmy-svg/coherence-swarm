#!/usr/bin/env python3
"""organism request — what the owner asked for, and where it is now.

  organism request open "the owner's words"   record a request; prints its id (req-<utc_stamp>)
  organism request list [--all] [--json]      open requests, oldest first, and who each one waits on (--all: every one)
  organism request show <id> [--json]         its walls, sessions and loops in time order

A request is a wall from the owner to root (walls/owner-to-root/<stamp>_REQUEST.json), so it has the wall lifecycle:
`organism wall ack <id> --status ACCEPTED`, and COMPLETED with a --result when the owner has the answer.
Its id travels by itself: `organism water <member> --request <id>` starts a session for it, and every wall, patch,
loop and session started from there carries it. Work that answers another request's wall follows that wall instead
(`organism wall write --reply-to`).

"Waits on" is read from the walls: a PENDING, ACCEPTED, IN_PROGRESS or RETRY wall waits on its target; a FAILED or
ESCALATED one on its source, who must retry or take it up. With no such wall it is root's turn.
"""
from __future__ import annotations

import argparse
import fcntl
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "loops")]
import pil  # noqa: E402
from pil import oc  # noqa: E402
import loop  # noqa: E402
import sessions  # noqa: E402
import wall  # noqa: E402

ON_TARGET = {"PENDING", "ACCEPTED", "IN_PROGRESS", "RETRY"}
ON_SOURCE = {"FAILED", "ESCALATED"}
FINISHED = {"COMPLETED", "FAILED"}


def open_request(root: Path, text: str) -> str:
    if not text.strip():
        oc.die("a request needs the owner's words")
    if os.environ.get("ORGANISM_MEMBER", "root") != "root":
        oc.die(f"only root takes requests from the owner; you are {os.environ['ORGANISM_MEMBER']}: write a wall instead")
    lock = root / ".organism" / "run" / "requests.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    with open(lock, "w") as lk:      # two requests in one second must not share an id
        fcntl.flock(lk, fcntl.LOCK_EX)
        p = wall.write_wall(root, "owner", "root", "REQUEST", {"message": text.strip()},
                            ["F-CT-6: the owner's own words, so every brief can point back to them"],
                            {"statement": "keep the request in the chat with root",
                             "why_rejected": "work started for it could not be traced back to it",
                             "resurrection_condition": "root answers at once and starts no other member"})
        w = pil.read_json(p)
        w["request"] = "req-" + p.stem.replace("_REQUEST", "", 1)
        pil.write_json(p, w)
    return w["request"]


def is_opening(w) -> bool:
    m = pil.REQUEST_RX.match(str(w.get("request"))) if isinstance(w, dict) else None
    return bool(m) and w.get("id") == f"owner-to-root_{m[1]}_REQUEST{m[2] or ''}"


def waits_on(walls: list[dict]) -> list[dict]:
    out = []
    for w in walls:
        st = w.get("status")
        if is_opening(w) or st not in ON_TARGET | ON_SOURCE:
            continue
        out.append({"member": w.get("target") if st in ON_TARGET else w.get("source"), "wall": w.get("id"),
                    "type": w.get("type"), "status": st, "since": w.get("updated_at") or w.get("created_at")})
    return sorted(out, key=lambda x: x["since"] or "")


def started(root: Path, rid: str | None = None) -> list[dict]:
    """Sessions started for a request (or for any), from logs/water_audit.jsonl; `live` is checked on the process."""
    f = root / "logs" / "water_audit.jsonl"
    live = {(e.get("log"), e.get("pid")) for e in sessions.alive(root)}
    out: dict[tuple, dict] = {}
    for line in (f.read_text(encoding="utf-8", errors="replace").splitlines() if f.exists() else []):
        try:
            e = json.loads(line)
        except ValueError:
            continue
        key = (e.get("log"), e.get("pid"))
        if e.get("event") == "launched" and e.get("request") and rid in (None, e["request"]):
            out[key] = {"at": e["ts"], "member": e["member"], "request": e["request"], "pipe": e.get("pipe"),
                             "log": e["log"], "live": key in live, "rc": None}
        elif e.get("event") == "exited" and key in out:
            out[key]["rc"] = e.get("rc")
    return list(out.values())


def summary(w: dict, walls: list[dict], sess: list[dict], loops: list[dict]) -> dict:
    rid, done = w["request"], w.get("status") in FINISHED
    mine = [x for x in walls if x.get("request") == rid]
    roots_turn = {"member": "root", "wall": w["id"], "type": "REQUEST", "status": w.get("status"),
                  "since": w.get("updated_at") or w["created_at"]}
    ball = [] if done else waits_on(mine) or [roots_turn]
    return {"id": rid, "text": (w.get("payload") or {}).get("message", ""), "status": w.get("status"),
            "opened_at": w["created_at"], "age_h": pil.age_hours(w["created_at"]), "result": w.get("result"),
            "waits_on": ball, "live_sessions": sorted({s["member"] for s in sess if s["live"] and s["request"] == rid}),
            "loops": [{k: x.get(k) for k in ("member", "id", "lap", "limit", "left", "verdict", "at_limit")}
                      for x in loops if x.get("request") == rid]}


def listing(root: Path, everything: bool = False) -> list[dict]:
    walls = [w for _, _, w in pil.iter_walls(root, pruned=everything) if isinstance(w, dict) and w.get("request")]
    sess, loops = started(root), loop.all_loops(root)
    rows = [summary(w, walls, sess, loops) for w in walls if is_opening(w)]
    return sorted((r for r in rows if everything or r["status"] not in FINISHED), key=lambda r: (r["opened_at"], len(r["id"]), r["id"]))


def show(root: Path, rid: str) -> dict:
    p = pil.find_wall(root, rid) if pil.REQUEST_RX.match(rid) else None
    w = pil.read_json(p) if p else None
    if not is_opening(w):
        oc.die(f"unknown request '{rid}' (organism request list --all)")
    walls = [(f, x) for _, f, x in pil.iter_walls(root, pruned=True)
             if isinstance(x, dict) and x.get("request") == rid]
    sess, loops = started(root, rid), [x for x in loop.all_loops(root, closed=True) if x.get("request") == rid]
    out = summary(w, [x for _, x in walls], sess, loops)
    out["walls"] = sorted(({"at": x.get("created_at"), "id": x.get("id"), "source": x.get("source"),
                            "target": x.get("target"), "type": x.get("type"), "status": x.get("status"),
                            "in_reply_to": x.get("in_reply_to"), "file": str(f.relative_to(root))} for f, x in walls),
                          key=lambda x: x["at"] or "")
    out["sessions"] = sess
    out["loops"] = loops
    return out


def _ball(r: dict) -> str:
    return ", ".join(f"{b['member']} ({b['type']} {b['status']}, {pil.age_hours(b['since'])}h)" for b in r["waits_on"])


def _print(r: dict) -> None:
    text = " ".join(r["text"].split())
    print(f"{r['id']}  {r['status']}  opened {r['age_h']}h ago\n  \"{text[:200]}{'…' if len(text) > 200 else ''}\"")
    if r["waits_on"]:
        print(f"  waits on: {_ball(r)}")
    if r["live_sessions"]:
        print(f"  working now: {', '.join(r['live_sessions'])}")
    if r["result"]:
        print(f"  result: {r['result']}")


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0 if argv else 2
    root = oc.org_root()
    cmd, rest = argv[0], argv[1:]
    ap = argparse.ArgumentParser(prog=f"organism request {cmd}")
    if cmd == "open":
        ap.add_argument("text", nargs="+")
        print(open_request(root, " ".join(ap.parse_args(rest).text)))
        return 0
    if cmd == "list":
        ap.add_argument("--all", action="store_true")
        ap.add_argument("--json", action="store_true")
        a = ap.parse_args(rest)
        rows = listing(root, a.all)
        if a.json:
            print(json.dumps(rows, indent=2, ensure_ascii=False))
            return 0
        for r in rows:
            _print(r)
        print(f"requests: {len(rows)}{'' if a.all else ' open'}")
        return 0
    if cmd == "show":
        ap.add_argument("id")
        ap.add_argument("--json", action="store_true")
        a = ap.parse_args(rest)
        r = show(root, a.id)
        if a.json:
            print(json.dumps(r, indent=2, ensure_ascii=False))
            return 0
        _print(r)
        rows = [(w["at"], f"wall     {w['source']} -> {w['target']}  {w['type']}  {w['status']}"
                          + (f"  (answers {w['in_reply_to']})" if w["in_reply_to"] else "")) for w in r["walls"]]
        rows += [(s["at"], f"session  {s['member']}  {s['pipe']}  " + ("live" if s["live"] else "ended" if s["rc"] is None
                                                                       else f"exit {s['rc']}")) for s in r["sessions"]]
        rows += [(x["opened_at"], f"loop     {x['member']}  {loop.line(x)}") for x in r["loops"]]
        for at, text in sorted(rows, key=lambda x: x[0] or ""):
            print(f"  {at}  {text}")
        return 0
    if cmd == "pick":        # used by water.sh: the id a new session should carry, or nothing
        print(pil.pick_request(root, rest[0] if rest else None) or "")
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
