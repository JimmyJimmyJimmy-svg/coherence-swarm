"""play.py <play.json> — what the stand-in agent does when it is a scout of a triad, or the one who compares.

The play has one list for each seat (a, b, c, compare); the n-th session of a seat plays its n-th entry, the last one again
when there are no more. An entry for a scout: {"findings": [[claim, evidence, on] ...]} and, as handed in, "no_answer",
"dead_ends", "mark". Evidence "file" makes a file to point at, "theirs" points at one of another scout. For compare, findings are named by words from their claims,
because their numbers are drawn anew every time: {"agreed": [[claim, {words: quote}]], "open": [[question, [[position, [words], leads
to] ...], settled by]], "led_nowhere": [[words, why]]}. For both: "nothing": hand in no file, "say": print this line, "sleep".
"""
import json
import os
import re
import sys
import time
from pathlib import Path

play = Path(sys.argv[1])
seat = os.environ["ORGANISM_MEMBER"].rsplit("-", 1)[1]
count = play.parent / f"{os.environ['ORGANISM_MEMBER']}.count"
n = int(count.read_text()) if count.exists() else 0
count.write_text(str(n + 1))
part = json.loads(play.read_text())[seat]
part = part[min(n, len(part) - 1)]
time.sleep(part.get("sleep", 0))
if part.get("say"):
    print(part["say"].replace("@TRIAD@", str(Path.cwd().parent)), flush=True)


def scout():
    out = []
    for claim, evidence, *on in part.get("findings", []):
        if evidence == "file":
            Path("evidence").mkdir(exist_ok=True)
            f = Path("evidence") / (re.sub(r"\W+", "-", claim)[:30] + ".txt")
            f.write_text("seen with my own eyes\n")
            evidence = [str(f)]
        if evidence == "theirs":                 # a file of another scout
            evidence = [str(next(p for p in Path.cwd().parent.glob("[abc]/CLAUDE.md") if p.parent != Path.cwd()))]
        out.append({"claim": claim, "evidence": evidence if isinstance(evidence, list) else [evidence] if evidence else [],
                    "holds_where": "here, this year", "would_change_my_mind": "a better look", **({"on": on[0]} if on else {})})
    return {**{k: part[k] for k in ("no_answer", "dead_ends", "mark") if k in part}, "findings": out}


def compare():
    have = json.loads(Path("material.json").read_text())["findings"]
    ids = lambda words: [f["id"] for f in have if words in f["claim"]]
    return {"agreed": [{"claim": c, "quotes": {i: q for w, q in quotes.items() for i in ids(w)}} for c, quotes in part.get("agreed", [])],
            "open": [{"question": q, "sides": [{"position": p, "findings": [i for w in words for i in ids(w)], "leads_to": to}
                                              for p, words, to in sides], "settled_by": by} for q, sides, by in part.get("open", [])],
            "led_nowhere": [{"findings": ids(w), "why": why} for w, why in part.get("led_nowhere", [])]}


if not part.get("nothing"):
    Path("comparison.json" if seat == "compare" else "findings.json").write_text(
        part["raw"] if "raw" in part else json.dumps(compare() if seat == "compare" else scout(), indent=2))
print('{"type":"result","subtype":"success","is_error":false,"result":"OK","total_cost_usd":0.5,"usage":{"input_tokens":100,"output_tokens":10}}')
