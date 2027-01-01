#!/usr/bin/env python3
"""prompt.py <member-id> <task-file> [--no-rules] [--request ID] — print the full dispatch prompt for a member.

Order: identity -> reading order (root charter -> ancestor charters -> member charter -> CANON.md -> HANDOFF.md ->
state.json) -> channels -> canon pre-flight -> standing rules (rules/generated/standing.txt, SW-7) -> task.
A task longer than 48 KB is written to .organism/run/tasks/ and referenced by path (argv strings are capped).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
KIT = HERE.parents[1]
sys.path[:0] = [str(KIT / "lib"), str(KIT / "core" / "registry"), str(KIT / "core" / "pillars"), str(KIT / "core" / "alerts"),
                str(KIT / "core" / "spend")]
import organism_common as oc  # noqa: E402
import reg  # noqa: E402
import pil  # noqa: E402
import spend  # noqa: E402

TASK_INLINE_MAX = 48_000


def build(root: Path, mid: str, task: str, rules: bool = True, request: str | None = None) -> str:
    r = reg.load(root)
    m = reg.must_get(r, mid)
    name = (json.loads((root / ".organism" / "organism.json").read_text()) or {}).get("name", "")
    if m["kind"] == "scout":             # its triad wrote a complete brief (core/triads/briefs.py)
        return _inline(root, mid, task).rstrip() + "\n"
    d = reg.member_dir(root, m)
    chain = [a for a in reversed(reg.ancestors(r, mid))]
    reading = []
    for x in [*chain, m]:
        p = reg.member_dir(root, x) / "CLAUDE.md"
        if p not in reading:
            reading.append(p)
    reading += [d / "CANON.md"]
    if (d / ".swarms" / "HANDOFF.md").exists():
        reading.append(d / ".swarms" / "HANDOFF.md")
    reading.append(d / ".swarms" / "state.json")
    parent, money = m.get("parent") or "owner", spend.phase_note(root, mid)
    lines = [
        f"You are member '{mid}' ({m['kind']}, level {m['level']}) of the organism '{name}'.",
        f"Organism root: {root}   Your directory: {d}   Parent: {parent}",
        f"Binder: {m['binder']}",
        *_request_lines(root, request),
        *([f"Money: {money}"] if money else []),
        "",
        "READING ORDER (read these before acting; later files add to earlier ones):",
        *[f"{i}. {p}" for i, p in enumerate(reading, 1)],
        "",
        "CHANNELS (use the `organism` tool; ORGANISM_ROOT is set for you):",
        f"- Inbox: {root}/walls/*-to-{mid}/ — read PENDING walls first: organism wall list --to {mid} --status PENDING",
        f"- Mark progress: organism wall ack <file> --status ACCEPTED|IN_PROGRESS|COMPLETED|FAILED --by {mid}",
        f"- Report: organism wall write --from {mid} --to {parent} --type REPORT --cite \"...\" "
        "--anti-binder \"...\" --why-rejected \"...\" --resurrection \"...\" --message \"...\"",
        "- Answering a wall: add --reply-to <file>; the answer stays tied to it and to the owner's request behind it.",
        *(['- The owner asks for something new: organism request open "their words". Give the id it prints to every',
           "  session you start for it (organism water <member> --request <id>). Where it is now: organism request show <id>.",
           "- What it costs: organism spend show. Only the owner changes a limit or a price: tell them the command.",
           "- What the owner should know now: organism alert list." + _alerts(root),
           "- Something new, and you cannot tell which way is right: organism triad open sends three scouts on different makers'",
           "  models, each alone, and compares what they find. It costs four sessions a lap or more, so keep it for a real fork",
           "  in the road, and show the owner its --dry-run first."]
          if m["kind"] == "root" else []),
        "- Work that goes round (build and check, retry until it passes): organism loop open, then organism loop lap",
        "  after every round with what is still open. Exit 4 = the limit is reached: stop and escalate (organism loop --help).",
        f"- Unforeseen disturbance: organism surprise file --originator {mid} --direction \"...\" --anti-binder \"...\"",
        f"- URGENT signals for you arrive through the hook ({root}/walls/URGENT_{mid}.json); act on them first.",
        f"- Change files only inside what you own: {', '.join(m.get('owns', []))}. The channels above are written with",
        "  the tool. For any other path, write a wall to its owner or a patch bundle (organism patch create).",
        "",
        "CANON PRE-FLIGHT (F-CT-14): read CANON.md before any design or fix. If your action contradicts it, stop and",
        "check (F-DRIFT-1). Before you close: add new findings (with tier), decisions and deprecations to CANON.md,",
        "write .swarms/HANDOFF.md, and update .swarms/state.json.",
    ]
    if rules:
        std = KIT / "rules" / "generated" / "standing.txt"
        lines += ["", std.read_text(encoding="utf-8").rstrip() if std.exists() else "(standing rules missing: run "
                                                                                      "`organism rules render --kit`)"]
    lines += ["", "YOUR TASK:", _inline(root, mid, task).rstrip()]
    return "\n".join(lines) + "\n"


def _inline(root: Path, mid: str, task: str) -> str:
    if len(task.encode()) <= TASK_INLINE_MAX:
        return task
    tp = root / ".organism" / "run" / "tasks" / f"{oc.utc_stamp()}_{mid}.md"
    oc.atomic_write(tp, task)
    return f"The task is long; read it in full from {tp}"


def _alerts(root: Path) -> str:
    try:
        import alert
        news = [a["title"] for a in alert.now(root) if a["level"] != alert.QUIET]
    except (Exception, SystemExit):  # noqa: BLE001 — an alert that cannot be worked out must not keep root from starting
        return ""
    return f" Now: {'; '.join(news)}." if news else ""


def _request_lines(root: Path, rid: str | None) -> list[str]:
    p = pil.find_wall(root, rid) if rid else None
    if not p:
        return []
    text = " ".join(str(((pil.read_json(p) or {}).get("payload") or {}).get("message", "")).split())
    return [f"Request: {rid}. The owner asked: \"{text[:400]}{'…' if len(text) > 400 else ''}\"",
            "Your walls and loops carry this id by themselves. Work that is not for it: pass --request none."]


def main(argv: list[str]) -> int:
    if len(argv) < 2 or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0 if argv and argv[0] in ("-h", "--help") else 2
    root = oc.org_root()
    task = Path(argv[1]).read_text(encoding="utf-8")
    sys.stdout.write(build(root, argv[0], task, "--no-rules" not in argv,
                           argv[argv.index("--request") + 1] if "--request" in argv else None))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
