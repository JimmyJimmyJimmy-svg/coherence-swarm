#!/usr/bin/env python3
"""starter.py — starts members for a session that runs inside a sandbox (the grok and codex pipes). Stdlib only.

A session started from inside a sandbox is locked in with its parent: it can neither save its own login nor set up a
sandbox of its own. So water.sh starts one helper beside every sandboxed session, outside the sandbox, and
`organism water` inside the session hands its arguments to it. The helper runs the same launch gate, so every check
(one session per member, room, memory, spend, a scout starts nobody) holds as for any other start; its environment is
the one water.sh gave it, not the asking session's. --force is refused: it would stop another member's session.

  starter.py serve <dir> <pid>        run by water.sh; ends with the session <pid> and removes <dir>
  starter.py ask <dir> <water args>   run by water.sh inside the session; prints the gate's answer, returns its exit code
<dir> (.organism/run/start.XXXXXX, in $ORGANISM_STARTER) holds serving (touched while the helper runs), <id>.ask, <id>.out and <id>.rc.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1] / "lib"), str(HERE.parent / "registry")]
import organism_common as oc  # noqa: E402
import sessions  # noqa: E402

PASSED_ON = ("ORGANISM_REQUEST", "ORGANISM_PIPE_OVERRIDE", "ORGANISM_PIPE_FAILOVER_ACK")   # unattended comes from the parent's own start
BEAT_S = 15        # CONVENTION: a helper that has not touched its file for this long is gone
GRACE_S = float(os.environ.get("ORGANISM_STARTER_GRACE_S", 10))   # CONVENTION: how long an ask waits for its helper


def _start(d: Path, ask: Path) -> None:
    name = ask.stem
    rc = 1
    with open(d / f"{name}.out", "wb") as out:
        try:
            a = json.loads(ask.read_text())
            args, cwd = [str(x) for x in a["args"]], a["cwd"]
            if any(x == "--force" or x.startswith("--force=") for x in args):
                raise ValueError("--force is not passed on from a sandbox: a session inside one does not stop another "
                                 "member's session. Write a wall to that member, or to its parent")
            env = {**os.environ, **{k: str(v) for k, v in a.get("env", {}).items() if k in PASSED_ON}}
            env.pop("ORGANISM_STARTER", None)
            rc = subprocess.run(["bash", str(HERE / "water.sh"), *args], cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                                stdout=out, stderr=subprocess.STDOUT, start_new_session=True).returncode
        except (OSError, ValueError, KeyError, TypeError) as e:
            out.write(f"[organism] error: the start could not be handed over: {e}\n".encode())
    if d.is_dir():   # gone when the asking session has ended
        oc.atomic_write(d / f"{name}.rc", str(rc))


def serve(d: Path, pid: int) -> int:
    born = sessions.proc_start(pid)
    beat = d / "serving"
    while born is not None and sessions.proc_start(pid) == born:
        beat.touch()
        for ask in sorted(d.glob("*.ask")):
            took = ask.with_suffix(".taken")
            ask.rename(took)
            threading.Thread(target=_start, args=(d, took), daemon=True).start()   # one --wait must not hold up the rest
        time.sleep(0.2)
    shutil.rmtree(d, ignore_errors=True)
    return 0


def _serving(d: Path) -> bool:
    """By the file's age, not by a process id: a sandbox may hide the helper's process."""
    try:
        return time.time() - (d / "serving").stat().st_mtime < BEAT_S
    except OSError:
        return False


def ask(d: Path, args: list[str]) -> int:
    t0 = time.time()
    while not _serving(d):
        if time.time() - t0 > GRACE_S:
            oc.die("this session is sandboxed and its starter is not running, so it cannot start members; "
                   "write a wall to the member instead (organism wall write)")
        time.sleep(0.1)
    name = uuid.uuid4().hex
    oc.atomic_write(d / f"{name}.ask", json.dumps(
        {"args": args, "cwd": os.getcwd(), "env": {k: os.environ[k] for k in PASSED_ON if k in os.environ}}))
    rc = d / f"{name}.rc"
    while not rc.exists():
        if not _serving(d):
            oc.die("the starter stopped before it answered; see organism status for whether the member runs")
        time.sleep(0.1)
    sys.stdout.write((d / f"{name}.out").read_text(errors="replace"))
    return int(rc.read_text())


def main(argv: list[str]) -> int:
    if len(argv) == 3 and argv[0] == "serve":
        return serve(Path(argv[1]), int(argv[2]))
    if len(argv) >= 3 and argv[0] == "ask":
        return ask(Path(argv[1]), argv[2:])
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
