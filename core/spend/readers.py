"""readers.py — what a finished session's log says about tokens and cost, one reader per pipe. Stdlib only.

read(pipe, log) -> {"tokens": {model: {"in", "cached", "written", "out"}}, "cost": USD or None, "model", "session",
                    "done", "worked", "billed": "key" | "plan" | None, "plan": {window: share used},
                    "plan_until": {window: epoch when it starts again}, "trouble": None or one of TROUBLE}
  in      every input token; cached and written (to the cache) are parts of it. out includes thinking tokens.
  done    the log holds the program's own final count. False = cut short, so the numbers are a lower bound.
  worked  the model did something. A line this reader does not know counts as work, so a changed format turns into
          "cost not known" and never into "free".
  capped  it ended because it reached its own cap (Claude Code).
  trouble the last thing the program said about its service, when that was an error and nothing worked after it:
          key = refused or missing, credit = nothing left to pay with, limit = too much for now, down = no answer, other.
Claude Code, Grok and OpenCode print tokens as they go, so a running session can be read too; Codex and Gemini only at
the end.
Checked against real logs of Claude Code 2.1.358, Codex 0.180.0, Gemini CLI 0.74.1, Grok Build 1.0.122 and OpenCode
1.19.6. Antigravity is not checked: it is read like Gemini, and anything else in its log means "cost not known".
"""
from __future__ import annotations

import json
import re
from pathlib import Path

TROUBLE = ("credit", "key", "limit", "down", "other")
# Seen in the real programs, each of them refused on purpose. The first kind that matches counts.
_SAYS = [(k, re.compile(p, re.I)) for k, p in (
    ("credit", r"credit balance|insufficient_quota|insufficient credit|billing_error|quota exceeded|exceeded your current quota|payment required"),
    ("key", r"api key not valid|(invalid|incorrect) api key|invalid_api_key|api_key_invalid|authentication_|unauthorized"
            r"|not (logged|signed) in|specify the \w+_KEY|permission_denied"),
    ("limit", r"rate.?limit|too many requests|resource.(has been )?exhausted|usage limit|hit your .{0,20}limit"),
    ("down", r"overloaded|unavailable|econn|connection (failed|refused|reset)|cannot connect|did not answer|fetch failed|network|timed out|server_error"))]
_STATUS = re.compile(r"(?:status|code|http|rejected|error)\W{0,12}([45]\d\d)\b", re.I)
_QUIET = {"system", "user", "rate_limit_event", "thread.started", "turn.started", "init", "available_commands", "step_start"}


def _kind(text: str, pipe: str) -> str | None:
    k = next((k for k, p in _SAYS if p.search(text)), None)
    if k is None and (m := _STATUS.search(text)):
        n = int(m[1])
        k = "key" if n in (401, 403) else "credit" if n == 402 else "limit" if n == 429 else "down" if n >= 500 else None
    # Google words a limit for the minute or the day as a used-up quota
    return "limit" if k == "credit" and pipe in ("gemini", "antigravity") else k


def _hear(r: dict, pipe: str, e: dict | None, line: str) -> None:
    """Keep r["trouble"] true: set by an error, taken back by anything that worked after it."""
    if e is None:                                   # plain text: what the program wrote to stderr
        if not line.lstrip().startswith("at "):     # (a line of a stack trace)
            r["trouble"] = _kind(line, pipe) or r["trouble"]
        return
    t, said = str(e.get("type")), None
    if t == "assistant" and e.get("error"):
        said = e["error"] if e["error"] not in ("unknown", "server_error") else "unavailable"
    elif t == "system" and e.get("subtype") == "api_retry":
        said = f"status {e.get('error_status')} {e.get('error')}" if e.get("error_status") else "unavailable"
    elif t == "result" and (e.get("is_error") or e.get("status") == "error"):
        said = json.dumps([e.get("result"), e.get("error"), e.get("api_error_status") and f"status {e['api_error_status']}"])
        if "Cancellation" in said or str(e.get("subtype")).startswith("error_"):
            return                                  # stopped from outside, or at a limit of its own
    elif t in ("error", "turn.failed"):
        said = json.dumps(e.get("error") or e.get("message") or "")
    if said is not None:
        r["trouble"] = _kind(said, pipe) or r["trouble"] or "other"
    elif not (t in _QUIET or (t == "message" and e.get("role") == "user") or e.get("stopReason") == "cancelled"
              or (e.get("item") or {}).get("type") == "error"):
        r["trouble"] = None


def _events(log: Path, r: dict):
    try:
        with open(log, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                try:
                    e = json.loads(line)
                except ValueError:
                    e = None
                _hear(r, r["pipe"], e if isinstance(e, dict) else None, line)
                if isinstance(e, dict):
                    yield e
    except OSError:
        return


def _n(d, *names) -> int:
    v = next((d[k] for k in names if isinstance(d, dict) and isinstance(d.get(k), (int, float))), 0)
    return int(v)


def _add(tokens: dict, model, i: int, cached: int, written: int, out: int) -> None:
    if i or out:
        t = tokens.setdefault(model or "", {"in": 0, "cached": 0, "written": 0, "out": 0})
        for k, v in (("in", i), ("cached", cached), ("written", written), ("out", out)):
            t[k] += v


def _split(tokens: dict, model, u: dict) -> None:
    """Claude Code and Grok count cached input apart from the rest."""
    c = _n(u, "cacheReadInputTokens", "cache_read_input_tokens")
    w = _n(u, "cacheCreationInputTokens", "cache_creation_input_tokens")
    _add(tokens, model, _n(u, "inputTokens", "input_tokens") + c + w, c, w, _n(u, "outputTokens", "output_tokens"))


def _claude(r: dict, log: Path) -> None:
    since: dict = {}          # answers after the last result. Their output count is only a start value, so the text
    #                           they came with is counted too: about four characters to a token
    key = False
    for e in _events(log, r):
        t = e.get("type")
        if t == "system":
            if e.get("subtype") == "init":
                r["session"], r["model"] = e.get("session_id"), e.get("model")
                key = e.get("apiKeySource", "none") not in (None, "none")
        elif t == "rate_limit_event":
            i = e.get("rate_limit_info") or {}
            r["billed"] = "key" if i.get("isUsingOverage") else r["billed"] or "plan"   # beyond the plan is billed
            w = i.get("unifiedWindows") or {}
            r["plan"] = {k: x.get("utilization") for k, x in w.items()} or r["plan"]
            r["plan_until"] = {k: x["resetsAt"] for k, x in w.items() if x.get("resetsAt")} or r["plan_until"]
        elif t == "result":
            # A resumed session repeats the cost of the earlier one; "since the last result" does not.
            use = e.get("model_usage_since_last_result") or e.get("modelUsage") or {}
            for m, u in use.items():
                _split(r["tokens"], m, u)
                if u.get("provider", "firstParty") != "firstParty":
                    key = True
            r["capped"] = e.get("subtype") == "error_max_budget_usd"
            if use:
                r["cost"] = (r["cost"] or 0) + sum(u.get("costUSD") or 0 for u in use.values())
            r["done"], since = True, {}
        elif t == "assistant":
            m = e.get("message") or {}
            if m.get("model") != "<synthetic>":      # the program's own error text, not an answer
                r["worked"] = True
                n = sum(len(b.get("text") or b.get("thinking") or "") or len(json.dumps(b.get("input") or ""))
                        for b in m.get("content") or [] if isinstance(b, dict))
                since[m.get("id")] = (m.get("model"), m.get("usage") or {}, n + since.get(m.get("id"), (0, 0, 0))[2])
        elif t != "user":
            r["worked"] = True
    if since:
        r["done"] = False
        for m, u, n in since.values():
            _split(r["tokens"], m, {**u, "output_tokens": max(_n(u, "output_tokens"), n // 4)})
    if key:
        r["billed"] = "key"


def _codex(r: dict, log: Path) -> None:
    for e in _events(log, r):
        t = e.get("type")
        if t == "thread.started":
            r["session"] = e.get("thread_id")
        elif t == "turn.completed":
            u = e.get("usage") or {}
            _add(r["tokens"], "", _n(u, "input_tokens"), _n(u, "cached_input_tokens"),
                 _n(u, "cache_write_input_tokens"), _n(u, "output_tokens"))
            r["done"] = True
        elif t not in ("turn.started", "turn.failed", "error"):
            r["worked"] = True


def _gemini(r: dict, log: Path) -> None:
    for e in _events(log, r):
        t = e.get("type")
        if t == "init":
            r["session"], r["model"] = e.get("session_id"), e.get("model")
        elif t == "result":
            s = e.get("stats") or {}
            for m, u in (s.get("models") or ({r["model"]: s} if s else {})).items():
                i = _n(u, "input_tokens")     # output_tokens leaves out thinking, which is billed; the total has it
                _add(r["tokens"], m, i, _n(u, "cached"), 0, max(_n(u, "total_tokens") - i, _n(u, "output_tokens")))
            r["done"] = bool(s)
        elif not (t == "error" or (t == "message" and e.get("role") == "user")):
            r["worked"] = True


def _grok(r: dict, log: Path) -> None:
    so_far: dict = {}
    for e in _events(log, r):
        t = e.get("type")
        if t == "usage":
            _split(so_far, "", e.get("usage") or {})
        elif t in ("end", "error"):
            r["session"] = e.get("sessionId") or r["session"]
            if e.get("usage") and not e.get("usage_is_incomplete"):
                for m, u in (e.get("modelUsage") or {"": e["usage"]}).items():
                    _split(r["tokens"], m, u)
                r["cost"], r["done"] = e.get("total_cost_usd"), True    # absent = not reported, never free
        elif not str(t).startswith("available_commands"):
            r["worked"] = True
    if not r["done"]:
        r["tokens"] = so_far


def _open(r: dict, log: Path) -> None:
    cost = 0.0
    for e in _events(log, r):
        t, p = e.get("type"), e.get("part") or {}
        r["session"] = e.get("sessionID") or r["session"]
        if t == "step_start":
            r["done"] = False
        elif t == "step_finish":
            u, c = p.get("tokens") or {}, (p.get("tokens") or {}).get("cache") or {}
            _add(r["tokens"], "", _n(u, "input") + _n(c, "read") + _n(c, "write"), _n(c, "read"), _n(c, "write"),
                 _n(u, "output") + _n(u, "reasoning"))
            cost += p.get("cost") or 0
            r["done"] = p.get("reason") != "tool-calls"
        elif t != "error":
            r["worked"] = True
    r["cost"] = cost or None       # it prints 0 when it has no price for the model


READERS = {"claude": _claude, "codex": _codex, "gemini": _gemini, "antigravity": _gemini, "grok": _grok, "open": _open}


def read(pipe: str, log: Path) -> dict:
    r = {"tokens": {}, "cost": None, "model": None, "session": None, "done": False, "worked": False, "billed": None,
         "plan": None, "plan_until": None, "trouble": None, "capped": False, "pipe": pipe.split(":")[0]}
    READERS[r["pipe"]](r, Path(log))
    r["worked"] = r["worked"] or bool(r["tokens"])
    r["model"] = r["model"] or next((m for m in r["tokens"] if m), None)
    return r
