#!/usr/bin/env python3
"""organism spend — what sessions cost, and the limits every start is held to (US dollars, UTC months).

  organism spend show [--json]                this month: used, held for running sessions, by member, what is not known
  organism spend limit [--month N] [--day N] [--session N] [--member ID N]      N in dollars, or none to remove it
  organism spend price <model|pipe> --in N --out N [--cached N] [--written N]   dollars per million tokens, or --remove
  organism spend settle [--past]              close sessions whose end nobody recorded; --past: also read the logs of
                                              sessions from before spend was tracked

Every session started with `organism water` becomes one line in .organism/spend/ledger.jsonl when it ends. source says
where the cost comes from:
  reported   the program said so                     plan    part of a plan you already pay for: kept, not added up
  estimated  tokens x your price, or for a session   local   a model on your own machine
             cut short at least what was held        none    the model never answered
  unknown    tokens but no price: never counted as free, listed apart; a price set later counts it after all
Limits (.organism/spend/settings.json). Only the owner sets them: the command refuses sessions the kit started.
  month      75%: members open no new loops. 90%: members and timers start work only for an open request. 100%: only
             root starts, and only when the owner starts it.
  day, member (with everything under it)   nothing that is billed starts once it is used up.
  session    passed to Claude Code as its own cap. The other programs have none.
  No monthly limit: what the owner starts runs, and so does what that starts. Timers and wake-ups wait.
  0 is a limit too: nothing that is billed starts, plans and local models do.
Each start holds back its likely cost first (the dearest of the member's last five, or the usual one for its program),
so that several starts at once cannot all count on the same last dollars. `organism water` exits with 5 when a limit refuses a start.
A start is unattended when $ORGANISM_UNATTENDED is 1 or cron is among its parents; set the variable in other timers.
Not seen: sessions you open yourself in a terminal. Set a hard limit with each provider as well.
"""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import ipaddress
import json
import math
import os
import sys
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
KIT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(KIT / "lib"), str(KIT / "core" / "registry"), str(KIT / "core" / "pillars")]
import organism_common as oc  # noqa: E402
import pil  # noqa: E402
import readers  # noqa: E402
import reg  # noqa: E402
import sessions  # noqa: E402

CONSERVE, WIND_DOWN = 0.75, 0.90      # the phases of templates/OPERATING_CYCLE.md, measured in money
FIRST_HOLD = 1.0                      # CONVENTION: held for a pipe that has no history yet
COUNTED = ("reported", "estimated")
NO_LIMIT, CHANGED = "spend-no-limit", "spend-settings-changed"   # keys of the surprises filed here


# --- files ---

def home(root: Path) -> Path:
    d = root / ".organism" / "spend"
    if not (d / ".gitignore").exists():
        oc.atomic_write(d / ".gitignore", "ledger.jsonl\n")
    return d


def _open_dir(root: Path) -> Path:
    return root / ".organism" / "run" / "spend"


@contextmanager
def _locked(root: Path):
    f = root / ".organism" / "run" / "spend.lock"
    f.parent.mkdir(parents=True, exist_ok=True)
    with open(f, "w") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        yield


def ledger(root: Path) -> list[dict]:
    out = []
    f = root / ".organism" / "spend" / "ledger.jsonl"
    for line in (f.read_text(encoding="utf-8", errors="replace").splitlines() if f.exists() else []):
        try:
            e = json.loads(line)
        except ValueError:
            continue                  # a torn line costs only itself
        if isinstance(e, dict) and all(e.get(k) for k in ("ts", "member", "pipe", "source", "tokens")):
            out.append(e)
    return out


def held(root: Path) -> list[dict]:
    """Sessions that are running (or ended without a line yet), each with what is held back for it."""
    found = [(f, pil.read_json(f)) for f in sorted(_open_dir(root).glob("*.json"))]
    return [{**r, "file": f} for f, r in found if isinstance(r, dict)]


def _sum_of(s: dict) -> str:
    return hashlib.sha256(json.dumps({k: v for k, v in s.items() if k != "check"}, sort_keys=True).encode()).hexdigest()


def settings(root: Path) -> dict:
    """limits and prices, and `trusted`: False when the file was edited past the command."""
    p = root / ".organism" / "spend" / "settings.json"
    s = pil.read_json(p)
    ok = isinstance(s, dict) and s.get("check") == _sum_of(s)
    s = s if isinstance(s, dict) else {}
    return {"limits": s.get("limits") or {}, "prices": s.get("prices") or {}, "trusted": ok or not p.exists()}


def _save(root: Path, s: dict) -> None:
    s = {"currency": "USD", "limits": s["limits"], "prices": s["prices"], "set_at": oc.utc_now()}
    pil.write_json(home(root) / "settings.json", {**s, "check": _sum_of(s)})
    import surprise
    surprise.integrate(root, CHANGED, "set again with organism spend")
    if "month" in s["limits"]:
        surprise.integrate(root, NO_LIMIT, "a monthly limit is set")


# --- what a session cost ---

def estimate(models: dict, pipe: str, prices: dict) -> float | None:
    """Tokens x price. None when any model of the session has no price (its own, or one for the whole pipe)."""
    total = 0.0
    for m, t in models.items():
        p = prices.get(m) or prices.get(pipe) or prices.get(pipe.split(":")[0])
        if not p:
            return None
        plain = max(t["in"] - t["cached"] - t["written"], 0)
        total += (plain * p["in"] + t["cached"] * p.get("cached", p["in"]) + t["written"] * p.get("written", p["in"])
                  + t["out"] * p["out"]) / 1e6
    return total if models else None


def cost_of(line: dict, prices: dict) -> float | None:
    """What a ledger line adds to the total; None = not known. A price set later counts for it too."""
    if line.get("source") == "unknown":
        return estimate(line.get("models") or {}, line.get("pipe", ""), prices)
    return float(line.get("cost") or 0) if line.get("source") in COUNTED else 0.0


def _line(root: Path, rec: dict, prices: dict) -> dict:
    log = root / rec["log"]
    r = readers.read(rec["pipe"], log)
    models = {(m or rec.get("model") or rec["pipe"]): t for m, t in r["tokens"].items()}
    billed, cost, source = r["billed"] or rec.get("billing"), r["cost"], "reported"
    if rec.get("billing") == "local":
        cost, source = 0, "local"
    elif not r["worked"]:
        cost, source = 0, "none"
    elif billed == "plan":
        source = "plan"
    elif cost is None or not r["done"]:
        known = [c for c in (cost, estimate(models, rec["pipe"], prices)) if c is not None]
        if not r["done"] and rec.get("hold_from") == "history":
            known.append(rec["hold"])
        cost, source = (max(known), "estimated") if known else (None, "unknown")
    try:
        end = datetime.fromtimestamp(log.stat().st_mtime, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except OSError:
        end = oc.utc_now()
    line = {"ts": max(end, rec.get("started_at") or ""), "started_at": rec.get("started_at"), "member": rec["member"],
            "pipe": rec["pipe"], "model": r["model"] or rec.get("model") or None, "request": rec.get("request"),
            "tokens": {k: sum(t[k] for t in models.values()) for k in ("in", "cached", "written", "out")},
            "cost": None if cost is None else round(cost, 6), "currency": "USD", "source": source,
            "billing": rec.get("billing"),
            "cut": r["worked"] and not r["done"], "session": r["session"], "log": rec["log"]}
    if source == "unknown":
        line["models"] = models       # so that a price set later can still be applied
    if r["plan"]:
        line["plan"] = r["plan"]
    return line


def _write(root: Path, line: dict) -> None:
    with open(home(root) / "ledger.jsonl", "a", encoding="utf-8") as fh:
        fh.write(json.dumps(line, ensure_ascii=False) + "\n")


def close(root: Path, f: Path) -> dict | None:
    """Turn a finished session's record into its ledger line. Safe to call twice: the first call wins."""
    with _locked(root):
        rec = pil.read_json(f)
        if not isinstance(rec, dict):
            return None
        line = _line(root, rec, settings(root)["prices"])
        _write(root, line)
        f.unlink()
        return line


def settle(root: Path, past: bool = False) -> list[dict]:
    done = [close(root, r["file"]) for r in held(root) if not sessions.is_alive(r)]
    if past:
        seen = {x.get("log") for x in ledger(root)} | {r["log"] for r in held(root)}
        live = {e.get("log") for e in sessions.alive(root)}
        f = root / "logs" / "water_audit.jsonl"
        for raw in (f.read_text(encoding="utf-8", errors="replace").splitlines() if f.exists() else []):
            try:
                e = json.loads(raw)
            except ValueError:
                continue
            full = Path(e.get("log") or "")
            log = f"logs/{full.name}"
            if e.get("event") != "launched" or log in seen or str(full) in live or not (root / log).is_file():
                continue
            seen.add(log)
            rec = {"member": e["member"], "pipe": e["pipe"], "model": e.get("model"), "request": e.get("request"),
                   "billing": billing(root, e["pipe"]), "started_at": e["ts"], "log": log}
            with _locked(root):
                done.append(_line(root, rec, settings(root)["prices"]))
                _write(root, done[-1])
    return [x for x in done if x]


# --- who pays, and who starts ---

def billing(root: Path, pipe: str, url: str = "", model: str = "") -> str:
    """key = billed by use, plan = part of a subscription, local = a model on your own machine or network.
    Claude Code's own login can be either; it is taken for a plan until a log says it was billed (then: login)."""
    base, e = pipe.split(":")[0], os.environ
    env = {**_env_file(root), **{k: v for k, v in e.items() if v}}
    if base == "claude":
        if env.get("CLAUDE_USE_SUBSCRIPTION") != "1" and env.get("ANTHROPIC_API_KEY") or any(
                e.get(k) for k in ("ANTHROPIC_AUTH_TOKEN", "CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX")):
            return "key"
        last = next((x for x in reversed(ledger(root)) if x["pipe"] == pipe and x["source"] != "none"
                     and x.get("billing") in ("plan", "login")), None)
        return "plan" if last is None or last["source"] == "plan" else "login"
    if base == "codex":
        a = pil.read_json(Path(e.get("CODEX_HOME") or Path.home() / ".codex") / "auth.json") or {}
        mode = a.get("auth_mode") or ("apikey" if a.get("OPENAI_API_KEY") or not a else "chatgpt")
        return "plan" if str(mode).startswith("chatgpt") and not e.get("CODEX_API_KEY") else "key"
    if base in ("grok", "antigravity"):
        return "plan" if env.get("GROK_AUTH" if base == "grok" else "AGY_AUTH") == "account" else "key"
    if base == "open":
        prices = settings(root)["prices"]
        host = (urlsplit(url).hostname or "") if url else ""
        try:
            near = ipaddress.ip_address(host).is_private
        except ValueError:
            near = host == "localhost" or host.endswith(".local") or (bool(host) and "." not in host)
        return "local" if near and not any(k in prices for k in (model, pipe, base)) else "key"
    return "key"


def _env_file(root: Path) -> dict:
    """The settings in .env; for keys only whether they are there matters, so no value leaves this process."""
    try:
        lines = (root / ".env").read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return {}
    return {m[1]: v for m in map(oc._ENV_LINE.match, lines) if m and (v := m[2].strip().strip("\"'"))}


def unattended() -> bool:
    said = os.environ.get("ORGANISM_UNATTENDED")
    if said:
        return said != "0"
    pid = os.getppid()
    while pid > 1:
        try:
            raw = Path(f"/proc/{pid}/stat").read_text()
        except OSError:
            return False
        if raw[raw.index("(") + 1:raw.rindex(")")].lower() in ("cron", "crond", "atd", "anacron"):
            return True
        pid = int(raw.rsplit(")", 1)[1].split()[1])
    return False


# --- limits ---

class Book:
    """This month and today: what is used and what is held, for the organism and for any branch of it."""

    def __init__(self, root: Path):
        self.root, self.set = root, settings(root)
        now = oc.utc_now()
        self.month, self.day = now[:7], now[:10]
        self.all = ledger(root)
        self.lines = [x for x in self.all if x["ts"].startswith(self.month)]
        self.held = held(root)
        self.registry = reg.load(root)

    def branch(self, mid: str) -> set[str]:
        return {m["id"] for m in reg.members(self.registry)
                if m["id"] == mid or mid in (a["id"] for a in reg.ancestors(self.registry, m["id"]))}

    def used(self, since: str = "", who: set | None = None) -> float:
        return sum(cost_of(x, self.set["prices"]) or 0 for x in self.lines
                   if x["ts"].startswith(since) and (who is None or x["member"] in who))

    def holding(self, who: set | None = None) -> float:
        return sum(r.get("hold") or 0 for r in self.held if who is None or r["member"] in who)

    def scopes(self, mid: str | None = None) -> list[dict]:
        """Every limit that is set (or only those that hold for one member)."""
        lim, out = self.set["limits"], []
        for name, since in (("month", self.month), ("day", self.day)):
            if name in lim:
                out.append({"scope": name, "limit": lim[name], "used": self.used(since), "held": self.holding()})
        for m, n in sorted((lim.get("members") or {}).items()):
            b = self.branch(m)
            if mid is None or mid in b:
                out.append({"scope": m, "limit": n, "used": self.used(who=b), "held": self.holding(b)})
        for s in out:
            s["left"] = round(s["limit"] - s["used"] - s["held"], 6)
        return out

    def share(self) -> float:
        """How much of the month's limit is used or held. 0 without a limit, and with the limit 0 (nothing to use up)."""
        n = self.set["limits"].get("month")
        return (self.used() + self.holding()) / n if n else 0.0

    def likely(self, member: str, pipe: str) -> tuple[float, str]:
        known = [(x["member"], c) for x in self.all if x["pipe"] == pipe and not x.get("cut")
                 and x["source"] in (*COUNTED, "unknown") and (c := cost_of(x, self.set["prices"])) is not None]
        mine, all_ = [c for m, c in known if m == member][-5:], sorted(c for _, c in known[-5:])
        if not all_:
            return FIRST_HOLD, "first"
        return round(max(mine) if mine else all_[len(all_) // 2], 6), "history"

    def unpriced(self, pipe: str) -> bool:
        """The last finished session on this pipe did not say what it cost, and there is still no price for it."""
        last = next((x for x in reversed(self.all) if x["pipe"] == pipe and not x.get("cut")
                     and x["source"] != "none"), None)
        return bool(last) and cost_of(last, self.set["prices"]) is None


def money(n: float) -> str:
    return "under $0.01" if 0 < n < 0.01 else f"${n:,.2f}"


def _name(scope: str) -> str:
    return {"month": "this month's limit", "day": "today's limit"}.get(scope, f"the limit of {scope}")


def _raise(scope: str) -> str:
    return "organism spend limit " + {"month": "--month N", "day": "--day N"}.get(scope, f"--member {scope} N")


def timers_wait(s: dict) -> str:
    """Why nothing may start unattended at all, or ''."""
    if not s["trusted"]:
        return ("the spend limits were changed past the command, so timers and wake-ups wait until the owner sets them "
                "again: organism spend limit --month N")
    if "month" not in s["limits"]:
        return "no monthly limit is set, so timers and wake-ups wait. The owner sets it: organism spend limit --month N"
    return ""


def gate(root: Path, member: str, pipe: str, model: str, url: str, request: str, resume: str, dry: bool) -> dict:
    """May this session start? {"why": "" or the reason, "hold", "hold_from", "cap", "billing", "unattended"}"""
    if not dry:
        settle(root)
    b = Book(root)
    if not b.set["trusted"] and not dry:
        import surprise
        surprise.file_surprise(root, "root", "the spend limits or prices were changed past `organism spend`", "elevated",
                               "every start", {"statement": "trust the edited file", "resurrection_condition": "never",
                                               "why_rejected": "only the owner sets limits"}, key=CHANGED)
    away, pays = unattended(), billing(root, pipe, url, model)
    billed = pays not in ("plan", "local")
    hold, source = b.likely(member, pipe) if billed else (0.0, "history")
    out = {"why": "", "hold": hold, "hold_from": source, "cap": None, "billing": pays, "unattended": away}
    if away and (why := timers_wait(b.set)):
        return {**out, "why": why}
    if not billed:
        return out
    session = b.set["limits"].get("session")
    if session is not None and pipe == "claude":
        out["hold"] = hold = min(hold, session)
    if away and b.unpriced(pipe):
        return {**out, "why": f"{pipe} does not say what a session costs, so no limit can hold it, and nobody is here to "
                              f"watch. Set a price: organism spend price {pipe} --in N --out N"}
    owner = not away and not os.environ.get("ORGANISM_MEMBER")
    talk = owner and reg.must_get(b.registry, member)["kind"] == "root"     # the owner can always reach root
    scopes = b.scopes(member)
    for s in () if talk else scopes:
        taken = f"{money(s['used'])} used" + (f" and {money(s['held'])} held for running sessions" if s["held"] else "")
        if s["left"] <= 0:
            return {**out, "why": f"{_name(s['scope'])} of {money(s['limit'])} is reached ({taken}). "
                                  f"The owner can raise it: {_raise(s['scope'])}"}
        if hold > s["left"]:
            return {**out, "why": f"this start may cost {money(hold)}, and {money(s['left'])} is left of "
                                  f"{_name(s['scope'])} ({taken}). The owner can raise it: {_raise(s['scope'])}"}
    if b.share() >= WIND_DOWN and not owner and not resume and not _is_open(root, request):
        return {**out, "why": f"{b.share():.0%} of this month's limit is used: only work for an open request starts now, "
                              "so that it can be finished (--request ID)"}
    bounds = [s["left"] for s in scopes if s["left"] > 0] + ([session] if session is not None else [])
    out["cap"] = max(round(min(bounds), 2), 0.01) if bounds else None
    return out


def _is_open(root: Path, request: str) -> bool:
    import request as rq
    p = pil.find_wall(root, request) if request else None
    return bool(p) and (pil.read_json(p) or {}).get("status") not in rq.FINISHED


def phase_note(root: Path) -> str:
    """One sentence for a session's prompt once three quarters of the month are used, else ''."""
    share = Book(root).share()
    if share >= WIND_DOWN:
        return (f"{share:.0%} of this month's money is used. Start nothing new: finish what is open, save it, write "
                "HANDOFF.md.")
    return f"{share:.0%} of this month's money is used. Open no new loops; close the open ones." if share >= CONSERVE else ""


# --- what the owner sees ---

def report(root: Path) -> dict:
    b = Book(root)
    prices, pipes, people, requests = b.set["prices"], {}, {}, {}
    for x in b.lines:
        c = cost_of(x, prices)
        p = pipes.setdefault(x["pipe"], {"sessions": 0, "used": 0.0, "in": 0, "out": 0, "unknown": 0, "plan": 0})
        p["sessions"] += 1
        p["used"] = round(p["used"] + (c or 0), 6)
        p["in"] += x["tokens"]["in"]
        p["out"] += x["tokens"]["out"]
        p["unknown"] += c is None
        p["plan"] += x["source"] == "plan"
        if x.get("plan"):
            p["plan_used"] = {**x["plan"], "at": x["ts"]}
        for d, k in ((people, x["member"]), (requests, x.get("request"))):
            if k:
                e = d.setdefault(k, {"sessions": 0, "used": 0.0, "unknown": 0})
                e["sessions"] += 1
                e["used"] = round(e["used"] + (c or 0), 6)
                e["unknown"] += c is None
    return {"generated_at": oc.utc_now(), "currency": "USD", "month": b.month, "used": round(b.used(), 6),
            "today": round(b.used(b.day), 6), "held": round(b.holding(), 6), "share": round(b.share(), 4),
            "limits": b.scopes(), "session_limit": b.set["limits"].get("session"), "timers_wait": timers_wait(b.set),
            "unknown": sum(p["unknown"] for p in pipes.values()), "by_member": people, "by_pipe": pipes,
            "by_request": requests, "prices": prices,
            "running": [{k: r.get(k) for k in ("member", "pipe", "request", "started_at", "hold", "billing", "log")}
                        for r in b.held]}


def _print(d: dict) -> None:
    lim = {s["scope"]: s for s in d["limits"]}

    def row(name, used, s):
        of = f" of {money(s['limit'])}" + (f"  {used / s['limit']:.0%}" if s["limit"] else "") if s else ""
        print(f"{name:<20} {money(used)}{of}")
    row(datetime.strptime(d["month"], "%Y-%m").strftime("%B %Y"), d["used"], lim.get("month"))
    row("today", d["today"], lim.get("day"))
    for s in d["limits"]:
        if s["scope"] not in ("month", "day"):
            row(s["scope"], s["used"], s)
    if d["running"]:
        print(f"{'running':<20} {len(d['running'])}, {money(d['held'])} held back for them")
    for title, rows in (("by member", d["by_member"]), ("by pipe", d["by_pipe"])):
        if rows:
            print(f"\n{title}")
        for k, v in sorted(rows.items(), key=lambda kv: (-kv[1]["used"], kv[0])):
            extra = [f"{v['unknown']} not known"] * bool(v["unknown"] and v["used"]) + [f"{v.get('plan')} on your plan"] * bool(v.get("plan"))
            sum_ = "not known" if v["unknown"] and not v["used"] else money(v["used"])
            print(f"  {k:<18} {sum_:<12} {v['sessions']} session{'s' * (v['sessions'] != 1)}"
                  + (f" ({', '.join(extra)})" if extra else ""))
    for k, v in d["by_pipe"].items():
        if v["unknown"]:
            n = v["unknown"]
            print(f"\nNot in the total: {n} session{'s' * (n != 1)} on {k}, cost not known. Set a price to count "
                  f"{'them' if n != 1 else 'it'}: organism spend price {k} --in N --out N")
    if d["timers_wait"]:
        print("\n" + d["timers_wait"][0].upper() + d["timers_wait"][1:])


# --- commands ---

def _amount(v: str) -> float | None:
    if v == "none":
        return None
    try:
        n = float(v.lstrip("$"))
    except ValueError:
        n = -1.0
    if not (math.isfinite(n) and n >= 0):
        raise argparse.ArgumentTypeError(f"'{v}' is not an amount in dollars (or none)")
    return n


def _owner_only() -> None:
    if os.environ.get("ORGANISM_MEMBER"):
        oc.die("only the owner changes limits and prices. Ask for it: write a wall to your parent, or tell the owner")


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0 if argv else 2
    cmd, rest = argv[0], argv[1:]
    ap = argparse.ArgumentParser(prog=f"organism spend {cmd}")
    root = oc.org_root()
    if cmd == "show":
        ap.add_argument("--json", action="store_true")
        a = ap.parse_args(rest)
        settle(root)
        d = report(root)
        print(json.dumps(d, indent=2, ensure_ascii=False)) if a.json else _print(d)
        return 0
    if cmd == "limit":
        for f in ("month", "day", "session"):
            ap.add_argument(f"--{f}", type=_amount, default=argparse.SUPPRESS, metavar="N")
        ap.add_argument("--member", nargs=2, action="append", default=[], metavar=("ID", "N"))
        a = vars(ap.parse_args(rest))
        who = a.pop("member")
        s = settings(root)
        if a or who:
            _owner_only()
            r = reg.load(root)
            new = {**{k: v for k, v in s["limits"].items() if k != "members"}, **a}
            people = dict(s["limits"].get("members") or {})
            for mid, n in who:
                if reg.must_get(r, mid)["kind"] == "root":
                    oc.die("root covers the whole organism: use --month")
                try:
                    people[mid] = _amount(n)
                except argparse.ArgumentTypeError as e:
                    oc.die(str(e))
            new["members"] = {k: v for k, v in people.items() if v is not None}
            s["limits"] = {k: v for k, v in new.items() if v is not None and v != {}}
            _save(root, s)
        lim = s["limits"]
        for k in ("month", "day", "session"):
            print(f"{k:<20} {money(lim[k]) if k in lim else 'no limit'}"
                  + ("   (held by Claude Code only)" if k == "session" and k in lim else ""))
        for k, v in (lim.get("members") or {}).items():
            print(f"{k:<20} {money(v)}")
        if why := timers_wait(settings(root)):
            print(why[0].upper() + why[1:])
        return 0
    if cmd == "price":
        ap.add_argument("name")
        ap.add_argument("--remove", action="store_true")
        for f in ("in", "out", "cached", "written"):
            ap.add_argument(f"--{f}", type=_amount, default=None, metavar="N")
        a = vars(ap.parse_args(rest))
        _owner_only()
        s, name = settings(root), a["name"]
        if a["remove"]:
            s["prices"].pop(name, None)
        elif a["in"] is None or a["out"] is None:
            oc.die("--in and --out are required (dollars per million tokens)")
        else:
            s["prices"][name] = {**{k: a[k] for k in ("in", "cached", "written", "out") if a[k] is not None},
                                 "set_at": oc.utc_now()[:10]}
        _save(root, s)
        for k, v in s["prices"].items():
            print(f"{k:<28} in {v['in']}  out {v['out']}" + "".join(f"  {x} {v[x]}" for x in ("cached", "written") if x in v)
                  + f"   per million, set {v['set_at']}")
        return 0
    if cmd == "settle":
        ap.add_argument("--past", action="store_true")
        done = settle(root, ap.parse_args(rest).past)
        for x in done:
            print(f"{x['ts']}  {x['member']:<20} {x['source']:<10} {'-' if x['cost'] is None else money(x['cost'])}")
        print(f"spend: {len(done)} session(s) closed")
        return 0

    # used by core/water/water.sh
    if cmd == "gate" and len(rest) == 7:
        g = gate(root, *rest[:6], dry=rest[6] == "1")
        print(f"{g['hold']} {g['hold_from']} {g['cap'] or '-'} {g['billing']} {int(g['unattended'])}")
        if g["why"]:
            oc.die(g["why"], 5)
        return 0
    if cmd == "open" and len(rest) == 9:
        mid, pid, pipe, model, request, log, hold, source, pays = rest
        f = _open_dir(root) / f"{Path(log).stem}.json"
        pil.write_json(f, {"member": mid, "pid": int(pid), "proc_start": sessions.proc_start(int(pid)), "pipe": pipe,
                           "model": model or None, "request": request or None, "log": f"logs/{Path(log).name}",
                           "started_at": oc.utc_now(), "hold": float(hold), "hold_from": source, "billing": pays})
        print(f)
        return 0
    if cmd == "watch" and len(rest) == 1:     # beside a background session: write its line when it ends
        f = Path(rest[0])
        rec = pil.read_json(f)
        while f.exists() and rec and sessions.is_alive(rec):
            time.sleep(1)
        if f.exists():
            close(root, f)
        return 0
    if cmd == "close" and len(rest) == 1:
        x = close(root, Path(rest[0])) or next((x for x in reversed(ledger(root)) if Path(x["log"]).stem == Path(rest[0]).stem), None)
        if x:
            print("  cost: " + {"unknown": "not known (organism spend price)", "plan": "part of your plan", "none": "nothing, the "
                                "model never answered", "local": "nothing, your own model"}.get(x["source"])
                  if x["source"] not in COUNTED else f"  cost: {money(x['cost'])} {x['source']}")
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
