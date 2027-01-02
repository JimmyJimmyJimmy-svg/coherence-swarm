#!/usr/bin/env python3
"""registry.py — read the member registry.

  organism registry validate          exit 1 and list problems if the registry breaks a rule
  organism registry list              one line per member
  organism registry get <id> [field]  JSON of a member (or one field)
  organism status [<id>] [--json]     members, live sessions and pending inbound walls
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1] / "lib"), str(HERE)]
import organism_common as oc  # noqa: E402
import reg  # noqa: E402
import sessions  # noqa: E402


def pending_inbound(root: Path, mid: str) -> int:
    n = 0
    for d in (root / "walls").glob(f"*-to-{mid}"):
        for f in d.glob("*.json"):
            try:
                if json.loads(f.read_text()).get("status") in ("PENDING", "RETRY"):
                    n += 1
            except (OSError, ValueError):
                continue
    return n


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    root = oc.org_root()
    r = reg.load(root)
    cmd = argv[0]
    if cmd == "validate":
        probs = reg.validate(r, root)
        for p in probs:
            print(f"registry: {p}")
        print("registry: OK" if not probs else f"registry: {len(probs)} problem(s)")
        return 1 if probs else 0
    if cmd == "list":
        for m in r["members"]:
            print(f"{m['id']:<24} {m['kind']:<8} L{m['level']} pipe={m['pipe']:<12} {m['status']:<8} {m['dir']}")
        return 0
    if cmd == "get" and len(argv) >= 2:
        m = reg.must_get(r, argv[1])
        if len(argv) > 2:
            v = m.get(argv[2])
            print(v if isinstance(v, str) else json.dumps(v))
        else:
            print(json.dumps(m, indent=2))
        return 0
    if cmd == "status":
        rest = [a for a in argv[1:] if a != "--json"]
        want, as_json, rows = rest[0] if rest else None, "--json" in argv[1:], []
        live = sessions.alive(root)
        for m in r["members"]:
            if want and m["id"] != want or not want and m["kind"] == "scout" and m["status"] == "RETIRED":
                continue
            pids = [str(e["pid"]) for e in live if e["member"] == m["id"]]
            if as_json:
                rows.append({"id": m["id"], "kind": m["kind"], "status": m["status"], "pipe": m["pipe"],
                             "live": [{k: e.get(k) for k in ("pid", "pipe", "started_at", "request", "log")}
                                      for e in live if e["member"] == m["id"]],
                             "pending_walls": pending_inbound(root, m["id"]),
                             "certified": bool(m.get("certification")) or m["kind"] in ("root", "scout")})
                continue
            print(f"{m['id']:<24} {m['status']:<8} pipe={m['pipe']:<12} live={','.join(pids) or '-':<10} "
                  f"pending_walls={pending_inbound(root, m['id'])}"
                  f"{'' if m.get('certification') or m['kind'] in ('root', 'scout') else '  uncertified'}")
        if as_json:
            print(json.dumps(rows, indent=2, ensure_ascii=False))
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
