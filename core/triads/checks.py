"""checks.py — what a triad accepts: a scout's findings, a comparison, and whether a scout looked at the others. It reads
files and decides; it starts and changes nothing. Used by triad.py."""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

MAX_FINDINGS, MAX_OPEN, MAX_CLAIM = 8, 6, 600         # CONVENTIONS: more than this cannot be asked again one by one
PIPE_MAKERS = {"claude": "Anthropic", "codex": "OpenAI", "gemini": "Google", "antigravity": "Google", "grok": "xAI"}
MODEL_MAKERS = {"claude": "Anthropic", "gpt": "OpenAI", "codex": "OpenAI", "gemini": "Google", "gemma": "Google", "grok": "xAI",
                "llama": "Meta", "mistral": "Mistral", "mixtral": "Mistral", "codestral": "Mistral", "devstral": "Mistral",
                "qwen": "Alibaba", "deepseek": "DeepSeek", "phi": "Microsoft", "glm": "Zhipu", "kimi": "Moonshot"}


def maker(pipe: str, model: str | None = None) -> str | None:
    """Who made the model behind a session. None when that cannot be told: such a model counts as nobody."""
    base = (pipe or "").split(":")[0]
    if base in PIPE_MAKERS:
        return PIPE_MAKERS[base]
    found = {m for name, m in MODEL_MAKERS.items() if re.search(rf"(?<![a-z]){name}(?![a-z])", (model or "").lower())}
    return found.pop() if len(found) == 1 else None      # two names, such as a model trained on another's answers: nobody


def _text(v) -> str:
    return " ".join(v.split()) if isinstance(v, str) else ""


def _read(f: Path):
    try:
        return json.loads(f.read_text(encoding="utf-8")), ""
    except FileNotFoundError:
        return None, f"{f.name} is not there"
    except (OSError, ValueError) as e:
        return None, f"{f.name} cannot be read as JSON ({e})"


# --- what a scout hands in ---

def _evidence(items, places: list[Path]) -> tuple[list[str], list[str]]:
    good, bad = [], []
    for e in items if isinstance(items, list) else []:
        e = _text(e)
        if re.match(r"https?://\S+\.\S+$", e):
            good.append(e)
            continue
        name = re.sub(r"(:\d+(-\d+)?|#L?\d+(-L?\d+)?)$", "", e)       # file.py:12 is that file
        hit = next((p for d in places if name and (p := d / name).is_file()), None)
        if hit:
            good.append(str(hit.resolve()) + e[len(name):])
        else:
            bad.append(e)
    return good, bad


def findings(folder: Path, root: Path, asked: list[str]) -> tuple[list[dict], dict, list[str]]:
    """(findings, {"dead_ends", "no_answer"}, problems). What can be used is returned even when there are problems."""
    d, why = _read(folder / "findings.json")
    if why:
        return [], {}, [why]
    if not isinstance(d, dict) or not isinstance(d.get("findings"), list):
        return [], {}, ['findings.json needs a list called "findings"']
    out, probs = [], []
    skipped = d.get("no_answer") if isinstance(d.get("no_answer"), dict) else {}
    for n, f in enumerate(d["findings"], 1):
        if not isinstance(f, dict) or not _text(f.get("claim")):
            probs.append(f"finding {n} has no claim")
            continue
        if len(_text(f["claim"])) > MAX_CLAIM:
            probs.append(f"finding {n} is longer than {MAX_CLAIM} characters: one thing, in a sentence or two")
        good, bad = _evidence(f.get("evidence"), [folder, root])
        probs += [f"finding {n}: the evidence '{b[:120]}' is neither a file that exists nor a web address" for b in bad]
        probs += [f'finding {n} has no "{k}"' for k in ("holds_where", "would_change_my_mind") if not _text(f.get(k))]
        on = _text(f.get("on")) or None
        if asked and on not in asked:
            probs.append(f'finding {n}: "on" must name the question it answers ({", ".join(asked)})')
            continue
        out.append({"claim": _text(f["claim"])[:MAX_CLAIM], "evidence": good, "holds_where": _text(f.get("holds_where")),
                    "would_change_my_mind": _text(f.get("would_change_my_mind")), "on": on if asked else None})
    if not out and not (asked and skipped):
        probs.append("there is not one finding in it")
    if len(out) > MAX_FINDINGS and not asked:
        probs.append(f"{len(out)} findings: keep the {MAX_FINDINGS} that matter most")
        out = out[:MAX_FINDINGS]
    open_ = [q for q in asked if q not in {f["on"] for f in out} and not _text(skipped.get(q))]
    probs += [f'{q} has no finding, and no reason under "no_answer"' for q in open_]
    return out, {"dead_ends": [t for x in d.get("dead_ends") or [] if (t := _text(x))] if isinstance(d.get("dead_ends"), list) else [],
                 "no_answer": {q: _text(skipped[q]) for q in asked if _text(skipped.get(q))}}, probs


# --- what the comparison hands in ---

def _norm(s: str) -> str:
    return " ".join(re.findall(r"\w+", (s or "").lower()))


def comparison(folder: Path, material: dict[str, dict]) -> tuple[dict, list[str]]:
    """({"agreed", "open", "led_nowhere"}, problems). material: id -> {"voice", "counts", "claim", "holds_where", ...}.
    With a problem left it is not used at all: every finding must have landed in exactly one place."""
    d, why = _read(folder / "comparison.json")
    if why:
        return {}, [why]
    if not isinstance(d, dict):
        return {}, ["comparison.json must be one object"]
    out, probs, place = {"agreed": [], "open": [], "led_nowhere": []}, [], {}

    def take(ids, where: str) -> list[str]:
        mine = []
        for i in ids if isinstance(ids, (list, dict)) else []:
            if i not in material:
                probs.append(f"{where}: there is no finding {i}")
            elif i in place:
                probs.append(f"{i} is in two places: {place[i]} and {where}")
            else:
                place[i] = where
                mine.append(i)
        if not ids:
            probs.append(f"{where} names no finding")
        return mine

    def rows(key: str):
        v = d.get(key)
        if not isinstance(v, list):
            probs.append(f'"{key}" must be a list')
            return []
        return [(f"{key} {n}", x if isinstance(x, dict) else {}) for n, x in enumerate(v, 1)]

    for where, x in rows("agreed"):
        quotes = x.get("quotes") if isinstance(x.get("quotes"), dict) else {}
        ids = take(quotes, where)
        for i in ids:
            q, f = _norm(quotes[i] if isinstance(quotes[i], str) else ""), material[i]
            if len(q.split()) < 3 or f" {q} " not in f" {_norm(f['claim'])} | {_norm(f['holds_where'])} ":
                probs.append(f"{where}: the quote for {i} is not in its own words")
        if len({material[i]["voice"] for i in ids if material[i]["counts"]}) < 2:
            probs.append(f'{where} needs two voices whose findings count ("counts": true). If there is only one, it is an open question')
        if not _text(x.get("claim")):
            probs.append(f"{where} has no claim")
        out["agreed"].append({"claim": _text(x.get("claim")), "quotes": {i: _text(quotes[i]) for i in ids}})
    for where, x in rows("open"):
        sides = [s for s in x.get("sides") or [] if isinstance(s, dict)] if isinstance(x.get("sides"), list) else []
        if not _text(x.get("question")):
            probs.append(f"{where} has no question")
        if not sides:
            probs.append(f"{where} has no sides")
        got = [{"position": _text(s.get("position")), "leads_to": _text(s.get("leads_to")),
                "findings": take(s.get("findings"), f"{where}, side {n}")} for n, s in enumerate(sides, 1)]
        if any(not s["position"] for s in got):
            probs.append(f"{where}: every side needs its position")
        if len(got) > 1 and (any(not s["leads_to"] for s in got) or not _text(x.get("settled_by"))):
            probs.append(f'{where}: say what each side would lead to ("leads_to") and what would settle it ("settled_by")')
        out["open"].append({"question": _text(x.get("question")), "sides": got, "settled_by": _text(x.get("settled_by"))})
    for where, x in rows("led_nowhere"):
        out["led_nowhere"].append({"findings": take(x.get("findings"), where), "why": _text(x.get("why"))})
        if not _text(x.get("why")):
            probs.append(f"{where} does not say why")
    if len(out["open"]) > MAX_OPEN:
        probs.append(f"{len(out['open'])} open questions: put together what belongs together, {MAX_OPEN} at most")
    probs += [f"{i} is missing: every finding goes to agreed, open or led_nowhere" for i in material if i not in place]
    return out, probs


def holds(point: dict, found: dict[str, dict], lap: int) -> bool:
    """A tension holds when it survived a lap aimed at it: in that lap two different scouts stood on two different sides, each
    with evidence, the sides lead to different work, and it is known what would settle it."""
    if not point["asked"] or not point["settled_by"]:
        return False
    stood = [({found[i]["seat"] for i in s["findings"] if found[i]["lap"] == lap and found[i]["counts"]}, _norm(s["leads_to"]))
             for s in point["sides"]]
    return any(a and b and len(a | b) > 1 and x and y and x != y
               for n, (a, x) in enumerate(stood) for b, y in stood[n + 1:])


# --- did it look? ---

_ASKED = {"input", "rawInput", "command", "parameters", "arguments", "args"}      # what a tool was asked, in every program's log


_REFUSED = re.compile(r"(?:PreToolUse:\w+ hook error|Hook denied): Look for yourself")        # scout_hook.sh, in Claude Code and in Grok


def _walk(o, asked: list, seen: list, inside: bool = False, call: str = "") -> None:
    """Sort every text of one line of a log: what was given to a tool, and the rest; each with the id of its tool call."""
    if isinstance(o, dict):
        call = next((o[k] for k in ("tool_use_id", "toolCallId", "call_id", "id") if isinstance(o.get(k), str)), call)
        for k, v in o.items():
            _walk(v, asked, seen, inside or k in _ASKED, call)
    elif isinstance(o, list):
        for v in o:
            _walk(v, asked, seen, inside, call)
    elif isinstance(o, str):
        (asked if inside else seen).append((call, o))


def _record_of(pipe: str, text: str) -> str | None:
    """Everything the session did. Codex prints only that it used a tool, so its own records are read: the one of the session
    and those of the agents it started itself, which carry its id."""
    if pipe.split(":")[0] != "codex":
        return text
    m = re.search(r'"thread_id":\s*"([\w-]+)"', text)
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "sessions"
    main = next(home.glob(f"**/rollout-*{m[1]}.jsonl"), None) if m and home.is_dir() else None
    if not main:
        return None
    for f in sorted(home.glob("**/rollout-*.jsonl")):
        if f.name >= main.name:             # the names begin with the time
            with open(f, encoding="utf-8", errors="replace") as fh:
                first = fh.readline()
                if f == main or f'"{m[1]}"' in first:
                    text += f"\n{first}{fh.read()}"
    return text


def looked(log: Path, pipe: str, tid: str, seat: str, seats: tuple, marks: dict[str, str]) -> str | None:
    """What a scout saw of the others, '' = nothing, None = its log does not say. marks: a secret word in everybody else's
    findings and in the triad's own record."""
    try:
        text = _record_of(pipe, log.read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return None
    if text is None:
        return None
    hit = next((who for who, mark in marks.items() if who != seat and mark in text), None)
    if hit:
        return "it saw the record of the triad" if hit == "record" else f"it saw what scout {hit} wrote"
    asked, seen = [], []
    for line in text.splitlines():
        try:
            _walk(json.loads(line), asked, seen)
        except ValueError:
            seen.append(("", line))
    refused = {call for call, t in seen if _REFUSED.match(t)} - {""}       # our hook said no: it saw nothing
    asked = [(call, t) for call, t in asked if call not in refused]
    rest = "|".join(s for s in seats if s != seat)
    names = re.compile(rf"triads/(?:{tid}/)?(?:\*|\{{)|triads/{tid}/(?:{rest}|triad\.json)(?![\w-])|(?<![\w-]){tid}-(?:{rest})(?!\w|-[a-z])"
                       rf"|(?<![\w.]/)(?<![\w./])\.\./(?:{rest}|\*|\{{|triad\.json)(?![\w-])")
    hits = re.compile(rf"(?:triads/{tid}/(?:{rest}|triad\.json)|logs/{tid}-(?:{rest})-)[\w./-]*:[ \t]*[^\s\\]")       # as grep prints them
    for where, rx, texts in (("it opened", names, asked), ("a search showed it", hits, seen)):
        m = next((m for _, t in texts if (m := rx.search(t))), None)
        if m:
            return f"{where} {m[0].strip(': ')}"
    return ""
