"""readers.py — what a finished session's log says about tokens and cost, one reader per pipe. Stdlib only.

read(pipe, log) -> {"tokens": {model: {"in", "cached", "written", "out"}}, "cost": USD or None, "model", "session",
                    "done", "worked", "billed": "key" | "plan" | None, "plan": {window: share used}}
  in      every input token; cached and written (to the cache) are parts of it. out includes thinking tokens.
  done    the log holds the program's own final count. False = cut short, so the numbers are a lower bound.
  worked  the model did something. A line this reader does not know counts as work, so a changed format turns into
          "cost not known" and never into "free".
Checked against real logs of Claude Code 2.1.358, Codex 0.180.0, Gemini CLI 0.74.1, Grok Build 1.0.122 and OpenCode
1.19.6. Antigravity is not checked: it is read like Gemini, and anything else in its log means "cost not known".
"""
from __future__ import annotations

import json
from pathlib import Path


def _events(log: Path):
    try:
        with open(log, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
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
    since: dict = {}          # answers after the last result; their output count is only a start value
    key = False
    for e in _events(log):
        t = e.get("type")
        if t == "system":
            if e.get("subtype") == "init":
                r["session"], r["model"] = e.get("session_id"), e.get("model")
                key = e.get("apiKeySource", "none") not in (None, "none")
        elif t == "rate_limit_event":
            i = e.get("rate_limit_info") or {}
            r["billed"] = "key" if i.get("isUsingOverage") else r["billed"] or "plan"   # beyond the plan is billed
            r["plan"] = {k: w.get("utilization") for k, w in (i.get("unifiedWindows") or {}).items()} or r["plan"]
        elif t == "result":
            # A resumed session repeats the cost of the earlier one; "since the last result" does not.
            use = e.get("model_usage_since_last_result") or e.get("modelUsage") or {}
            for m, u in use.items():
                _split(r["tokens"], m, u)
                if u.get("provider", "firstParty") != "firstParty":
                    key = True
            if use:
                r["cost"] = (r["cost"] or 0) + sum(u.get("costUSD") or 0 for u in use.values())
            r["done"], since = True, {}
        elif t == "assistant":
            m = e.get("message") or {}
            if m.get("model") != "<synthetic>":      # the program's own error text, not an answer
                r["worked"] = True
                since[m.get("id")] = (m.get("model"), m.get("usage") or {})
        elif t != "user":
            r["worked"] = True
    if since:
        r["done"] = False
        for m, u in since.values():
            _split(r["tokens"], m, u)
    if key:
        r["billed"] = "key"


def _codex(r: dict, log: Path) -> None:
    for e in _events(log):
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
    for e in _events(log):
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
    for e in _events(log):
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
    for e in _events(log):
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
         "plan": None}
    READERS[pipe.split(":")[0]](r, Path(log))
    r["worked"] = r["worked"] or bool(r["tokens"])
    r["model"] = r["model"] or next((m for m in r["tokens"] if m), None)
    return r
