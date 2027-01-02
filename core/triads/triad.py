#!/usr/bin/env python3
"""organism triad — three scouts on different makers' models answer one question without seeing each other. What they agree
on becomes ground; what they cannot settle shows where to go next.

  organism triad open <id> --question "..." --side "..." --side "..." --side "..." --pipe P --pipe P --pipe P
                      [--request ID] [--laps 3] [--budget N] [--compare P] [--dry-run]
  organism triad list [--all] [--json]
  organism triad show <id> [--json]
  organism triad follow <id> <n> --way a|b|both      the way to go for tension n; root gets it as a wall from you
  organism triad more <id> [--laps N] [--budget N]   it stopped at its limit: N more laps, N more dollars. Without either: try
                                                     again after it could not finish
  organism triad compare <id>                        do not wait for the scouts that are still out (two are enough)
  organism triad close <id>                          done with it, or stop it: its scouts retire
  organism triad step [<id>]                         move on what can move on (by itself after every session, and by cron)

A lap: each scout gets the question from its own side and hands in findings with evidence; then another session compares
them with names and pipes hidden. Every finding lands in one place: agreed, open or led nowhere (the tool checks that). The
next lap asks all three about what is open, and only that.
It ends, and you get an alert, when
  they converge    nothing is open. That is "seen again", not proven: three models can share a mistake.
  a tension holds  it survived a lap aimed at it, two scouts stand on two sides with their own evidence, each side leads to
                   different work, and it is known what would settle it.
  the limit        --laps or --budget is reached. It says what is still unclear and calls nothing a finding that is not one.
Makers count, not pipes: Gemini and Antigravity are both Google, and a model whose maker is not known counts as nobody. An
agreement inside one maker reads "seen once".
Who compares: a maker that has no scout out (--compare, or the first one you are logged in to). Without one the scouts' own
programs take turns, and the result says so.
A scout that looked at another's work, or has no evidence, cannot support an agreement. Claude Code and Grok refuse the look
itself (core/hooks/scout_hook.sh); every scout's log is read afterwards.

Scouts are members of kind `scout` in triads/<id>/a, b and c (`compare` compares). They start no members, write no walls and
do not count as root's children. Only root and the owner open a triad, for an open request: asking for it is your yes to its
cost. --budget is a limit like the others (organism spend); without it `organism spend limit --triad N` holds for each one.
Each session has ORGANISM_TRIAD_MAX_MIN minutes (default 90) and three tries. Those and the sizes are CONVENTIONS.
"""
from __future__ import annotations

import argparse
import fcntl
import json
import os
import random
import re
import secrets
import shutil
import subprocess
import sys
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
KIT = HERE.parents[1]
sys.path[:0] = [str(HERE), *(str(KIT / "core" / d) for d in ("spend", "loops", "pillars", "registry", "speciate", "hooks"))]
import briefs  # noqa: E402
import checks  # noqa: E402
import loop  # noqa: E402
import spend  # noqa: E402
import wall  # noqa: E402
from spend import oc, pil, reg, sessions, money  # noqa: E402

SEATS, JUDGE = ("a", "b", "c"), "compare"
ALL = (*SEATS, JUDGE)
TRIES, MAX_LAPS = 3, 9
PAUSE_MIN = 10                 # a pipe that does not answer is not asked again any sooner
BIN = {"claude": ("CLAUDE_BIN", "claude"), "codex": ("CODEX_BIN", "codex"), "gemini": ("GEMINI_BIN", "gemini"),
       "antigravity": ("AGY_BIN", "agy"), "grok": ("GROK_BIN", "grok"), "open": ("OPENCODE_BIN", "opencode")}
CITE = ["F-CT-12: every finding carries evidence that was checked on disk", "SW-3: decorrelated inputs, counted by maker"]
WHY_NOT = {"statement": "take the answer of the most certain scout",
           "why_rejected": "certainty is not evidence, and one model's mistakes look like findings to itself",
           "resurrection_condition": "the question turns out to have one answer that can simply be looked up"}


# --- files ---

def home(root: Path, tid: str) -> Path:
    return root / "triads" / tid


def member(tid: str, seat: str) -> str:
    return f"{tid}-{seat}"


@contextmanager
def _locked(root: Path, tid: str):
    f = root / ".organism" / "run" / f"triad-{tid}.lock"
    f.parent.mkdir(parents=True, exist_ok=True)
    with open(f, "w") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        yield


def load(root: Path, tid: str) -> dict:
    t = pil.read_json(home(root, tid) / "triad.json") if re.fullmatch(r"[a-z0-9-]+", tid) else None
    if not isinstance(t, dict):
        known = ", ".join(x["id"] for x in every(root)) or "none yet"
        oc.die(f"no triad '{tid}' ({known})")
    return t


def save(root: Path, t: dict) -> None:
    pil.write_json(home(root, t["id"]) / "triad.json", t)


def every(root: Path) -> list[dict]:
    found = [pil.read_json(f) for f in sorted((root / "triads").glob("*/triad.json"))]
    return sorted((t for t in found if isinstance(t, dict)), key=lambda t: t["opened_at"])


# --- pipes and makers ---

def _env(root: Path) -> dict:
    return {**spend._env_file(root), **{k: v for k, v in os.environ.items() if v}}


def _program(root: Path, pipe: str) -> str | None:
    name, usual = BIN[pipe.split(":")[0]]
    return shutil.which(_env(root).get(name) or usual)


def _open_pipe(root: Path, pipe: str) -> tuple[str, str]:
    """(model, address) an open pipe would use."""
    p = subprocess.run([sys.executable, "-B", str(KIT / "lib" / "pipes" / "open_config.py"), pipe.partition(":")[2], "", str(root)],
                       capture_output=True, text=True)
    if p.returncode:
        return "", ""
    _, conf, name = p.stdout.splitlines()[:3]
    return name.partition("/")[2], next(iter(json.loads(conf)["provider"].values()))["options"]["baseURL"]


def _model(root: Path, pipe: str) -> str | None:
    """Only an open pipe's model matters here: the other pipes say their maker by themselves."""
    return _open_pipe(root, pipe)[0] or None if pipe.split(":")[0] == "open" else None


def _logged_in(root: Path, pipe: str) -> bool:
    """The signs `organism doctor` goes by: a program, and a key or a login for it."""
    e, h = _env(root), Path.home()
    has = lambda f: f.is_file() and f.stat().st_size > 0  # noqa: E731
    return bool(_program(root, pipe)) and {
        "claude": lambda: bool(e.get("ANTHROPIC_API_KEY")) or has(h / ".claude" / ".credentials.json") or has(h / ".claude.json"),
        "codex": lambda: has(Path(e.get("CODEX_HOME") or h / ".codex") / "auth.json"),
        "gemini": lambda: bool(e.get("GEMINI_API_KEY")),
        "antigravity": lambda: e.get("AGY_AUTH") == "account" or bool(e.get("GEMINI_API_KEY")),
        "grok": lambda: has(Path(e.get("GROK_HOME") or h / ".grok") / "auth.json") if e.get("GROK_AUTH") == "account"
        else bool(e.get("XAI_API_KEY")),
    }.get(pipe, lambda: False)()


def _fourth(root: Path, pipes: list[str]) -> str | None:
    out = {checks.maker(p, _model(root, p)) for p in pipes}
    return next((p for p in ("claude", "codex", "gemini", "grok", "antigravity") if checks.PIPE_MAKERS[p] not in out
                 and _logged_in(root, p)), None)


# --- money ---

def _cost(root: Path, tid: str) -> dict:
    b, who = spend.Book(root), {member(tid, s) for s in ALL}
    costs = [spend.cost_of(x, b.set["prices"]) for x in b.all if x["member"] in who]
    return {"used": round(sum(c or 0 for c in costs) + b.running(who), 6), "not_known": sum(c is None for c in costs),
            "budget": b.triads().get(tid)}


def _likely(root: Path, tid: str, pipe: str) -> tuple[float, bool]:
    """(dollars for one session, whether that is more than a first guess); 0 when it is not billed."""
    model, url = _open_pipe(root, pipe) if pipe.split(":")[0] == "open" else ("", "")
    if spend.billing(root, pipe, url, model) in ("plan", "local"):
        return 0.0, True
    hold, source = spend.Book(root).likely(member(tid, "a"), pipe)
    return hold, source == "history"


def _silent(root: Path, pipes: list[str]) -> list[str]:
    """Billed pipes that do not say what a session costs and have no price: no budget can hold them, so the spend gate
    refuses them while a budget or a limit is set."""
    b = spend.Book(root)
    return [p for p in dict.fromkeys(pipes) if _likely(root, "x", p)[0]
            and not b.priced(p, _open_pipe(root, p)[0] if p.split(":")[0] == "open" else "")]


def _set_budget(root: Path, tid: str, n: float) -> None:
    with spend._locked(root):
        s = spend.settings(root)
        if not s["trusted"]:
            oc.die("the spend limits were changed past the command: set them again first (organism spend limit)")
        s["limits"]["triads"] = {**(s["limits"].get("triads") or {}), tid: round(n, 2)}
        spend._save(root, s)


# --- starting sessions ---

WATCHED = False    # set by the commands someone runs to act (open, more, follow, compare). Starts from step (cron), show
                   # (polled by front-ends) or a meter at the end of a session are unattended: nobody is watching them


def _start(root: Path, t: dict, seat: str, pipe: str, brief: str) -> tuple[int, str]:
    f = root / ".organism" / "run" / "tasks" / f"triad-{t['id']}-{seat}.md"
    oc.atomic_write(f, brief)
    keys = {k for k in spend._env_file(root) if re.search(r"KEY|TOKEN|SECRET", k)}      # of the session that has just ended;
    gone = {*keys, "ORGANISM_REQUEST", "WATERING_DOMAIN", "ORGANISM_PIPE_USED"}         # the gate reads the right ones again
    away = t["unattended"] or not WATCHED or spend.unattended()
    env = {**{k: v for k, v in os.environ.items() if k not in gone}, "ORGANISM_ROOT": str(root), "ORGANISM_MEMBER": "root",
           "ORGANISM_UNATTENDED": "1" if away else "0"}
    p = subprocess.run(["bash", str(KIT / "core" / "water" / "water.sh"), member(t["id"], seat), "--task-file", str(f), "--pipe", pipe,
                        "--request", t["request"]], env=env, cwd=root, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True)
    if p.returncode == 0:
        m = re.search(r"^  log: (.*)$", p.stdout, re.M)
        return 0, m[1] if m else ""
    said = [x.split("error: ", 1)[-1] for x in p.stdout.splitlines() if x.strip()]
    return p.returncode, said[-1] if said else f"exit {p.returncode}"


def _later(minutes: float) -> str:
    return (datetime.now(timezone.utc) + timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%SZ")


def _seat() -> dict:
    return {"state": "waiting", "tries": 0, "logs": [], "why": "", "problems": []}


def _go(root: Path, t: dict, seat: str, s: dict, pipe: str, brief) -> str:
    """Start a waiting seat if it may start now. 'money' when the triad's own budget is what stops it."""
    if s.get("not_before", "") > oc.utc_now():
        return ""
    rc, said = _start(root, t, seat, pipe, brief(s["problems"]))
    if rc == 0:
        s.update(state="out", at=oc.utc_now(), pipe=pipe, tries=s["tries"] + 1, why="")
        s["logs"].append(said)
    elif rc == 5 and f"of triad {t['id']} " in said:
        return "money"
    elif rc in (2, 3, 4, 5):                # no room now: it is tried again, and that is not the scout's failure
        t["waiting"] = said
    else:
        s.update(tries=s["tries"] + 1, why=said, not_before=_later(PAUSE_MIN))
        if s["tries"] >= TRIES:
            s["state"] = "failed"
    return ""


def _line_of(root: Path, log: str) -> dict:
    return next((x for x in reversed(spend.ledger(root)) if Path(x["log"]).name == Path(log).name), {})


def _ended(root: Path, t: dict, seat: str, s: dict) -> bool:
    """Is this seat's session over? One that takes too long is stopped."""
    mid = member(t["id"], seat)
    live = sessions.alive(root, mid)
    if not live:
        return True
    try:
        most = float(os.environ.get("ORGANISM_TRIAD_MAX_MIN") or 90)
    except ValueError:
        most = 90.0
    if spend.minutes(s["at"]) < most or sessions.blind():
        return False
    import meter
    for e in live:
        meter._stop(e)
    s["slow"] = True
    return True


def _failed_try(root: Path, s: dict, problems: list[str]) -> None:
    """Its session is over and what it handed in cannot be used: try again, later if its pipe is the problem."""
    line = _line_of(root, s["logs"][-1])
    sick = {"key": "its key is refused", "credit": "it has no credit left", "limit": "it is used up for now",
            "down": "it does not answer"}.get(line.get("trouble"))
    s["why"] = sick or ("it took too long and was stopped" if s.pop("slow", None) else problems[0])
    s["problems"] = [] if sick else problems
    s["state"] = "failed" if s["tries"] >= TRIES else "waiting"
    if sick:
        s["not_before"] = _later(PAUSE_MIN)


# --- one lap ---

def _new_lap(t: dict) -> None:
    n = len(t["laps"]) + 1
    t["laps"].append({"lap": n, "phase": "scouts", "asked": [{"id": q["id"], "question": q["question"]} for q in t["open"]],
                      "scouts": {s: _seat() for s in SEATS}, "compare": _seat(), "at": oc.utc_now()})


def _scouts(root: Path, t: dict, lap: dict) -> bool:
    """Send out who can go, take in who is back. True when the lap moves on."""
    asked, org = lap["asked"], (pil.read_json(root / ".organism" / "organism.json") or {}).get("name", "")
    broke = False
    for seat in SEATS:
        s, folder = lap["scouts"][seat], home(root, t["id"]) / seat
        if s["state"] == "out" and _ended(root, t, seat, s):
            got, rest, probs = checks.findings(folder, root, [q["id"] for q in asked])
            last = s["tries"] >= TRIES
            if probs and not (last and (got or rest.get("no_answer"))):
                _failed_try(root, s, probs)
            else:
                s.pop("slow", None)
                _take_in(root, t, lap, seat, got, rest, folder)
        if s["state"] == "waiting":
            brief = lambda probs, seat=seat, folder=folder: briefs.scout(  # noqa: E731
                root, folder, org, t["question"], t["sides"][SEATS.index(seat)], asked, lap["lap"], t["marks"][seat], probs)
            broke |= _go(root, t, seat, s, t["pipes"][SEATS.index(seat)], brief) == "money"
    states = [lap["scouts"][s]["state"] for s in SEATS]
    if "out" in states:
        return False
    if broke:
        return _end(root, t, "limit", "money")
    if "waiting" in states:
        return False
    return _lay_out(root, t, lap) if states.count("in") >= 2 else _end(root, t, "failed", _who_failed(t, lap))


def _who_failed(t: dict, lap: dict) -> str:
    return "; ".join(f"{t['pipes'][SEATS.index(k)]}: {s['why']}" for k, s in lap["scouts"].items() if s["state"] == "failed")


def _take_in(root: Path, t: dict, lap: dict, seat: str, got: list[dict], rest: dict, folder: Path) -> None:
    s = lap["scouts"][seat]
    marks = {**{k: v for k, v in t["marks"].items() if k != seat}}
    saw = ""
    for log in s["logs"]:
        x = checks.looked(Path(log), s["pipe"], t["id"], seat, ALL, marks)
        saw = x if x or x is None else saw
        if saw:
            break
    others = home(root, t["id"]).resolve()
    if not saw and any(others in Path(e).parents and folder.resolve() not in Path(e).parents for f in got for e in f["evidence"]):
        saw = "its evidence is another scout's"
    line = _line_of(root, s["logs"][-1])
    s.update(state="in", why="", problems=[], looked=saw, maker=checks.maker(s["pipe"], line.get("model") or _model(root, s["pipe"])),
             found=got, dead_ends=rest.get("dead_ends", []), no_answer=rest.get("no_answer", {}))
    (folder / "findings.json").rename(folder / f"findings-{lap['lap']}.json")      # so that the next lap starts without it


def _lay_out(root: Path, t: dict, lap: dict) -> bool:
    """Give every finding a number that says nothing, and lay them out for the one who compares."""
    new = [(seat, f) for seat in SEATS if lap["scouts"][seat]["state"] == "in" for f in lap["scouts"][seat].pop("found")]
    random.SystemRandom().shuffle(new)
    for seat, f in new:
        s = lap["scouts"][seat]
        t["findings"][f"p{len(t['findings']) + 1}"] = {**f, "lap": lap["lap"], "seat": seat, "pipe": s["pipe"], "maker": s["maker"],
                                                       "counts": bool(f["evidence"]) and not s["looked"]}
    for seat in SEATS:
        t["dead_ends"] += [x for x in lap["scouts"][seat].get("dead_ends", []) if x not in t["dead_ends"]]
    voices = ["one", "two", "three"]
    random.SystemRandom().shuffle(voices)
    lap["voices"] = dict(zip(SEATS, voices))
    lap["material"] = [i for q in t["open"] for s in q["sides"] for i in s["findings"]] + [
        i for i, f in t["findings"].items() if f["lap"] == lap["lap"]]
    if not [i for i in lap["material"] if t["findings"][i]["lap"] == lap["lap"]]:
        lap["phase"] = "done"
        return _end(root, t, "limit", "nobody could tell")          # only reasons why it cannot be told: asking again is no use
    folder = home(root, t["id"]) / JUDGE
    shutil.rmtree(folder / "evidence", ignore_errors=True)
    for name in ("material.json", "comparison.json"):
        (folder / name).unlink(missing_ok=True)
    out = []
    for i in lap["material"]:
        f, kept = t["findings"][i], []
        own = (home(root, t["id"]) / f["seat"]).resolve()
        for n, e in enumerate(f["evidence"], 1):            # a scout's own files are copied, so that no path says whose they are
            p = Path(re.sub(r"(:\d+(-\d+)?|#L?\d+(-L?\d+)?)$", "", e))
            if own in p.parents and p.is_file():
                to = folder / "evidence" / f"{i}-{n}{p.suffix}"
                to.parent.mkdir(exist_ok=True)
                shutil.copyfile(p, to)
                e = f"evidence/{to.name}"
            kept.append(e)
        plain = lambda s, own=own, f=f: s.replace(f"{own}/", "").replace(f"triads/{t['id']}/{f['seat']}/", "")  # noqa: E731
        out.append({"id": i, "voice": lap["voices"][f["seat"]], "counts": f["counts"], "claim": plain(f["claim"]), "evidence": kept,
                    "holds_where": plain(f["holds_where"]), "would_change_my_mind": plain(f["would_change_my_mind"]),
                    **({"about": f["on"], "from_before": f["lap"] < lap["lap"]} if lap["asked"] else {})})
    pil.write_json(folder / "material.json", {"question": t["question"], "findings": out})
    lap["phase"] = "compare"
    return True


def _judge_pipe(t: dict, lap: dict) -> str:
    """The fourth maker; when there is none, or it fails twice, the scouts' own programs take turns."""
    s = lap["compare"]
    if t["fourth"] and s["tries"] < 2:
        return t["fourth"]
    return t["pipes"][(lap["lap"] - 1 + max(s["tries"] - (2 if t["fourth"] else 0), 0)) % 3]


def _comparing(root: Path, t: dict, lap: dict) -> bool:
    s, folder = lap["compare"], home(root, t["id"]) / JUDGE
    if s["state"] == "out" and _ended(root, t, JUDGE, s):
        seen = {x["id"]: x for x in pil.read_json(folder / "material.json")["findings"]}
        got, probs = checks.comparison(folder, seen)
        saw = checks.looked(Path(s["logs"][-1]), s["pipe"], t["id"], JUDGE, ALL, {"record": t["marks"]["record"]})
        if saw:
            probs.append("it looked up who found what, so that comparison is not used")
            (folder / "comparison.json").unlink(missing_ok=True)
        if probs:
            _failed_try(root, s, probs)
        else:
            s.pop("slow", None)
            line = _line_of(root, s["logs"][-1])
            s.update(state="in", why="", problems=[], maker=checks.maker(s["pipe"], line.get("model") or _model(root, s["pipe"])))
            (folder / "comparison.json").rename(folder / f"comparison-{lap['lap']}.json")
            _land(root, t, lap, got)
            return True
    if s["state"] == "waiting":
        org = (pil.read_json(root / ".organism" / "organism.json") or {}).get("name", "")
        if _go(root, t, JUDGE, s, _judge_pipe(t, lap), lambda probs: briefs.compare(folder, org, t["question"], lap["asked"], probs)) == "money":
            return _end(root, t, "limit", "money")
    return _end(root, t, "failed", f"the findings could not be compared ({s['why']})") if s["state"] == "failed" else False


def _land(root: Path, t: dict, lap: dict, got: dict) -> None:
    """Every finding has its place now. An open point that grew out of an earlier one keeps its number."""
    n = lap["lap"]
    t["agreed"] += [{**a, "lap": n} for a in got["agreed"]]
    t["led_nowhere"] += [{**x, "lap": n} for x in got["led_nowhere"]]
    before, taken, rest = t["open"], set(), []
    for o in got["open"]:
        mine = {i for s in o["sides"] for i in s["findings"]}
        about = {t["findings"][i]["on"] for i in mine if t["findings"][i]["lap"] == n}
        old = [q for q in before if q["id"] in about or mine & {i for s in q["sides"] for i in s["findings"]}]
        name = next((q["id"] for q in old if q["id"] not in taken), None)
        if not name:
            t["numbers"] += 1
            name = f"q{t['numbers']}"
        taken.add(name)
        point = {"id": name, **o, "asked": max((q["asked"] for q in old), default=-1) + 1, "lap": n}
        (t["tensions"] if checks.holds(point, t["findings"], n) else rest).append(point)
    t["open"] = rest
    lap["phase"] = "done"
    names = [q["id"] for q in rest]
    loop.record(root, _member(root, t), {"event": "lap", "loop": t["id"], "left": len(names), "items": names,
                                         "note": f"{len(got['agreed'])} agreed, {len(t['tensions'])} held against each other"}, lambda *_: None)


def _member(root: Path, t: dict) -> dict:
    return reg.must_get(reg.load(root), member(t["id"], JUDGE))


def _next(root: Path, t: dict) -> bool:
    if not t["open"]:
        return _end(root, t, "tension" if t["tensions"] else "converged", "")
    if len(t["laps"]) >= t["laps_max"]:
        return _end(root, t, "tension" if t["tensions"] else "limit", "laps")
    _new_lap(t)
    return True


def step(root: Path, tid: str) -> dict:
    """Move on whatever can move on. Safe to call at any time and from several places at once."""
    spend.settle(root)
    with _locked(root, tid):
        t = load(root, tid)
        while t["status"] == "out":
            t["waiting"] = ""
            lap = t["laps"][-1]
            moved = {"scouts": _scouts, "compare": _comparing}[lap["phase"]](root, t, lap) if lap["phase"] != "done" else _next(root, t)
            save(root, t)
            if not moved:
                break
        return t


# --- beginning and end ---

def _begin(root: Path, t: dict) -> None:
    w = wall.write_wall(root, "root", member(t["id"], JUDGE), "TRIAD", {"triad": t["id"], "question": t["question"], "laps": t["laps_max"]},
                        CITE, WHY_NOT, status="IN_PROGRESS", request=t["request"], by_tool=True)
    t["wall"] = str(w.relative_to(root))
    loop.record(root, _member(root, t), {
        "event": "open", "loop": t["id"], "waits_for": "nothing left open, or a tension that holds", "deadline": _later(1440 * t["laps_max"]),
        "on_success": "root writes it into CANON.md", "on_failure": "the owner sees what is unclear", "on_timeout": "the owner sees what is unclear",
        "measure": "open points", "limit": t["laps_max"], "request": t["request"], "left": None, "items": None}, lambda *_: None)


def _ack(root: Path, t: dict, key: str, result: str) -> None:
    p = pil.find_wall(root, t.get(key) or "-")
    if p and "COMPLETED" in pil.WALL_FLOW.get((pil.read_json(p) or {}).get("status"), ()):
        wall.ack(p, "COMPLETED", member(t["id"], JUDGE) if key == "wall" else "root", result)


def _end(root: Path, t: dict, outcome: str, why: str) -> bool:
    t.update(status="back", outcome=outcome, why=why, ended_at=oc.utc_now(), waiting="")
    v = view(root, t)
    said = headline(v)
    w = wall.write_wall(root, member(t["id"], JUDGE), "root", "TRIAD_RESULT", {
        "triad": t["id"], "question": t["question"], "outcome": outcome, "message": said, "agreed": v["for_canon"],
        "tensions": [{"n": x["n"], "question": x["question"]} for x in v["tensions"]],       # not the sides: scouts may read walls,
        "unclear": [x["question"] for x in v["unclear"]],                                     # and it may be sent out again
        "first_task": f"Read it with the owner (organism triad show {t['id']}). Write what they agree on into CANON.md with the tier given "
                      "here. The owner chooses which way to follow: organism triad follow."},
        CITE, WHY_NOT, request=t["request"], in_reply_to=(pil.read_json(root / t["wall"]) or {}).get("id"), by_tool=True)
    _ack(root, t, "wall", said)
    t["result_wall"] = str(w.relative_to(root))
    how = {"converged": "success", "failed": "failure"}.get(outcome, "stopped")
    loop.record(root, _member(root, t), {"event": "close", "loop": t["id"], "outcome": how, "note": said}, lambda *_: None)
    return True


def open_(root: Path, a) -> int:
    tid, now = a.id, oc.utc_now()
    if not oc.slug_ok(tid) or len(tid) > 16:
        oc.die("a triad's id is a short lowercase name of 2 to 16 characters, such as rent-tents")
    r = reg.load(root)
    if home(root, tid).exists() or any(reg.get(r, member(tid, s)) for s in ALL):
        oc.die(f"there has been a triad '{tid}' already: take another name")
    sides = [s for x in a.side if (s := " ".join(x.split()))]
    if len(sides) != 3 or len({s.lower() for s in sides}) != 3:
        oc.die("three different sides, please: --side once for each scout. From one side they all see the same")
    if len(a.pipe) != 3:
        oc.die("three pipes, please: --pipe once for each scout, from different makers")
    for p in {*a.pipe, *([a.compare] if a.compare else [])}:
        if not reg.pipe_ok(p):
            oc.die(f"unknown pipe '{p}' (one of {', '.join(reg.PIPES)}, or open:<endpoint>)")
        if not _program(root, p):
            oc.die(f"{p} is not installed here (organism doctor)")
    if not a.question.strip():
        oc.die("--question is empty")
    if not 1 <= a.laps <= MAX_LAPS:
        oc.die(f"--laps is 1 to {MAX_LAPS}")
    rid = pil.pick_request(root, a.request)
    if not spend._is_open(root, rid or ""):
        oc.die('a triad belongs to something the owner asked for and that is still open: --request ID (organism request open "...")')
    makers = [checks.maker(p, _model(root, p)) for p in a.pipe]
    fourth = a.compare or _fourth(root, a.pipe)
    own = not fourth or checks.maker(fourth, _model(root, fourth)) in {*makers, None}
    costs = [_likely(root, tid, p) for p in [*a.pipe, fourth or a.pipe[0]]]
    lap = sum(c for c, _ in costs)
    budget = a.budget if a.budget is not None else spend.settings(root)["limits"].get("triad")
    print(f"triad {tid}: {_count(makers)}")
    for seat, p, m, s in zip(SEATS, a.pipe, makers, sides):
        print(f"  {seat}  {p:<12} {m or 'maker not known':<16} {s}")
    print("  compared by " + (f"{fourth}, {'which has no scout out' if not own else 'whose maker has a scout out too'}" if fourth
                              else "the scouts' own programs in turn, with the names hidden: no other maker is connected"))
    if lap or budget is not None:
        print(f"  likely cost: {money(lap)} for one lap, {money(lap * a.laps)} for all {a.laps}" + ("" if all(k for _, k in costs) else
              " (a first guess: not every pipe has a history)") + (f". It stops at {money(budget)}" if budget is not None else ". No budget is set"))
    else:
        print("  cost: part of your plan, or your own models")
    held = budget is not None or any(k in spend.settings(root)["limits"] for k in ("month", "day", "session"))
    if held and (quiet := _silent(root, [*a.pipe, fourth or a.pipe[0]])):
        print(f"  {' and '.join(quiet)} {'does' if len(quiet) == 1 else 'do'} not say what a session costs, so a budget cannot hold "
              f"{'it' if len(quiet) == 1 else 'them'}: nothing starts on {'it' if len(quiet) == 1 else 'them'} until you set a "
              f"price: organism spend price {quiet[0]} --in N --out N")
    if a.dry_run:
        return 0
    if held and quiet:
        oc.die(f"set a price for {' and '.join(quiet)} first (organism spend price), or choose other pipes", 5)
    if os.environ.get("ORGANISM_MEMBER") and (share := spend.Book(root).share()) >= spend.CONSERVE:
        oc.die(f"{share:.0%} of this month's spend limit is used: start nothing new (organism spend show)", 5)
    import install as hooks_install
    import scaffold
    name = (pil.read_json(root / ".organism" / "organism.json") or {}).get("name", "")
    with reg.locked(root):
        r = reg.load(root)
        new = [{"id": member(tid, s), "kind": "scout", "dir": f"triads/{tid}/{s}", "parent": "root", "level": 1, "pipe": p, "binder": b,
                "owns": [f"triads/{tid}/{s}/**"], "created_at": now, "status": "ACTIVE", "certification": None, "triad": tid}
               for s, p, b in zip(ALL, [*a.pipe, fourth or a.pipe[0]], [*sides, "Compare what the scouts found, without knowing who they are."])]
        probs = [x for m in new for x in reg.owns_conflicts(r, m["owns"], "root")]
        if probs:
            oc.die("ownership: " + "; ".join(probs))
        for m in new:
            scaffold.write_member(root, m, name=name, anti_binder="Finding what was expected.")
        r["members"] += new
        reg.save(r, root)
    # ripgrep, which several programs search with, then leaves the triad out; inside its own folder a scout still finds its files
    (home(root, tid) / ".ignore").write_text("*\n")
    for s in ALL:
        (home(root, tid) / s / ".ignore").write_text("!*\n")
    hooks_install.install(root, [home(root, tid) / s for s in ALL])
    if a.budget is not None:
        _set_budget(root, tid, a.budget)
    t = {"schema": 1, "id": tid, "question": " ".join(a.question.split()), "request": rid, "sides": sides, "pipes": a.pipe, "fourth": fourth,
         "laps_max": a.laps, "opened_at": now, "opened_by": os.environ.get("ORGANISM_MEMBER") or "owner", "unattended": spend.unattended(),
         "status": "out", "waiting": "", "outcome": None, "why": "", "ended_at": None, "laps": [], "findings": {}, "agreed": [], "open": [],
         "tensions": [], "led_nowhere": [], "dead_ends": [], "numbers": 0, "followed": [],
         "marks": {k: secrets.token_hex(8) for k in (*SEATS, "record")}}
    _begin(root, t)
    _new_lap(t)
    save(root, t)
    t = step(root, tid)
    out = [s for s in SEATS if t["laps"][-1]["scouts"][s]["state"] == "out"]
    print(f"{len(out)} of 3 scouts {'is' if len(out) == 1 else 'are'} out" + (f"; the others follow: {t['waiting']}" if t["waiting"] else "")
          + f". Where it is: organism triad show {tid}")
    return 0


def _count(makers: list) -> str:
    known = {m for m in makers if m}
    s = f"3 scouts, {len(known)} maker{'s' * (len(known) != 1)}" + (f" ({', '.join(sorted(known))})" if known else "")
    return s + ("" if len(known) > 1 else ". What they agree on will read \"seen once\": models from one maker share their mistakes")


# --- reading ---

def view(root: Path, t: dict) -> dict:
    """What there is to show; front-ends read it as organism triad show --json."""
    lap, f, base = t["laps"][-1], t["findings"], f"{root.resolve()}/"
    judges = [x["compare"] for x in t["laps"] if x["compare"]["state"] == "in"]
    out_makers = {s.get("maker") for x in t["laps"] for s in x["scouts"].values()}

    def who(ids):
        return [{"finding": i, "scout": f[i]["seat"], "pipe": f[i]["pipe"], "maker": f[i]["maker"], "claim": f[i]["claim"],
                 "evidence": [e[len(base):] if e.startswith(base) else e for e in f[i]["evidence"]], "holds_where": f[i]["holds_where"], "counts": f[i]["counts"]} for i in ids]

    def point(q, n=None):
        return {**({"n": n} if n else {}), "id": q["id"], "question": q["question"], "settled_by": q["settled_by"], "asked": q["asked"],
                "sides": [{"way": "abcd"[k] if k < 4 else str(k), "position": s["position"], "leads_to": s["leads_to"], "from": who(s["findings"])}
                          for k, s in enumerate(q["sides"])]}
    agreed = []
    for a in t["agreed"]:
        ids = [i for i in a["quotes"] if f[i]["counts"]]
        makers = sorted({f[i]["maker"] for i in ids} - {None})
        agreed.append({"claim": a["claim"], "seen": "again" if len(makers) > 1 else "once", "makers": makers,
                       "scouts": len({f[i]["seat"] for i in ids}), "lap": a["lap"],
                       "from": [{**x, "quote": a["quotes"][x["finding"]]} for x in who(a["quotes"])]})
    return {
        "id": t["id"], "question": t["question"], "request": t["request"], "status": t["status"], "outcome": t["outcome"], "why": t["why"],
        "opened_at": t["opened_at"], "ended_at": t["ended_at"], "lap": lap["lap"], "laps": t["laps_max"], "phase": lap["phase"],
        "waiting": t["waiting"], "cost": _cost(root, t["id"]),
        "scouts": [{"scout": s, "side": t["sides"][k], "pipe": t["pipes"][k],
                    **{x: lap["scouts"][s].get(x) for x in ("state", "why", "tries", "maker", "looked")}} for k, s in enumerate(SEATS)],
        "compare": {"state": lap["compare"]["state"], "why": lap["compare"]["why"], "by": [{"pipe": j["pipe"], "maker": j["maker"],
                    "has_scout_out": j["maker"] in out_makers} for j in judges]},
        "agreed": agreed, "tensions": [point(q, n) for n, q in enumerate(t["tensions"], 1)], "unclear": [point(q) for q in t["open"]],
        "led_nowhere": [x["why"] for x in t["led_nowhere"]] + t["dead_ends"], "followed": t["followed"],
        "for_canon": [f"{'PROVISIONAL' if a['seen'] == 'again' else 'PRELIMINARY'} ({a['scouts']} scouts, {len(a['makers']) or 'no known'} maker"
                      f"{'s' * (len(a['makers']) != 1)}; triad {t['id']}): {a['claim']}" for a in agreed]}


def _n(n: int, word: str) -> str:
    return f"{n} {word}{'s' * (n != 1)}"


def headline(v: dict) -> str:
    agreed, left = _n(len(v["agreed"]), "point"), _n(len(v["unclear"]), "point")
    if v["outcome"] == "converged":
        return f"They converge on {agreed}." if v["agreed"] else "They found nothing that holds, and nothing is left open."
    if v["outcome"] == "tension":
        n = len(v["tensions"])
        return f"{_n(n, 'way')} stay{'s' * (n == 1)} open, with good reasons on both sides." + (
            f" They agree on {agreed}." if v["agreed"] else "") + (f" {left} unclear." if v["unclear"] else "")
    if v["outcome"] == "limit":
        why = {"laps": f"It stopped after {_n(v['lap'], 'lap')}", "money": "Its budget is used up"}.get(v["why"], "Nobody could tell")
        return f"{why}. {left} {'is' if len(v['unclear']) == 1 else 'are'} still unclear" + (f", {agreed} agreed." if v["agreed"] else ".")
    return f"It could not finish: {v['why']}" if v["outcome"] == "failed" else "You stopped it." if v["outcome"] == "stopped" else \
        {"scouts": "The scouts are out.", "compare": "Their findings are being compared."}.get(v["phase"], "")


def _print(v: dict) -> None:
    c = v["cost"]
    spent = money(c["used"]) + (f" of {money(c['budget'])}" if c["budget"] is not None else "") + (f", {c['not_known']} not known" if c["not_known"] else "")
    print(f"{v['question']}\n{headline(v)}  (lap {v['lap']} of {v['laps']}, {spent})")
    if v["waiting"]:
        print(f"waiting: {v['waiting']}")
    print()
    for s in v["scouts"]:
        how = {"waiting": "waits", "out": "out", "in": "has handed in", "failed": "failed"}[s["state"]]
        note = s["why"] or (f"{s['looked']}, so it supports no agreement" if s["looked"] else
                            "its log does not say whether it looked at the others" if s["state"] == "in" and s["looked"] is None else "")
        print(f"  {s['scout']}  {s['pipe']:<12} {how:<14} {s['side']}" + (f"  ({note})" if note else ""))
    for title, rows in (("Agreed", v["agreed"]), ("Open, and worth following", v["tensions"]), ("Still unclear", v["unclear"])):
        if rows:
            print(f"\n{title}")
        for x in rows:
            if "claim" in x:
                print(f"  {x['claim']}  Seen {x['seen']}" + (f" ({', '.join(x['makers'])})" if x["makers"] else ""))
                for q in x["from"]:
                    print(f"      {q['pipe']}: \"{q['quote']}\"" + (f"  [{', '.join(q['evidence'])}]" if q["evidence"] else "  [no evidence]"))
                continue
            print(f"  {str(x['n']) + '. ' if x.get('n') else ''}{x['question']}")
            for s in x["sides"]:
                print(f"      {s['way']}  {s['position']}  ({', '.join(dict.fromkeys(q['pipe'] for q in s['from']))})"
                      + (f"  leads to: {s['leads_to']}" if s["leads_to"] else ""))
            if x["settled_by"]:
                print(f"      would settle it: {x['settled_by']}")
    if v["led_nowhere"]:
        print("\nLed nowhere\n" + "\n".join(f"  {x}" for x in v["led_nowhere"]))
    if v["compare"]["by"]:
        own = any(j["has_scout_out"] for j in v["compare"]["by"])
        print(f"\nCompared by {', '.join(dict.fromkeys(j['pipe'] for j in v['compare']['by']))}, names hidden."
              + (" It had a scout of its own out: connect a fourth maker to avoid that." if own else ""))
    for x in v["followed"]:
        print(f"{x['at'][:10]}: you chose to follow {x['n']}, {x['way']}")
    if v["status"] == "back":
        print("\nNext:" + (f"\n  organism triad follow {v['id']} 1 --way a|b|both" if v["tensions"] and not v["followed"] else "")
              + (f"\n  organism triad more {v['id']}" + {"money": " --budget N"}.get(v["why"], "" if v["outcome"] == "failed" else " --laps 1")
                 if v["unclear"] or v["why"] == "money" or v["outcome"] == "failed" else "")
              + f"\n  organism triad close {v['id']}")


# --- the other commands ---

def follow(root: Path, tid: str, n: int, way: str) -> int:
    with _locked(root, tid):
        t = load(root, tid)
        if t["status"] != "back" or not 1 <= n <= len(t["tensions"]):
            oc.die(f"there is no open way {n} to follow (organism triad show {tid})")
        x = view(root, t)["tensions"][n - 1]
        chosen = [s for s in x["sides"] if way in ("both", "all", s["way"])]
        if not chosen:
            oc.die(f"--way is one of {', '.join(s['way'] for s in x['sides'])} or both")
        if any(y["n"] == n for y in t["followed"]):
            oc.die("you have chosen for this one already")
        w = wall.write_wall(root, "owner", "root", "DIRECTION", {
            "triad": tid, "question": x["question"], "way": way, "message": "; ".join(s["position"] for s in chosen),
            "do": [s["leads_to"] for s in chosen], "settled_by": x["settled_by"],
            "evidence": sorted({e for s in chosen for q in s["from"] for e in q["evidence"]})},
            ["F-CT-6: the owner chose this way", "F-CT-5: following it is how it gets settled"],
            {"statement": "; ".join(s["position"] for s in x["sides"] if s not in chosen) or "wait until it is settled",
             "why_rejected": "the owner follows this one first", "resurrection_condition": x["settled_by"]}, request=t["request"])
        t["followed"].append({"n": n, "way": way, "question": x["question"], "at": oc.utc_now(), "wall": str(w.relative_to(root))})
        _ack(root, t, "result_wall", f"the owner follows {n}, {way}")
        save(root, t)
    print(f"{w.relative_to(root)}\n" + "\n".join(f"  {s['leads_to']}" for s in chosen))
    return 0


def more(root: Path, tid: str, laps: int, budget: float) -> int:
    if budget and spend.member_here(root):
        oc.die("only the owner gives a triad more money: tell them the command")
    with _locked(root, tid):
        t = load(root, tid)
        if t["status"] == "closed":
            oc.die("it is closed: open a new one")
        if laps < 0 or not laps and not budget and t["outcome"] != "failed":
            oc.die("--laps N, --budget N or both")
        has = _cost(root, tid)["budget"]
        if t["status"] == "back" and not t["open"] and t["laps"][-1]["phase"] == "done":
            oc.die("nothing is unclear: there is nothing to ask again" + (f". Choose a way: organism triad follow {tid}" if t["tensions"] else ""))
        if budget and has is not None:
            _set_budget(root, tid, has + budget)
        t["laps_max"] += laps
        if t["status"] == "back":
            _ack(root, t, "result_wall", "the owner sent it out again")
            t.update(status="out", outcome=None, why="", ended_at=None)
            for s in [*t["laps"][-1]["scouts"].values(), t["laps"][-1]["compare"]]:      # a lap that was cut off goes on where it was
                if s["state"] == "failed":
                    s.update(state="waiting", tries=0, problems=[], not_before="")
            _begin(root, t)
        save(root, t)
    _print(view(root, step(root, tid)))
    return 0


def compare_now(root: Path, tid: str) -> int:
    with _locked(root, tid):
        t = load(root, tid)
        lap = t["laps"][-1]
        out = [s for s in SEATS if lap["scouts"][s]["state"] in ("out", "waiting")]
        if t["status"] != "out" or lap["phase"] != "scouts":
            oc.die("it does not wait for any scout now")
        if sum(lap["scouts"][s]["state"] == "in" for s in SEATS) < 2:
            oc.die("fewer than two scouts have handed in: there is nothing to compare yet")
        for s in out:
            _stop(root, tid, s)
            lap["scouts"][s].update(state="failed", why="it was not waited for")
        save(root, t)
    _print(view(root, step(root, tid)))
    return 0


def _stop(root: Path, tid: str, seat: str) -> None:
    import meter
    for e in sessions.alive(root, member(tid, seat)):
        meter._stop(e)


def close(root: Path, tid: str) -> int:
    with _locked(root, tid):
        t = load(root, tid)
        if t["status"] == "closed":
            oc.die("it is closed already")
        if t["status"] == "out":
            _end(root, t, "stopped", "")
        t["status"] = "closed"
        t["closed_at"] = oc.utc_now()
        save(root, t)
        for s in ALL:
            _stop(root, tid, s)
        _ack(root, t, "result_wall", "closed")
        with reg.locked(root):
            r = reg.load(root)
            for m in r["members"]:
                if m.get("triad") == tid:
                    m["status"] = "RETIRED"
            reg.save(r, root)
    print(f"triad {tid} is closed. What it found stays in triads/{tid}/")
    return 0


def news(root: Path) -> list[dict]:
    """For organism alert: triads that are back and have not been looked at, and those that cannot go on by themselves."""
    return [{"id": t["id"], "status": t["status"], "outcome": t["outcome"], "ended_at": t["ended_at"], "waiting": t["waiting"], "title": headline(v),
             "question": t["question"], "why": t["why"], "tensions": len(v["tensions"]), "unclear": len(v["unclear"])}
            for t in every(root) if (t["status"] == "back" and not t["followed"]) or (t["status"] == "out" and t["waiting"])
            for v in [view(root, t)]]


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0 if argv else 2
    root, cmd, rest = oc.org_root(), argv[0], argv[1:]
    me = os.environ.get("ORGANISM_MEMBER")
    if me and (reg.get(reg.load(root), me) or {}).get("kind") == "scout":
        oc.die("a scout works alone: hand in your file, the triad does the rest")
    ap = argparse.ArgumentParser(prog=f"organism triad {cmd}")
    if cmd == "list":
        ap.add_argument("--all", action="store_true")
        ap.add_argument("--json", action="store_true")
        a = ap.parse_args(rest)
        rows = [view(root, t) for t in every(root) if a.all or t["status"] != "closed"]
        if a.json:
            print(json.dumps(rows, indent=2, ensure_ascii=False))
            return 0
        for v in rows:
            print(f"{v['id']:<17} {v['status']:<7} {headline(v)}")
        print(f"triads: {len(rows)}")
        return 0
    global WATCHED
    WATCHED = cmd in ("open", "more", "follow", "compare")     # show is polled by front-ends: it watches nothing
    if cmd == "step":
        ap.add_argument("id", nargs="?")
        a = ap.parse_args(rest)
        for t in [load(root, a.id)] if a.id else every(root):
            if t["status"] == "out":
                t = step(root, t["id"])
                print(f"{t['id']}: {headline(view(root, t))}" + (f" waiting: {t['waiting']}" if t["waiting"] else ""))
        return 0
    if cmd not in ("open", "show", "follow", "more", "compare", "close"):
        print(__doc__, file=sys.stderr)
        return 2
    ap.add_argument("id")
    if cmd == "open":
        ap.add_argument("--question", required=True)
        ap.add_argument("--side", action="append", default=[])
        ap.add_argument("--pipe", action="append", default=[])
        ap.add_argument("--request")
        ap.add_argument("--laps", type=int, default=3)
        ap.add_argument("--budget", type=spend._amount)
        ap.add_argument("--compare")
        ap.add_argument("--dry-run", action="store_true")
    if cmd == "show":
        ap.add_argument("--json", action="store_true")
    if cmd == "follow":
        ap.add_argument("n", type=int)
        ap.add_argument("--way", required=True)
    if cmd == "more":
        ap.add_argument("--laps", type=int, default=0)
        ap.add_argument("--budget", type=spend._amount, default=0)
    a = ap.parse_args(rest)
    if cmd != "show" and me not in (None, "root"):
        oc.die("only root and the owner send out a triad: write a wall to root")
    if cmd == "open":
        return open_(root, a)
    if cmd == "show":
        t = load(root, a.id)
        v = view(root, step(root, a.id) if t["status"] == "out" else t)
        print(json.dumps(v, indent=2, ensure_ascii=False)) if a.json else _print(v)
        return 0
    if cmd == "follow":
        return follow(root, a.id, a.n, a.way)
    if cmd == "more":
        return more(root, a.id, a.laps, a.budget or 0)
    return compare_now(root, a.id) if cmd == "compare" else close(root, a.id)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
