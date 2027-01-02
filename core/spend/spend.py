#!/usr/bin/env python3
"""organism spend — what sessions cost, and the limits every start is held to (US dollars, UTC months).

  organism spend show [--json]                this month: used, held for running sessions, by member, what is not known
  organism spend limit [--month N] [--day N] [--session N] [--triad N] [--member ID N]
                                              N in dollars, or none to remove it
  organism spend price <model|pipe> --in N --out N [--cached N] [--written N]   dollars per million tokens, or --remove
  organism spend settle [--past]              close sessions whose end nobody recorded; --past: also read the logs of
                                              sessions from before spend was tracked

Every session started with `organism water` becomes one line in .organism/spend/ledger.jsonl when it ends. source says
where the cost comes from:
  reported   the program said so                     plan    part of a plan you already pay for: kept, not added up
  estimated  tokens x your price, or for a session   local   a model on your own machine
             cut short at least what was held        none    the model never answered
  unknown    tokens but no price: never counted as free, listed apart; a price set later counts it after all
While any limit is set, a billed start on a pipe that does not say what it costs (only Claude Code does), has no price
and no recent session of known cost is refused: its tokens could not be counted against the limit.
Limits (.organism/spend/settings.json, signed with .organism/spend/settings.key). Only the owner sets them: the command
refuses sessions the kit started, by $ORGANISM_MEMBER and by the process tree. Edited or removed past the command, they
stop timers and every billed start but the owner's until they are set again.
  month      75%: members open no new loops. 90%: members and timers start work only for an open request. 100%: only
             root starts, and only when the owner starts it.
  day, member (with everything under it)   nothing that is billed starts once it is used up.
  session    Claude Code gets it as its own cap; the others are stopped by the meter.
  triad      for each triad that was opened without a --budget of its own (organism triad).
  Sessions that are running when a limit is used up are asked to save and hand over, and stopped three minutes later
  (core/spend/meter.py). Work on a plan or on your own model goes on, and so does root when you started it.
  No monthly limit: what the owner starts runs, and so does what that starts. Timers and wake-ups wait.
  0 is a limit too: nothing that is billed starts, plans and local models do.
Each start holds back its likely cost first (the dearest of the member's last five, or the usual one for its program),
so that several starts at once cannot all count on the same last dollars. `organism water` exits with 5 when a limit refuses a start.
A start is unattended when $ORGANISM_UNATTENDED is 1 or cron is among its parents; set the variable in other timers.
Not seen: sessions you open yourself in a terminal. These limits catch mistakes, not intent: members run as your user,
so a session that sets out to can read the key, edit the ledger or start a program outside the kit. Set a hard limit with
each provider as well; that is the one a session cannot change.
"""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import hmac
import ipaddress
import json
import math
import os
import secrets
import sys
import time
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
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
LIVE = ("claude", "grok", "open")     # these print tokens as they go; the others only at the end
SAYS_COST = ("claude",)               # says what a session costs, and takes a cap of its own; the others need a price
NO_LIMIT, CHANGED = "spend-no-limit", "spend-settings-changed"   # keys of the surprises filed here


# --- files ---

def home(root: Path) -> Path:
    d = root / ".organism" / "spend"
    g = d / ".gitignore"
    have = g.read_text().splitlines() if g.exists() else []
    if missing := [x for x in ("ledger.jsonl", "settings.key") if x not in have]:
        oc.atomic_write(g, "".join(f"{x}\n" for x in [*have, *missing]))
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


def note(root: Path, f: Path, **what) -> dict | None:
    """Add to a running session's record, unless it has been closed meanwhile."""
    with _locked(root):
        rec = pil.read_json(f)
        if isinstance(rec, dict):
            rec.update(what)
            pil.write_json(f, rec)
            return rec
    return None


def _key(root: Path, make: bool = False) -> bytes | None:
    """The key the settings are signed with (.organism/spend/settings.key, mode 600, git-ignored, left out of a plain
    backup). make: the owner is saving, so a missing or broken key is replaced."""
    f = root / ".organism" / "spend" / "settings.key"

    def read() -> bytes | None:
        try:
            k = f.read_text().strip().encode()
        except OSError:
            return None
        return k if len(k) >= 32 else None
    if make and read() is None:
        import tempfile
        fd, tmp = tempfile.mkstemp(dir=home(root), prefix=".settings.key.")     # O_EXCL, mode 600
        with os.fdopen(fd, "w") as fh:
            fh.write(secrets.token_hex(32) + "\n")
        os.replace(tmp, f)
    return read()


def _ever_set(root: Path) -> bool:
    """organism.json remembers that limits were once set, so removing .organism/spend is not taken for 'never set'."""
    return bool((pil.read_json(root / ".organism" / "organism.json") or {}).get("spend_limits_set_at"))


def _sum_of(s: dict, key: bytes) -> str:
    return hmac.new(key, json.dumps({k: v for k, v in s.items() if k != "check"}, sort_keys=True).encode(),
                    hashlib.sha256).hexdigest()


def settings(root: Path) -> dict:
    """limits and prices, and `trusted`: False when the file was edited, or removed, past the command. The check is keyed,
    so it cannot simply be computed again; a member can still read the key, because it runs as you (see member_here)."""
    p = root / ".organism" / "spend" / "settings.json"
    s, key = pil.read_json(p), _key(root)
    if not p.exists() and key is None and not (root / ".organism" / "spend" / "settings.key").exists() \
            and not _ever_set(root):
        return {"limits": {}, "prices": {}, "trusted": True}        # never set
    ok = isinstance(s, dict) and key is not None and hmac.compare_digest(str(s.get("check")), _sum_of(s, key))
    s = s if isinstance(s, dict) else {}
    return {"limits": s.get("limits") or {}, "prices": s.get("prices") or {}, "trusted": ok}


def _save(root: Path, s: dict) -> None:
    s = {"currency": "USD", "limits": s["limits"], "prices": s["prices"], "set_at": oc.utc_now()}
    pil.write_json(home(root) / "settings.json", {**s, "check": _sum_of(s, _key(root, make=True))})
    o = root / ".organism" / "organism.json"
    if isinstance(me := pil.read_json(o), dict) and not me.get("spend_limits_set_at"):
        pil.write_json(o, {**me, "spend_limits_set_at": s["set_at"]})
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


def weighed(t: dict) -> float:
    """Tokens in units of one plain input token. CONVENTION: cached 0.1, written to the cache 1.25, output 5. Only used
    to compare a running session with finished ones on the same pipe, never to price one."""
    return max(t["in"] - t["cached"] - t["written"], 0) + 0.1 * t["cached"] + 1.25 * t["written"] + 5 * t["out"]


def minutes(since: str | None, until: datetime | None = None) -> float:
    t = pil.parse_ts(since) if since else None
    return max(((until or datetime.now(timezone.utc)) - t).total_seconds() / 60, 0.1) if t else 0.1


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
        known = [c for c in (cost, estimate(models, rec["pipe"], prices), rec.get("spent")) if c is not None]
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
    line.update({k: r[k] for k in ("plan", "plan_until") if r[k]})
    if why := rec.get("stopped") or (rec.get("cap_of") if r["capped"] else None):
        line["stopped"] = why                     # the limit it was stopped for
    elif r["trouble"]:
        line["trouble"] = r["trouble"]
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
        f.with_suffix(".lock").unlink(missing_ok=True)
        return line


def settle(root: Path, past: bool = False) -> list[dict]:
    running = held(root)
    done = [close(root, r["file"]) for r in running if not sessions.is_alive(r)]
    if not sessions.blind() and not os.environ.get("ORGANISM_STARTER"):     # (inside a sandbox a meter could not stop anything)
        import meter
        for r in running:
            if sessions.is_alive(r) and not meter.running(r["file"]):
                meter.start(r["file"])
        for lock in _open_dir(root).glob("*.lock"):
            if not lock.with_suffix(".json").exists():
                lock.unlink(missing_ok=True)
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
    Claude Code's own login can be either, and nothing tells before a session has run: it is billed unless the owner
    says it is a plan (CLAUDE_USE_SUBSCRIPTION=1). A session's log that says otherwise wins when it ends."""
    base, e = pipe.split(":")[0], os.environ
    env = {**_env_file(root), **{k: v for k, v in e.items() if v}}
    if base == "claude":
        cloud = any(e.get(k) for k in ("ANTHROPIC_AUTH_TOKEN", "CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX"))
        return "plan" if env.get("CLAUDE_USE_SUBSCRIPTION") == "1" and not cloud else "key"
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


def member_here(root: Path) -> str | None:
    """The member this command runs for, or None for the owner: $ORGANISM_MEMBER, or else a member session found among
    the process's parents (sessions.caller), so that unsetting the variable does not make a session the owner. A command
    in another process space than the organism's (.organism/run/pid_ns) counts as a member too."""
    if who := os.environ.get("ORGANISM_MEMBER") or sessions.caller(root):
        return who
    # Where the organism's processes are hidden (a sandbox such as Codex's), the tree cannot be read: fail closed.
    return "a sandboxed session" if sessions.elsewhere(root) else None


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

    def scouts(self, triad: str) -> set[str]:
        return {m["id"] for m in reg.members(self.registry) if m.get("triad") == triad}

    def triads(self) -> dict[str, float]:
        """The budget of every triad that is not closed: its own, or the limit that holds for each."""
        lim = self.set["limits"]
        own, each = lim.get("triads") or {}, lim.get("triad")
        now = {m["triad"] for m in reg.members(self.registry) if m.get("triad") and m.get("status") != "RETIRED"}
        return {t: n for t in now if (n := own.get(t, each)) is not None}

    def used(self, since: str = "", who: set | None = None) -> float:
        return sum(cost_of(x, self.set["prices"]) or 0 for x in self.lines
                   if x["ts"].startswith(since) and (who is None or x["member"] in who))

    def holding(self, who: set | None = None) -> float:
        return sum(max(r.get("hold") or 0, r.get("spent") or 0) for r in self.held if who is None or r["member"] in who)

    def running(self, who: set | None = None) -> float:
        """What the running sessions have cost by now, as far as their meters can tell."""
        return sum(r.get("spent") or 0 for r in self.held if who is None or r["member"] in who)

    def scopes(self, mid: str | None = None) -> list[dict]:
        """Every limit that is set (or only those that hold for one member)."""
        lim, out = self.set["limits"], []
        for name, since in (("month", self.month), ("day", self.day)):
            if name in lim:
                out.append({"scope": name, "limit": lim[name], "used": self.used(since), "held": self.holding(),
                            "running": self.running()})
        for m, n in sorted((lim.get("members") or {}).items()):
            b = self.branch(m)
            if mid is None or mid in b:
                out.append({"scope": m, "limit": n, "used": self.used(who=b), "held": self.holding(b),
                            "running": self.running(b)})
        for t, n in sorted(self.triads().items()):
            who = self.scouts(t)
            if mid is None or mid in who:                # over its whole life, not only this month
                out.append({"scope": f"triad {t}", "limit": n, "used": sum(cost_of(x, self.set["prices"]) or 0 for x in self.all
                            if x["member"] in who), "held": self.holding(who), "running": self.running(who)})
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

    def rate(self, pipe: str, size) -> float | None:
        """Dollars for one unit of size(line), from the last five finished sessions on this pipe."""
        known = [(c, n) for x in self.all if x["pipe"] == pipe and not x.get("cut")
                 and (c := cost_of(x, self.set["prices"])) and (n := size(x)) > 0][-5:]
        return sum(c for c, _ in known) / sum(n for _, n in known) if known else None

    def so_far(self, rec: dict, r: dict) -> tuple[float | None, str]:
        """What a running session has cost by now, None = no way to tell, and what that is counted by. r: its log, read."""
        pipe, prices = rec["pipe"], self.set["prices"]
        if rec.get("billing") == "local" or (r["billed"] or rec.get("billing")) == "plan":
            return 0.0, "plan"
        if r["tokens"]:
            if r["done"] and r["cost"] is not None:
                return r["cost"], "reported"
            models = {(m or rec.get("model") or pipe): t for m, t in r["tokens"].items()}
            cost = estimate(models, pipe, prices)
            if cost is None and (per := self.rate(pipe, lambda x: weighed(x["tokens"]))):
                cost = per * sum(map(weighed, models.values()))
            known = [c for c in (cost, r["cost"]) if c is not None]
            return (max(known) if known else None), "tokens"
        if pipe.split(":")[0] in LIVE:
            return 0.0, "tokens"
        if r["trouble"]:                          # it waits for its service: time costs nothing then
            return rec.get("spent"), "time"
        per = self.rate(pipe, lambda x: minutes(x.get("started_at"), pil.parse_ts(x["ts"])))
        return (per * minutes(rec.get("started_at")) if per else None), "time"

    def over(self, rec: dict) -> dict | None:
        """The limit that is used up under a running session. Only what is spent counts here, not what is held back."""
        if rec.get("counted_by") == "plan" or (rec.get("billing") in ("plan", "local") and not rec.get("spent")):
            return None
        own, n = rec.get("spent") or 0, self.set["limits"].get("session")
        if n is not None and own and own >= n:
            return {"scope": "session", "limit": n, "used": 0, "running": own}
        if rec.get("talk"):
            return None
        return next((s for s in self.scopes(rec["member"]) if s["used"] + s["running"] >= s["limit"]), None)

    def pace(self) -> dict | None:
        """Dollars a day over the last seven days, and the day on which the month's limit is reached. None before there
        are two days to go by."""
        now = datetime.now(timezone.utc)
        first = min((t for x in self.all if (t := pil.parse_ts(x["ts"]))), default=now)
        days = min((now - first).total_seconds() / 86400, 7)
        if days < 2:
            return None
        since = (now - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
        a_day = (sum(cost_of(x, self.set["prices"]) or 0 for x in self.all if x["ts"] >= since) + self.running()) / days
        end = (now.replace(day=1) + timedelta(days=32)).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        gone, n = self.used() + self.running(), self.set["limits"].get("month")
        out = now + timedelta(days=max(n - gone, 0) / a_day) if n and a_day else None
        return {"a_day": round(a_day, 6), "by_month_end": round(gone + a_day * (end - now).total_seconds() / 86400, 6),
                "runs_out_on": out.strftime("%Y-%m-%d") if out and out < end else None}

    def priced(self, pipe: str, model: str) -> bool:
        """Can a limit hold a session on this pipe? When the program says what it costs (Claude Code), there is a price for
        the pipe or for the model it will use, or recent sessions on it cost a known amount (the meter counts by those).
        Otherwise its tokens would count as nothing against a limit."""
        p, base = self.set["prices"], pipe.split(":")[0]
        return (base in SAYS_COST or pipe in p or base in p or bool(model and model in p)
                or self.rate(pipe, lambda x: 1) is not None)


def money(n: float) -> str:
    return "under $0.01" if 0 < n < 0.01 else f"${n:,.2f}"


def _name(scope: str) -> str:
    return {"month": "this month's limit", "day": "today's limit", "session": "the limit for one session"}.get(
        scope, f"the limit of {scope}")


def _raise(scope: str) -> str:
    if scope.startswith("triad "):
        return f"organism triad more {scope[6:]} --budget N"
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
    """May this session start? {"why": "" or the reason, "hold", "hold_from", "cap", "cap_of", "billing", "unattended",
    "talk"}
    talk: the owner talks to root, which no limit for the month or the day refuses or stops."""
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
    owner = not away and not member_here(root)
    talk = owner and reg.must_get(b.registry, member)["kind"] == "root"
    out = {"why": "", "hold": hold, "hold_from": source, "cap": None, "cap_of": "-", "billing": pays, "unattended": away,
           "talk": talk}
    if away and (why := timers_wait(b.set)):
        return {**out, "why": why}
    if not b.set["trusted"] and not owner and pays not in ("plan", "local"):
        return {**out, "why": "the spend limits were changed or removed past the command, so only the owner starts billed "
                              "work until they are set again: organism spend limit --month N"}
    if not billed:
        return out
    session = b.set["limits"].get("session")
    if session is not None and pipe == "claude":
        out["hold"] = hold = min(hold, session)
    scopes = b.scopes(member)
    if (session is not None or (scopes and not talk)) and not b.priced(pipe, model):
        return {**out, "why": f"{pipe} does not say what a session costs and has no price, so a limit that is set could "
                              f"not hold it. Set a price: organism spend price {pipe} --in N --out N (dollars per million "
                              "tokens)"}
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
    bounds = [(s["left"], s["scope"]) for s in scopes if s["left"] > 0] + ([(session, "session")] if session is not None else [])
    if bounds:
        n, out["cap_of"] = min(bounds)
        out["cap"] = max(round(n, 2), 0.01)
    return out


def _is_open(root: Path, request: str) -> bool:
    import request as rq
    p = pil.find_wall(root, request) if request else None
    return bool(p) and (pil.read_json(p) or {}).get("status") not in rq.FINISHED


def phase_note(root: Path, member: str = "") -> str:
    """One sentence for a session's prompt once three quarters of the month are used, else ''. And, for a member whose last
    session was stopped for a limit, that it was: it may have left something half done."""
    b = Book(root)
    last = next((x for x in reversed(b.all) if x["member"] == member), {})
    cut = (f" Your last session was stopped because {_name(last['stopped'])} was used up, maybe in the middle of something. "
           f"Check what it left before you go on ({last['log']}).") if last.get("stopped") else ""
    return (_phase(b.share()) + cut).strip()


def _phase(share: float) -> str:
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
            "today": round(b.used(b.day), 6), "held": round(b.holding(), 6), "so_far": round(b.running(), 6),
            "share": round(b.share(), 4), "pace": b.pace(),
            "limits": b.scopes(), "session_limit": b.set["limits"].get("session"), "timers_wait": timers_wait(b.set),
            "unknown": sum(p["unknown"] for p in pipes.values()), "by_member": people, "by_pipe": pipes,
            "by_request": requests, "prices": prices,
            "running": [{k: r.get(k) for k in ("member", "pipe", "request", "started_at", "hold", "billing", "log", "spent",
                                                   "counted_by", "asked_at", "stops_at", "stopping_for")} for r in b.held]}


def _print(d: dict) -> None:
    lim = {s["scope"]: s for s in d["limits"]}

    def row(name, used, s):
        of = f" of {money(s['limit'])}" + (f"  {used / s['limit']:.0%}" if s["limit"] else "") if s else ""
        print(f"{name:<20} {money(used)}{of}")
    row(datetime.strptime(d["month"], "%Y-%m").strftime("%B %Y"), d["used"] + d["so_far"], lim.get("month"))
    row("today", d["today"] + d["so_far"], lim.get("day"))
    for s in d["limits"]:
        if s["scope"] not in ("month", "day"):
            row(s["scope"], s["used"] + s["running"], s)
    if d["running"]:
        print(f"{'running':<20} {len(d['running'])}, {money(d['so_far'])} of that so far, {money(d['held'])} held back for them")
    for x in d["running"]:
        if x.get("stops_at"):
            print(f"{'':<20} {x['member']} is saving its work and stops at {x['stops_at'][11:16]} UTC")
    if p := d["pace"]:
        day = p["runs_out_on"] and datetime.strptime(p["runs_out_on"], "%Y-%m-%d").strftime("%-d %B")
        print(f"{'at this pace':<20} " + (f"the limit is reached on {day}" if day
                                          else f"{money(p['by_month_end'])} by the end of the month"))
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


def _owner_only(root: Path) -> None:
    if member_here(root) == "a sandboxed session":
        oc.die("only the owner changes limits and prices, and this runs in another process space than the organism's "
               "(.organism/run/pid_ns), as a sandboxed session does. If you are the owner, outside any session (say, after "
               "a container restart), run organism doctor once; it records this one")
    if member_here(root):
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
        for f in ("month", "day", "session", "triad"):
            ap.add_argument(f"--{f}", type=_amount, default=argparse.SUPPRESS, metavar="N")
        ap.add_argument("--member", nargs=2, action="append", default=[], metavar=("ID", "N"))
        a = vars(ap.parse_args(rest))
        who = a.pop("member")
        s = settings(root)
        if a or who:
            _owner_only(root)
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
                  + ("   (Codex and Gemini: by time)" if k == "session" and k in lim else ""))
        if "triad" in lim:
            print(f"{'each triad':<20} {money(lim['triad'])}")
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
        _owner_only(root)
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
        print(f"{g['hold']} {g['hold_from']} {g['cap'] or '-'} {g['billing']} {int(g['unattended'])} "
              f"{int(g['talk'])} {g['cap_of']}")
        if g["why"]:
            oc.die(g["why"], 5)
        return 0
    if cmd == "open" and len(rest) == 12:
        mid, pid, pipe, model, request, log, hold, source, pays, cap, talk, cap_of = rest
        f = _open_dir(root) / f"{Path(log).stem}.json"
        pil.write_json(f, {"member": mid, "pid": int(pid), "proc_start": sessions.proc_start(int(pid)), "pipe": pipe,
                           "model": model or None, "request": request or None, "log": f"logs/{Path(log).name}",
                           "started_at": oc.utc_now(), "hold": float(hold), "hold_from": source, "billing": pays,
                           "cap": None if cap == "-" else float(cap), "cap_of": cap_of, "talk": talk == "1"})
        print(f)
        return 0
    if cmd == "close" and len(rest) == 1:
        x = close(root, Path(rest[0])) or next((x for x in reversed(ledger(root)) if Path(x["log"]).stem == Path(rest[0]).stem), None)
        if x:
            print("  cost: " + {"unknown": "not known (organism spend price)", "plan": "part of your plan", "none": "nothing, the "
                                "model never answered", "local": "nothing, your own model"}.get(x["source"])
                  if x["source"] not in COUNTED else f"  cost: {money(x['cost'])} {x['source']}")
            if x.get("stopped"):
                print(f"  stopped: {_name(x['stopped'])} is used up")
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
