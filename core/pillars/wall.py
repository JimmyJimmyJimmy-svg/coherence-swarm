#!/usr/bin/env python3
"""organism wall — routine handoffs between members (walls/<from>-to-<to>/<utc_stamp>_<TYPE>.json).

  organism wall write --from A --to B --type TYPE --cite "F-CT-12: ..." [--cite ...]
                      --anti-binder "rejected option" --why-rejected "..." --resurrection "..."
                      [--payload-json '{...}' | --payload-file F | --message "text"] [--status PENDING]
                      [--reply-to WALL] [--request ID|none]
  organism wall list [--to B] [--from A] [--status S] [--request ID] [--json]
  organism wall ack <wall> --status ACCEPTED|IN_PROGRESS|COMPLETED|FAILED|RETRY|ESCALATED [--by ID] [--result "..."]
  organism wall check            exit 1 listing every live wall missing anti_binder / citations (F-DRIFT-3, F-DRIFT-5)

Lifecycle: PENDING -> ACCEPTED -> IN_PROGRESS -> COMPLETED | FAILED -> RETRY (max 3) -> ESCALATED. Every transition is
appended to the wall's `history` with a timestamp. Endpoints are registry members, `owner`, or `all`.

Every wall records `request` (the owner's request it belongs to, or null) and `in_reply_to` (the id of the wall it
answers, or null). An answer takes the request of the wall it answers; any other wall takes --request, else the request
this session was started for. WALL is a file, a wall id or a request id. Follow one: `organism request show <id>`.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pil  # noqa: E402
from pil import oc  # noqa: E402


def write_wall(root: Path, src: str, dst: str, typ: str, payload: dict, citations: list[str], ab: dict,
               status: str = "PENDING", request: str | None = None, in_reply_to: str | None = None,
               by_tool: bool = False) -> Path:
    eps = pil.endpoints(root)
    for e in (src, dst):
        if e not in eps:
            oc.die(f"unknown wall endpoint '{e}' (members: {', '.join(sorted(eps))})")
    scouts = {m["id"] for m in (pil.read_json(root / ".organism" / "registry.json") or {}).get("members", []) if m.get("kind") == "scout"}
    if not by_tool and {src, dst, os.environ.get("ORGANISM_MEMBER")} & scouts:
        oc.die("scouts write and get no walls: the others could read them. They hand in a file (organism triad --help)")
    if src == dst:
        oc.die("a wall needs two different endpoints")
    if not pil.TYPE_RX.match(typ):
        oc.die(f"type must be UPPER_SNAKE (got {typ!r})")
    if not citations:
        oc.die("at least one --cite is required (F-DRIFT-3)")
    if not pil.anti_binder_ok(ab):
        oc.die("--anti-binder, --why-rejected and --resurrection are all required (F-DRIFT-5)")
    stamp, now = oc.utc_stamp(), oc.utc_now()
    p = pil.unique_path(root / "walls" / f"{src}-to-{dst}", f"{stamp}_{typ}")
    w = {"id": f"{src}-to-{dst}_{p.stem}", "source": src, "target": dst, "type": typ, "status": status,
         "created_at": now, "request": request, "in_reply_to": in_reply_to,
         "citations": citations, "payload": payload, "result": None, "anti_binder": ab,
         "history": [{"status": status, "at": now, "by": src}]}
    pil.write_json(p, w)
    return p


def trace(root: Path, request: str | None, reply_to: str | None) -> tuple[str | None, str | None]:
    """(request, in_reply_to) for a new wall. An answer belongs to the request of the wall it answers, not to the
    request of the session that happens to write it."""
    if not reply_to:
        return pil.pick_request(root, request), None
    p = pil.find_wall(root, reply_to)
    w = pil.read_json(p) if p else None
    if not isinstance(w, dict) or not w.get("id"):
        oc.die(f"--reply-to {reply_to}: no such wall")
    theirs = w.get("request")
    if request:
        mine = pil.pick_request(root, request)
        if theirs and mine != theirs:
            oc.die(f"that wall belongs to request {theirs}: answer it there, or leave out --reply-to")
        return mine, w["id"]
    return theirs, w["id"]


def ack(path: Path, status: str, by: str | None, result: str | None) -> dict:
    w = pil.read_json(path)
    if not isinstance(w, dict):
        oc.die(f"{path} is not a readable wall")
    cur = w.get("status", "PENDING")
    if status not in pil.WALL_FLOW.get(cur, set()):
        oc.die(f"{cur} -> {status} is not an allowed transition (allowed: {sorted(pil.WALL_FLOW.get(cur, []))})")
    if status == "RETRY":
        w["retry_count"] = int(w.get("retry_count", 0)) + 1
        if w["retry_count"] > pil.MAX_RETRY:
            oc.die(f"retry limit {pil.MAX_RETRY} reached: set ESCALATED instead (CS-7)")
    now = oc.utc_now()
    w["status"] = status
    w["updated_at"] = now
    if result is not None:
        w["result"] = result
    w.setdefault("history", []).append({"status": status, "at": now, "by": by or w.get("target")})
    pil.write_json(path, w)
    return w


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0 if argv else 2
    root = oc.org_root()
    cmd, rest = argv[0], argv[1:]
    if cmd == "write":
        ap = argparse.ArgumentParser(prog="organism wall write")
        ap.add_argument("--from", dest="src", required=True)
        ap.add_argument("--to", dest="dst", required=True)
        ap.add_argument("--type", required=True)
        ap.add_argument("--cite", action="append", default=[])
        ap.add_argument("--anti-binder", default="")
        ap.add_argument("--why-rejected", default="")
        ap.add_argument("--resurrection", default="")
        ap.add_argument("--payload-json")
        ap.add_argument("--payload-file")
        ap.add_argument("--message")
        ap.add_argument("--status", default="PENDING", choices=["PENDING", "COMPLETED"])
        ap.add_argument("--reply-to")
        ap.add_argument("--request")
        a = ap.parse_args(rest)
        if a.payload_json:
            payload = json.loads(a.payload_json)
        elif a.payload_file:
            payload = json.loads(Path(a.payload_file).read_text())
        else:
            payload = {}
        if a.message:
            payload["message"] = a.message
        request, reply = trace(root, a.request, a.reply_to)
        p = write_wall(root, a.src, a.dst, a.type, payload, a.cite,
                       {"statement": a.anti_binder, "why_rejected": a.why_rejected,
                        "resurrection_condition": a.resurrection}, a.status, request, reply)
        print(p.relative_to(root))
        return 0
    if cmd == "list":
        ap = argparse.ArgumentParser(prog="organism wall list")
        ap.add_argument("--to", dest="dst")
        ap.add_argument("--from", dest="src")
        ap.add_argument("--status")
        ap.add_argument("--request")
        ap.add_argument("--json", action="store_true")
        a = ap.parse_args(rest)
        rows = []
        for ch, f, w in pil.iter_walls(root):
            src, _, dst = ch.partition("-to-")
            if (a.dst and dst != a.dst) or (a.src and src != a.src):
                continue
            if a.request and not (isinstance(w, dict) and w.get("request") == a.request):
                continue
            st = (w or {}).get("status", "MALFORMED") if isinstance(w, dict) else "MALFORMED"
            if a.status and st != a.status:
                continue
            rows.append({"file": str(f.relative_to(root)), "status": st, "type": (w or {}).get("type"),
                         "request": (w or {}).get("request"),
                         "age_h": pil.age_hours((w or {}).get("created_at"))})
        if a.json:
            print(json.dumps(rows, indent=2))
        else:
            for r in rows:
                print(f"{r['status']:<12} {str(r['age_h']) + 'h':>8}  {r['file']}")
        return 0
    if cmd == "ack":
        ap = argparse.ArgumentParser(prog="organism wall ack")
        ap.add_argument("file")
        ap.add_argument("--status", required=True, choices=sorted(pil.WALL_FLOW))
        ap.add_argument("--by")
        ap.add_argument("--result")
        a = ap.parse_args(rest)
        p = pil.find_wall(root, a.file) or oc.die(f"no such wall: {a.file}")
        w = ack(p, a.status, a.by, a.result)
        print(f"{p.name}: {w['status']}")
        return 0
    if cmd == "check":
        bad = 0
        for ch, f, w in pil.iter_walls(root):
            probs = pil.wall_problems(w)
            if probs:
                bad += 1
                print(f"{f.relative_to(root)}: {'; '.join(probs)}")
        print(f"walls: {'OK' if not bad else f'{bad} malformed'}")
        return 1 if bad else 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
