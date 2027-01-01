#!/usr/bin/env python3
"""organism alert — what the owner should know now. An alert is worked out from how things stand, so it goes away by
itself as soon as it is no longer true.

  organism alert list [--json]     what is true now, what needs you first
  organism alert check             look again and send what is new (cron; also after every session and every stop)
  organism alert quiet <key>       you have decided to leave it: it stays listed, but no longer needs you
  organism alert test              send a test message, to see that it reaches you

  needs you  the month is spent; the limits were changed past the command; a triad is back with something to choose
  once       three quarters or nine tenths of the month are used; a pipe refuses its key, has no credit left, is used up
             for now, or does not answer; a triad is back and agrees, or could not finish
  quiet      a day or a member has reached its own limit; at this pace the month runs out early; a plan is 80% used; a loop
             costs money and gets no closer; a cost is not known; timers wait because there is no limit;
             a triad waits for room or money
The first two are sent, each of them once: with $ORGANISM_ALERT_CMD (run with the text as its argument) if that is set, else
to your Telegram chat if that is set up (integrations/telegram; `once` arrives without a sound). Without either they wait,
and go out when there is one if they are still true.
Raised, cleared and sent alerts go to logs/alerts.jsonl.
"""
from __future__ import annotations

import fcntl
import json
import os
import shlex
import subprocess
import sys
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
KIT = HERE.parents[1]
sys.path[:0] = [str(KIT / "core" / d) for d in ("spend", "loops", "pillars", "registry", "triads")]
import spend  # noqa: E402
from spend import oc, pil, money  # noqa: E402

NEEDS, ONCE, QUIET = "needs you", "once", "quiet"
NAMES = {"claude": "Claude", "codex": "Codex", "gemini": "Gemini", "antigravity": "Antigravity", "grok": "Grok",
         "open": "Your own model"}
WINDOWS = {"five_hour": ("5 hours", 5), "seven_day": ("week", 168)}      # Claude's plan: how each is named, and its hours
PLAN_NEARLY = 0.8
STALE_H = 24            # CONVENTION: "used up for now" and "no answer" are not taken for true any longer than this
TRIES = 5               # a message that cannot be delivered is tried again on the next checks, this often


def _name(pipe: str) -> str:
    base, _, end = pipe.partition(":")
    return NAMES.get(base, base) + (f" ({end})" if end else "")


def _day(iso: str) -> str:
    return datetime.strptime(iso[:10], "%Y-%m-%d").strftime("%-d %B")


def _at(epoch: float) -> str:
    t = datetime.fromtimestamp(epoch, timezone.utc)
    return t.strftime("%H:%M UTC" if t - datetime.now(timezone.utc) < timedelta(hours=20) else "%-d %B, %H:%M UTC")


def _next_month() -> str:
    n = datetime.now(timezone.utc)
    return f"1 {(n.replace(day=1) + timedelta(days=32)).strftime('%B')}"


def _few(names) -> str:
    n = list(dict.fromkeys(names))
    return ", ".join(n[:4]) + (f" and {len(n) - 4} more" if len(n) > 4 else "")


# --- what is true now ---

def _money(b: spend.Book) -> list[dict]:
    out, lim = [], b.set["limits"]
    if not b.set["trusted"]:
        out.append({"key": "spend-settings", "level": NEEDS, "title": "The spend limits were changed past the command",
                    "detail": "Timers and wake-ups wait until you have looked at them and set the month again.",
                    "do": ["organism spend limit", "organism spend limit --month N"]})
    elif "month" not in lim and any(s.get("key") == spend.NO_LIMIT and s.get("status") in _surprise().OPEN
                                    for _, s in _surprise().iter_surprises(b.root)):
        out.append({"key": "spend-no-limit", "level": QUIET, "title": "Timers and wake-ups wait for a monthly limit",
                    "detail": "What you start yourself runs.", "do": ["organism spend limit --month N"]})
    pace, late = b.pace(), ""
    if pace:
        late = f"At this pace it runs out on {_day(pace['runs_out_on'])}." if pace["runs_out_on"] else "At this pace it lasts the month."
    for s in b.scopes():
        n, gone, name = s["limit"], s["used"] + s["running"], s["scope"]
        if not n or name.startswith("triad "):     # (a triad that used up its budget is back, and says so itself)
            continue                       # a limit of 0 is a choice, not news
        stopped = [x["member"] for x in b.lines if x.get("stopped") == name
                   and (name != "day" or x["ts"].startswith(b.day))]
        saving = [r for r in b.held if r.get("stopping_for") == name]
        more = ([f"{_few(r['member'] for r in saving)} {'is' if len(saving) == 1 else 'are'} saving, and "
                 f"{'stops' if len(saving) == 1 else 'stop'} by {max(r['stops_at'] for r in saving)[11:16]} UTC."] if saving else []) + (
                [f"Stopped: {_few(stopped)}."] if stopped else [])
        a = {"limit": n, "used": round(gone, 6), "stopped": sorted(set(stopped))}
        if name == "month":
            share, k = gone / n, {"key": "spend-month", "do": ["organism spend limit --month N"]}
            if share >= 1:
                out.append({**a, **k, "level": NEEDS, "title": f"This month's {money(n)} is spent", "episode": f"{b.month} {n} 100",
                            "detail": " ".join([*more, "Root still answers you. Raise the limit, or wait until "
                                                       f"{_next_month()}."]),
                            "do": [*k["do"], "organism alert quiet spend-month"],
                            "if_quiet": f"Everyone waits until {_next_month()}"})
            elif share >= spend.WIND_DOWN:
                out.append({**a, **k, "level": ONCE, "title": f"{money(n - gone)} left of this month's {money(n)}",
                            "detail": "Only work for an open request starts. Open work gets finished.", "episode": f"{b.month} {n} 90"})
            elif share >= spend.CONSERVE:
                out.append({**a, **k, "level": ONCE, "title": f"Three quarters of this month's {money(n)} is spent",
                            "detail": f"Members open no new loops. {late}".strip(), "episode": f"{b.month} {n} 75"})
            elif pace and pace["runs_out_on"]:
                out.append({**a, **k, "key": "spend-pace", "level": QUIET, "detail": f"{money(gone)} is spent so far.",
                            "title": f"At this pace this month's {money(n)} runs out on {_day(pace['runs_out_on'])}"})
        elif gone >= n and name == "day":
            out.append({**a, "key": "spend-day", "level": QUIET, "title": f"Today's {money(n)} is spent", "episode": f"{b.day} {n}",
                        "detail": " ".join([*more, "Billed work starts again tomorrow (UTC)."]), "do": ["organism spend limit --day N"]})
        elif gone >= n:
            out.append({**a, "key": f"spend-member:{name}", "level": QUIET, "title": f"{name} has spent its {money(n)}",
                        "detail": " ".join([*more, "It waits, with everyone under it. The others go on."]), "member": name,
                        "episode": f"{b.month} {n}", "do": [f"organism spend limit --member {name} N"]})
    for pipe in sorted({x["pipe"] for x in b.lines}):
        n = sum(x["pipe"] == pipe and spend.cost_of(x, b.set["prices"]) is None for x in b.lines)
        if n:
            out.append({"key": f"cost-unknown:{pipe}", "level": QUIET, "pipe": pipe, "sessions": n,
                        "title": f"{_name(pipe)} does not say what it costs",
                        "detail": f"{n} session{'s' * (n != 1)} this month {'are' if n != 1 else 'is'} not in the total. "
                                  f"Set a price to count {'them' if n != 1 else 'it'}.",
                        "do": [f"organism spend price {pipe} --in N --out N"]})
    return out


def _plan(b: spend.Book, pipe: str) -> tuple[str, float, float | None] | None:
    """The fullest window of this pipe's plan that has not started again since it was read: name, share, until."""
    x = next((x for x in reversed(b.all) if x["pipe"] == pipe and x.get("plan")), None)
    now, best = datetime.now(timezone.utc).timestamp(), None
    for w, used in (x["plan"] if x else {}).items():
        name, hours = WINDOWS.get(w, (w.replace("_", " "), 168))
        until = (x.get("plan_until") or {}).get(w)
        end = until or pil.parse_ts(x["ts"]).timestamp() + 3600 * hours
        if used is not None and end > now and (best is None or used > best[1]):
            best = (name, used, until)
    return best


def _pipes(b: spend.Book) -> list[dict]:
    out = []
    home = {}
    for m in spend.reg.members(b.registry):
        if m.get("status") != "RETIRED":
            home.setdefault(m.get("pipe") or "claude", []).append(m["id"])
    for pipe in sorted({x["pipe"] for x in b.all} | {r["pipe"] for r in b.held}):
        bad = []                                   # the unbroken run of failures at the end, newest first
        for x in reversed([x for x in b.all if x["pipe"] == pipe and not x.get("stopped")]):
            if not x.get("trouble"):
                break
            bad.append(x)
        live = [r for r in b.held if r["pipe"] == pipe]
        if any((r.get("spent") or 0) > 0 and not r.get("trouble") for r in live):
            bad = []                               # one is working right now
        sick = [r for r in live if r.get("trouble") and spend.minutes(r["trouble"]["since"]) >= 2]
        plan, name = _plan(b, pipe), _name(pipe)
        if bad or sick:
            kind = bad[0]["trouble"] if bad else sick[0]["trouble"]["kind"]
            last = bad[0]["ts"] if bad else oc.utc_now()
            x = bad[0] if bad and kind == "limit" else {}
            until = max((x.get("plan_until", {}).get(w, 0) for w, used in (x.get("plan") or {}).items() if (used or 0) >= 1), default=0)
            fresh = (pil.age_hours(last) or 0) < STALE_H if not until else until > datetime.now(timezone.utc).timestamp()
            if fresh or (kind in ("key", "credit") and pipe in home):
                n = len(home.get(pipe, []))
                who = f"{n} member{'s' * (n != 1)} run{'s' * (n == 1)} on it. " if n else ""
                title, detail = {
                    "key": (f"{name} refuses the key", "Put a working key in .env, or log in again."),
                    "credit": (f"{name} has no credit left", "Add credit with the provider."),
                    "limit": (f"{name} is used up until {_at(until)}" if until else f"{name} is used up for now",
                              "Wait, or send the work through another pipe."),
                    "down": (f"{name} is not answering", "Try again, or send the work through another pipe."),
                }.get(kind, (f"{name} ends with an error", "The log says why: " + (bad[0]["log"] if bad else sick[0]["log"])))
                out.append({"key": f"pipe:{pipe}", "level": ONCE, "pipe": pipe, "kind": kind, "members": n, "title": title,
                            "detail": who + detail, "log": bad[0]["log"] if bad else sick[0]["log"],
                            "episode": f"{kind} " + (bad[-1]["ts"] if bad else min(r["trouble"]["since"] for r in sick)),
                            "do": ["export ORGANISM_PIPE_OVERRIDE=<another pipe>"] if kind in ("limit", "down") else []})
                continue
        if plan and plan[1] >= PLAN_NEARLY:
            out.append({"key": f"plan:{pipe}", "level": QUIET, "pipe": pipe, "used": plan[1],
                        "title": f"{name}'s plan is {plan[1]:.0%} used ({plan[0]})",
                        "detail": f"It fills up again at {_at(plan[2])}." if plan[2] else "", "do": []})
    return out


def _loops(b: spend.Book) -> list[dict]:
    import loop
    out = []
    for x in loop.all_loops(b.root):
        if x["verdict"] not in ("stalled", "circling") or x.get("by_hand"):
            continue
        low = min(lap["left"] for lap in x["laps"])
        since = next(lap for lap in x["laps"] if lap["left"] == low)           # the last lap that got closer
        cost = sum(spend.cost_of(y, b.set["prices"]) or 0 for y in b.all if y["member"] == x["member"] and y["ts"] > since["at"])
        cost += b.running({x["member"]})
        if cost > 0:
            n, id_ = x["lap"] - since["lap"], x["id"]
            out.append({"key": f"loop:{x['member']}:{id_}", "level": QUIET, "member": x["member"], "loop": id_, "cost": round(cost, 6),
                        "title": f"Loop {id_} costs money and gets no closer",
                        "detail": f"{n} lap{'s' * (n != 1)} since it last did, {x['left']} left"
                                  + (f", {_few(x['back'])} came back" if x["back"] else "")
                                  + f". {x['member']} has used {money(cost)} since then.",
                        "do": [f"organism loop show {id_} --member {x['member']}",
                               f"organism loop close {id_} --member {x['member']} --outcome stopped"]})
    return out


def _triads(b: spend.Book) -> list[dict]:
    import triad
    out = []
    for t in triad.news(b.root):
        show, close = f"organism triad show {t['id']}", f"organism triad close {t['id']}"
        a = {"key": f"triad:{t['id']}", "triad": t["id"], "question": t["question"], "episode": t["ended_at"] or "", "do": [show, close]}
        if t["status"] == "out":
            out.append({**a, "key": f"triad-waits:{t['id']}", "level": QUIET, "title": f"Triad {t['id']} waits", "detail": t["waiting"]})
            continue
        if t["tensions"]:
            a["do"] = [show, f"organism triad follow {t['id']} 1 --way a|b|both"]
        elif t["unclear"] or t["why"] == "money" or t["outcome"] == "failed":
            a["do"] = [show, f"organism triad more {t['id']}" + (" --budget N" if t["why"] == "money" else " --laps 1" * (t["outcome"] != "failed")), close]
        out.append({**a, "level": ONCE if t["outcome"] in ("converged", "failed") else NEEDS, "title": f"Triad {t['id']} is back",
                    "detail": f"{t['question']} {t['title']}", "if_quiet": f"Triad {t['id']} is back"})
    return out


def _surprise():
    import surprise
    return surprise


def now(root: Path) -> list[dict]:
    b = spend.Book(root)
    found = []
    for part in (_money, _triads, _pipes, _loops):
        try:
            found += part(b)
        except (ValueError, KeyError, TypeError) as e:      # one damaged record must not hide the other alerts
            found.append({"key": f"alerts{part.__name__}", "level": QUIET, "title": "Some alerts could not be worked out",
                          "detail": f"{part.__name__[1:]}: {type(e).__name__}. organism doctor may say more.", "do": ["organism doctor"]})
    return sorted(found, key=lambda a: [NEEDS, ONCE, QUIET].index(a["level"]))


# --- what has been said already ---

@contextmanager
def _state(root: Path):
    d = root / ".organism" / "run"
    d.mkdir(parents=True, exist_ok=True)
    with open(d / "alerts.lock", "w") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        s = pil.read_json(d / "alerts.json")
        s = s if isinstance(s, dict) else {}
        for k in ("open", "told", "quiet"):
            s.setdefault(k, {})
        before = json.dumps(s, sort_keys=True)
        yield s
        old = (datetime.now(timezone.utc) - timedelta(days=62)).strftime("%Y-%m-%dT%H:%M:%SZ")
        for k in ("told", "quiet"):
            s[k] = {e: v for e, v in s[k].items() if v["at"] > old}
        if json.dumps(s, sort_keys=True) != before:
            pil.write_json(d / "alerts.json", s)


def _log(root: Path, event: str, a: dict) -> None:
    (root / "logs").mkdir(exist_ok=True)
    with open(root / "logs" / "alerts.jsonl", "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"ts": oc.utc_now(), "event": event, "key": a["key"], "title": a["title"]}, ensure_ascii=False) + "\n")


def _which(a: dict) -> str:
    return f"{a['key']} | {a.get('episode', '')}"


def look(root: Path) -> list[dict]:
    """What is true now, with since when; notes what is new and what has gone."""
    found = now(root)
    with _state(root) as s:
        for a in found:
            if _which(a) in s["quiet"] and a["level"] != QUIET:
                a["level"], a["title"] = QUIET, a.get("if_quiet") or a["title"]
            if a["key"] not in s["open"]:
                s["open"][a["key"]] = {"since": oc.utc_now(), "title": a["title"]}
                _log(root, "raised", a)
            s["open"][a["key"]]["title"] = a["title"]
            a["since"] = s["open"][a["key"]]["since"]
            a.pop("if_quiet", None)
        keys = {a["key"] for a in found}
        for k in [k for k in s["open"] if k not in keys]:
            _log(root, "cleared", {"key": k, "title": s["open"].pop(k)["title"]})
    return sorted(found, key=lambda a: [NEEDS, ONCE, QUIET].index(a["level"]))


def channel(root: Path) -> tuple[str, str]:
    """Where alerts go: ("command", it), ("Telegram", "") or ("", "")."""
    env = {**spend._env_file(root), **{k: v for k, v in os.environ.items() if v}}
    if env.get("ORGANISM_ALERT_CMD"):
        return "command", env["ORGANISM_ALERT_CMD"]
    chats = (pil.read_json(root / ".organism" / "notify.json") or {}).get("telegram") or {}
    return ("Telegram" if env.get("TELEGRAM_BOT_TOKEN") and (chats.get("default_chat") or env.get("TELEGRAM_CHAT_ID")) else ""), ""


def send(root: Path, text: str, silent: bool = False) -> str:
    """sent | nowhere (no channel is set up) | failed"""
    kind, own = channel(root)
    if not kind:
        return "nowhere"
    cmd = [*shlex.split(own), text] if own else [str(KIT / "integrations" / "telegram" / "notify"), *(["--silent"] * silent), text]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=45, stdin=subprocess.DEVNULL,
                           env={**os.environ, "ORGANISM_ROOT": str(root)})
    except (OSError, subprocess.SubprocessError, ValueError):
        return "failed"
    return "failed" if p.returncode else "sent"


def check(root: Path) -> list[dict]:
    found, new = look(root), []
    if not channel(root)[0]:           # nothing counts as sent, so what is still true then goes out once there is one
        return found
    with _state(root) as s:            # marked before it is sent, so that two checks at once do not both send it
        for a in found:
            t = s["told"].get(_which(a), {"tries": 0})
            if a["level"] != QUIET and not t.get("done") and t["tries"] < TRIES:
                s["told"][_which(a)] = {"at": oc.utc_now(), "done": True, "tries": t["tries"] + 1}
                new.append(a)
    org = (pil.read_json(root / ".organism" / "organism.json") or {}).get("name") or root.name
    for a in new:
        do = "\n".join(a["do"]) if a["level"] == NEEDS else ""
        how = send(root, f"{org}: {a['title']}" + f"\n{a['detail']}" * bool(a["detail"]) + f"\n\n{do}" * bool(do), a["level"] != NEEDS)
        _log(root, how, a)
        if how == "failed":
            with _state(root) as s:
                if _which(a) in s["told"]:
                    s["told"][_which(a)]["done"] = False
    return found


def _print(found: list[dict]) -> None:
    for a in found:
        print(f"{a['level'] if a['level'] == NEEDS else '':<11}{a['title']}")
        for line in [a["detail"]] * bool(a["detail"]) + ["  " + d for d in a["do"]]:
            print(f"{'':<11}{line}")
    if not found:
        print("no alerts")


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0 if argv else 2
    root, cmd, rest = oc.org_root(), argv[0], argv[1:]
    if cmd in ("list", "check") and set(rest) <= {"--json"}:
        spend.settle(root)
        found = (look if cmd == "list" else check)(root)
        if "--json" in rest:
            print(json.dumps(found, indent=2, ensure_ascii=False))
        elif cmd == "list":
            _print(found)
        else:
            print(f"alerts: {len(found)}, {sum(a['level'] == NEEDS for a in found)} need you")
        return 0
    if cmd in ("quiet", "test") and os.environ.get("ORGANISM_MEMBER"):
        oc.die("only the owner does this")
    if cmd == "quiet" and len(rest) == 1:
        a = next((a for a in look(root) if a["key"] == rest[0]), None)
        if not a:
            oc.die(f"no alert '{rest[0]}' now (organism alert list --json shows the keys)")
        with _state(root) as s:
            s["quiet"][_which(a)] = {"at": oc.utc_now()}
        _print([a for a in look(root) if a["key"] == rest[0]])
        return 0
    if cmd == "channel" and not rest:          # used by organism doctor
        print(channel(root)[0])
        return 0
    if cmd == "test" and not rest:
        how = send(root, "organism: this is a test. Alerts reach you here.")
        print({"sent": "sent", "nowhere": "not sent: no channel is set up. Set up Telegram (integrations/telegram/SETUP.md) or "
                                          "set ORGANISM_ALERT_CMD in .env", "failed": "failed: the channel is set up but did not take it"}[how])
        return int(how != "sent")
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
