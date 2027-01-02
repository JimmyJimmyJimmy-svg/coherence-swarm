"""sessions.py — live-session tracking in .organism/run/active.json (who is running now). Stdlib only.

An entry: {"pid", "member", "pipe", "started_at", "log", "request", "proc_start"}. request is the owner's request the
session was started for, or null. proc_start is field 22 of /proc/<pid>/stat,
so a recycled pid is not mistaken for the session (F-CT-12: check the process, not the record).
A sandbox may hide every other process (Codex runs its commands in one). water.sh gives each session $ORGANISM_PID_NS,
the process space it was started from; a command that finds itself in another one cannot check, so it believes the record.
CLI (used by water.sh):  sessions.py alive <member> | register <member> <pid> <pipe> <log> [request] | prune | count | caller | mark-home
"""
from __future__ import annotations

import fcntl
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib"))
import organism_common as oc  # noqa: E402


def _file(root: Path) -> Path:
    return root / ".organism" / "run" / "active.json"


def proc_start(pid: int) -> str | None:
    """None when the process is gone. One that has ended and only waits to be collected (state Z) is gone too: where
    nothing collects it, as in many containers, its member would count as live for ever."""
    try:
        rest = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
        return None if rest[0] in "ZX" else rest[19]
    except (OSError, IndexError):
        return None


def blind() -> bool:
    """True inside a sandbox that hides the organism's processes: nothing may be declared dead from there."""
    home = os.environ.get("ORGANISM_PID_NS")
    try:
        return bool(home) and os.readlink("/proc/self/ns/pid") != home
    except OSError:
        return bool(home)


def elsewhere(root: Path) -> bool:
    """True when this process runs in another process space than the organism's own, as a sandboxed session does, even
    with $ORGANISM_PID_NS unset. .organism/run/pid_ns holds the organism's; `organism water` and `organism doctor`,
    run by the owner or cron (outside any session), write it again, so a restarted container heals on the next one.
    Catches mistakes, not intent: a session that unsets its variables and runs those can rewrite it."""
    if blind():
        return True
    try:
        home = (root / ".organism" / "run" / "pid_ns").read_text().strip()
        return bool(home) and os.readlink("/proc/self/ns/pid") != home
    except OSError:
        return False


def mark_home(root: Path) -> None:
    """Record this process's space as the organism's, when it runs outside any session (the owner or cron)."""
    if os.environ.get("ORGANISM_PID_NS") or os.environ.get("ORGANISM_STARTER") or os.environ.get("ORGANISM_MEMBER"):
        return
    try:
        ns = os.readlink("/proc/self/ns/pid")
    except OSError:
        return
    f = root / ".organism" / "run" / "pid_ns"
    try:
        if f.read_text().strip() == ns:
            return
    except OSError:
        pass
    f.parent.mkdir(parents=True, exist_ok=True)
    oc.atomic_write(f, ns + "\n")


def is_alive(e: dict) -> bool:
    if blind():
        return True
    pid = int(e.get("pid", 0) or 0)
    if pid <= 0:
        return False
    st = proc_start(pid)
    if st is None:
        return False
    return e.get("proc_start") in (None, st)


def _rw(root: Path, fn):
    f = _file(root)
    f.parent.mkdir(parents=True, exist_ok=True)
    with open(f.with_suffix(".lock"), "w") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        try:
            data = json.loads(f.read_text()) if f.exists() else []
        except ValueError:
            data = []
        data, out = fn(data)
        oc.atomic_write(f, json.dumps(data, indent=2) + "\n")
        return out


def prune(root: Path) -> list[dict]:
    return _rw(root, lambda d: ([e for e in d if is_alive(e)],) * 2)


def alive(root: Path, member: str | None = None) -> list[dict]:
    live = prune(root)
    return [e for e in live if member is None or e.get("member") == member]


def register(root: Path, member: str, pid: int, pipe: str, log: str, request: str | None = None) -> None:
    entry = {"pid": pid, "member": member, "pipe": pipe, "started_at": oc.utc_now(), "log": log,
             "request": request or None,
             "proc_start": proc_start(pid)}
    _rw(root, lambda d: ([e for e in d if is_alive(e)] + [entry], None))


def _parent(pid: int) -> int:
    try:
        return int(Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[1])
    except (OSError, IndexError, ValueError):
        return 0


def caller(root: Path) -> str | None:
    """The member whose live session this process runs under: the nearest ancestor that is a registered session. It
    reads the process tree, not the environment, so a session that unsets ORGANISM_MEMBER is still found. A process the
    session started and then let go of (setsid and a double fork, so that init adopts it) is not: it catches mistakes,
    not intent."""
    if elsewhere(root):
        return None
    live = {int(e.get("pid") or 0): e for e in alive(root)}
    pid, seen = os.getppid(), set()
    while pid > 1 and pid not in seen:
        seen.add(pid)
        if pid in live:
            return live[pid].get("member")
        pid = _parent(pid)
    return None


def main(argv: list[str]) -> int:
    root = oc.org_root()
    if not argv:
        print(__doc__)
        return 2
    cmd = argv[0]
    if cmd == "alive":
        live = alive(root, argv[1] if len(argv) > 1 else None)
        print(",".join(str(e["pid"]) for e in live))
        return 0
    if cmd == "register" and len(argv) in (5, 6):
        register(root, argv[1], int(argv[2]), *argv[3:])
        return 0
    if cmd == "prune":
        prune(root)
        return 0
    if cmd == "count":
        print(len(alive(root)))
        return 0
    if cmd == "mark-home":
        mark_home(root)
        return 0
    if cmd == "caller":
        print(caller(root) or "")
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
