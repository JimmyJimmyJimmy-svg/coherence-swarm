#!/usr/bin/env python3
"""meter.py <record> — runs beside one session: counts what it costs, and stops it when a limit is used up.

Every start with `organism water` gets one; it ends with the session and writes its ledger line. Every few seconds it
reads the session's log. Claude Code, Grok and OpenCode print tokens as they go, and the finished sessions on that pipe
(or your price) say what those cost. Codex and Gemini print tokens only at the end, so they are counted by the minute,
from what a minute cost before.

When a limit is used up (the month, the day, the member's branch or one session), what is billed is asked, then stopped:
  asked    a signed URGENT wind-down: save, write HANDOFF.md, hand over. It reaches Claude Code and Grok sessions; the
           other programs have no hook to carry it, so they only get the time.
  stopped  three minutes later, the whole process group (TERM, then KILL after 10 s). The ledger line says for which limit.
  If the limit is raised within those minutes the session goes on, and is told so.
Claude Code ends by itself at its own cap, without time to save, so it is asked at nine tenths of that.
Not stopped: work on a plan or on your own model, and root when the owner started it.

CONVENTIONS: ORGANISM_SPEND_POLL_S (5), ORGANISM_SPEND_GRACE_S (180). One meter per session: it holds <record>.lock, and
`organism spend`, every start and `organism alert check` bring back one that is missing.
"""
from __future__ import annotations

import fcntl
import json
import os
import signal
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "alerts")]
import spend  # noqa: E402
from spend import oc, pil, readers, sessions  # noqa: E402

HOOKED = ("claude", "grok")           # their PreToolUse hook delivers URGENT signals
NEAR_CAP = 0.9


def _seconds(name: str, default: float) -> float:
    try:
        return max(float(os.environ.get(name) or default), 0.1)
    except ValueError:
        return default


def _lock(f: Path):
    """The open lock file when this process may be the meter of that record, else None."""
    fh = open(f.with_suffix(".lock"), "w")
    try:
        fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return fh
    except OSError:
        fh.close()
        return None


def running(f: Path) -> bool:
    fh = _lock(f)
    if fh:
        fh.close()
    return fh is None


def start(f: Path) -> None:
    subprocess.Popen([sys.executable, "-B", str(Path(__file__).resolve()), str(f)], start_new_session=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _audit(root: Path, event: str, rec: dict) -> None:
    line = {"ts": oc.utc_now(), "event": event, **{k: rec.get(k) for k in ("member", "pipe", "model", "request", "pid")},
            "log": str(root / rec["log"]), "limit": rec.get("stopping_for")}
    with open(root / "logs" / "water_audit.jsonl", "a", encoding="utf-8") as fh:
        fh.write(json.dumps(line) + "\n")


def _alerts(root: Path) -> None:
    """Look at the alerts again, now that something changed. They must never keep a meter from its work."""
    try:
        import alert
        alert.check(root)
    except (Exception, SystemExit):  # noqa: BLE001
        pass


def _triad(root: Path, member: str) -> None:
    """A scout's session is over: let its triad go on. It must never keep a meter from its work either."""
    try:
        tid = (spend.reg.get(spend.reg.load(root), member) or {}).get("triad")
        if tid:
            sys.path.insert(0, str(HERE.parent / "triads"))
            import triad
            triad.step(root, tid)
    except (Exception, SystemExit):  # noqa: BLE001 — cron tries again
        pass


class Signal:
    """The one URGENT this meter has sent. It is taken back if nobody read it, so that it cannot reach a later session."""

    def __init__(self, root: Path, member: str):
        self.root, self.member, self.file = root, member, root / "walls" / f"URGENT_{member}.json"
        self.mine = self.before = None

    def send(self, message: str, action: str) -> None:
        import urgent
        self.take_back()
        try:
            old = pil.read_json(self.file)
            self.before = old if isinstance(old, dict) and urgent.verify(self.root, self.file) else None
            if self.before:             # one file per member: what somebody else sent goes along
                message += f"\n\nAlso for you, from {old.get('source')}: {old.get('message')}"
            d = urgent.sign(self.root, {"type": "URGENT", "target": self.member, "source": "spend",
                                        "created_at": oc.utc_now(), "action": action, "message": message})
            pil.write_json(self.file, d)
            self.mine = d["_hmac"]
        except (OSError, SystemExit):   # no signing key: it cannot be asked, and is stopped all the same
            self.mine = None

    def take_back(self) -> bool:
        """True when it was still unread."""
        unread = self.mine is not None and (pil.read_json(self.file) or {}).get("_hmac") == self.mine
        if unread:
            if self.before:
                pil.write_json(self.file, self.before)
            else:
                self.file.unlink(missing_ok=True)
        self.mine = self.before = None
        return unread


def _stop(rec: dict) -> None:
    pid = int(rec["pid"])
    for sig, wait in ((signal.SIGTERM, 10), (signal.SIGKILL, 5)):
        if not sessions.is_alive(rec):
            return
        try:
            os.killpg(pid, sig)
        except OSError:
            try:
                os.kill(pid, sig)
            except OSError:
                return
        end = time.monotonic() + wait
        while sessions.is_alive(rec) and time.monotonic() < end:
            time.sleep(0.2)


def watch(root: Path, f: Path) -> None:
    rec = pil.read_json(f)
    if not isinstance(rec, dict):
        return
    every, grace = _seconds("ORGANISM_SPEND_POLL_S", 5), _seconds("ORGANISM_SPEND_GRACE_S", 180)
    sig, log = Signal(root, rec["member"]), root / rec["log"]
    hooked = rec["pipe"].split(":")[0] in HOOKED
    read, size, due, stop_at, near = None, -1, 0.0, None, False
    while f.exists() and sessions.is_alive(rec):
        if time.monotonic() < due:
            time.sleep(min(1.0, every))
            continue
        began = time.monotonic()
        try:
            now = log.stat().st_size
        except OSError:
            now = 0
        if read is None or now != size:
            read, size = readers.read(rec["pipe"], log), now
        b = spend.Book(root)
        cost, by = b.so_far(rec, read)
        sick = read["trouble"] and {"kind": read["trouble"], "since": (rec.get("trouble") or {}).get("since") or oc.utc_now()}
        if (cost, by, sick) != (rec.get("spent"), rec.get("counted_by"), rec.get("trouble")):
            rec = spend.note(root, f, spent=None if cost is None else round(cost, 6), counted_by=by, trouble=sick) or rec
            b = spend.Book(root)
        over = b.over(rec)
        if over and stop_at is None:
            stop_at = time.monotonic() + grace
            at = (datetime.now(timezone.utc) + timedelta(seconds=grace)).strftime("%Y-%m-%dT%H:%M:%SZ")
            rec = spend.note(root, f, asked_at=oc.utc_now(), stops_at=at, stopping_for=over["scope"]) or rec
            _audit(root, "asked_to_stop", rec)
            if hooked:
                sig.send(f"{spend._name(over['scope'])[0].upper()}{spend._name(over['scope'])[1:]} of "
                         f"{spend.money(over['limit'])} is used up. This session is stopped at {at[11:16]} UTC. Start nothing "
                         "new. Save what you have, write .swarms/HANDOFF.md with what is open and what comes next, update "
                         ".swarms/state.json, send your report wall, then end.", "WIND_DOWN")
            _alerts(root)
        elif stop_at is not None and not over:
            stop_at = None
            rec = spend.note(root, f, asked_at=None, stops_at=None, stopping_for=None) or rec
            _audit(root, "goes_on", rec)
            if hooked and not sig.take_back():
                sig.send("There is room in the limit again. You are not stopped: go on with your task.", "READ_AND_ACT")
            _alerts(root)
        elif stop_at is not None and time.monotonic() >= stop_at:
            rec = spend.note(root, f, stopped=rec["stopping_for"]) or rec
            _audit(root, "stopped_spend", rec)
            _stop(rec)
            break
        elif hooked and not near and not over and rec.get("cap") and (cost or 0) >= NEAR_CAP * rec["cap"]:
            near = True
            sig.send(f"This session may cost {spend.money(rec['cap'])}, and it has used about {spend.money(cost)}. At the limit "
                     "it ends at once. Save what you have now: .swarms/HANDOFF.md, .swarms/state.json and your report wall.",
                     "WIND_DOWN")
        took = time.monotonic() - began
        due = time.monotonic() + max(every, 20 * took)      # a long log costs more to read: then look less often
    sig.take_back()
    if f.exists():
        spend.close(root, f)
    _triad(root, rec["member"])
    _alerts(root)


def main(argv: list[str]) -> int:
    if len(argv) != 1 or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0 if argv and argv[0] in ("-h", "--help") else 2
    f = Path(argv[0])
    mine = f.exists() and _lock(f)
    if mine:
        watch(oc.org_root(), f)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
