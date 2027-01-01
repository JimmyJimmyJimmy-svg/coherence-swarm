#!/usr/bin/env python3
"""What a triad accepts (core/triads/checks.py) and what the scouts' hook lets through (core/hooks/scout_hook.sh)."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

KIT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(KIT / "core" / "triads")]
import checks  # noqa: E402


class Findings(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix="seedling-A-test."))
        self.me = self.root / "triads" / "rent" / "a"
        self.me.mkdir(parents=True)
        (self.me / "quote.txt").write_text("x")
        (self.root / "CANON.md").write_text("x")

    def hand_in(self, *found, asked=(), **rest):
        (self.me / "findings.json").write_text(json.dumps({"findings": list(found), **rest}))
        return checks.findings(self.me, self.root, list(asked))

    def one(self, **k):
        return {"claim": "a thing", "evidence": ["quote.txt"], "holds_where": "here", "would_change_my_mind": "that", **k}

    def test_a_good_one(self):
        got, rest, probs = self.hand_in(self.one(), dead_ends=["by the month"])
        self.assertEqual((probs, rest["dead_ends"], len(got)), ([], ["by the month"], 1))

    def test_evidence_is_looked_for(self):
        got, _, probs = self.hand_in(self.one(evidence=["quote.txt:12", "CANON.md", "https://example.org/a", "gone.txt", "I saw it"]))
        self.assertEqual((len(got[0]["evidence"]), len(probs)), (3, 2))

    def test_without_evidence_it_is_kept(self):
        got, _, probs = self.hand_in(self.one(evidence=[]))
        self.assertEqual((got[0]["evidence"], probs), ([], []))

    def test_what_cannot_be_used(self):
        for raw in (None, "{", "[]", '{"findings": {}}', '{"findings": []}', '{"findings": ["x"]}'):
            (self.me / "findings.json").unlink(missing_ok=True)
            if raw is not None:
                (self.me / "findings.json").write_text(raw)
            got, _, probs = checks.findings(self.me, self.root, [])
            self.assertTrue(not got and probs, raw)

    def test_every_open_point_is_answered(self):
        _, _, probs = self.hand_in(self.one(on="q1"), asked=["q1", "q2"])
        self.assertIn("q2", " ".join(probs))
        _, rest, probs = self.hand_in(self.one(on="q1"), asked=["q1", "q2"], no_answer={"q2": "nobody knows yet"})
        self.assertEqual((probs, rest["no_answer"]), ([], {"q2": "nobody knows yet"}))
        self.assertIn('"on"', " ".join(self.hand_in(self.one(), asked=["q1"])[2]))

    def test_sizes(self):
        got, _, probs = self.hand_in(*[self.one(claim=f"thing {n}") for n in range(9)])
        self.assertEqual((len(got), len(probs)), (8, 1))
        self.assertTrue(self.hand_in(self.one(claim="x " * 400))[2])


class Comparison(unittest.TestCase):
    have = {"p1": ("one", True, "A laundry cleans a tent for a third"), "p2": ("two", True, "The laundry does it for a third."),
            "p3": ("one", True, "People ask every week"), "p4": ("three", False, "Nobody asks at all")}

    def compare(self, **d):
        f = Path(tempfile.mkdtemp(prefix="seedling-A-test."))
        (f / "comparison.json").write_text(json.dumps({"agreed": [], "open": [], "led_nowhere": [], **d}))
        return checks.comparison(f, {i: {"voice": v, "counts": c, "claim": t, "holds_where": "in town"} for i, (v, c, t) in self.have.items()})

    agreed = {"claim": "A laundry does it", "quotes": {"p1": "for a third", "p2": "the laundry does it"}}
    question = {"question": "Do people ask?", "settled_by": "ask them", "sides": [
        {"position": "yes", "findings": ["p3"], "leads_to": "buy"}, {"position": "no", "findings": ["p4"], "leads_to": "wait"}]}

    def wrong(self, text, **d):
        self.assertIn(text, " | ".join(self.compare(**d)[1]))

    def test_a_good_one(self):
        got, probs = self.compare(agreed=[self.agreed], open=[self.question])
        self.assertEqual((probs, len(got["agreed"]), len(got["open"])), ([], 1, 1))

    def test_nothing_is_lost_or_doubled(self):
        self.wrong("p3 is missing", agreed=[self.agreed], led_nowhere=[{"findings": ["p4"], "why": "x"}])
        self.wrong("p3 is in two places", agreed=[self.agreed], open=[self.question], led_nowhere=[{"findings": ["p3"], "why": "x"}])
        self.wrong("no finding p9", led_nowhere=[{"findings": ["p9"], "why": "x"}])

    def test_agreement_is_quoted(self):
        self.wrong("own words", agreed=[{**self.agreed, "quotes": {"p1": "for a third", "p2": "a laundry is cheap"}}], open=[self.question])
        self.wrong("own words", agreed=[{**self.agreed, "quotes": {"p1": "third", "p2": "the laundry does it"}}], open=[self.question])

    def test_agreement_needs_two_that_count(self):
        self.wrong("two voices", agreed=[{"claim": "x", "quotes": {"p1": "for a third", "p3": "ask every week"}}])
        self.wrong("two voices", agreed=[{"claim": "x", "quotes": {"p3": "ask every week", "p4": "nobody asks at"}}])

    def test_an_open_point_is_complete(self):
        self.wrong("leads_to", open=[{**self.question, "settled_by": ""}])
        self.wrong("no sides", open=[{"question": "x", "sides": []}])
        self.assertNotIn("leads_to", " ".join(self.compare(open=[{"question": "x", "sides": [{"position": "y", "findings": ["p3"]}]}])[1]))

    def test_odd_shapes_do_not_crash(self):
        for d in ({"agreed": {}}, {"open": ["x"]}, {"open": [{"sides": [3]}]}, {"led_nowhere": [None]}, {"agreed": [{"quotes": {"p1": 4}}]}):
            self.assertTrue(self.compare(**d)[1], d)


class Tension(unittest.TestCase):
    found = {"old1": ("a", 1, True), "old2": ("c", 1, True), "a2": ("a", 2, True), "b2": ("b", 2, True), "c2": ("c", 2, True), "c2x": ("c", 2, False)}

    def holds(self, one, two, **k):
        p = {"asked": 1, "settled_by": "a test", "sides": [{"findings": one, "leads_to": "buy"}, {"findings": two, "leads_to": "sell"}], **k}
        return checks.holds(p, {i: {"seat": s, "lap": n, "counts": c} for i, (s, n, c) in self.found.items()}, 2)

    def test_when_it_holds(self):
        self.assertTrue(self.holds(["old1", "a2", "b2"], ["old2", "c2"]))

    def test_when_it_does_not(self):
        for why, no in {"never asked about": self.holds(["a2"], ["c2"], asked=0), "nothing would settle it": self.holds(["a2"], ["c2"], settled_by=""),
                        "one side has given up": self.holds(["old1", "a2"], ["old2"]), "no evidence on one side": self.holds(["a2"], ["c2x"]),
                        "one scout on both sides": self.holds(["a2"], ["a2"]), "only one side": self.holds(["a2"], [])}.items():
            self.assertFalse(no, why)
        same = [{"findings": ["a2"], "leads_to": "Buy tents."}, {"findings": ["c2"], "leads_to": "buy tents"}]
        self.assertFalse(self.holds([], [], sides=same), "both lead to the same work")


class Makers(unittest.TestCase):
    def test_makers(self):
        for pipe, model, who in (("claude", None, "Anthropic"), ("antigravity", None, "Google"), ("gemini", None, "Google"), ("open:x", "qwen2.5-coder", "Alibaba"),
                                 ("open", "ollama/llama3.1", "Meta"), ("open", "deepseek-r1-distill-llama", None), ("open", "local-model", None), ("open", "dolphin", None)):
            self.assertEqual(checks.maker(pipe, model), who, f"{pipe} {model}")


class Looked(unittest.TestCase):
    marks = {"a": "MARK-A", "b": "MARK-B", "record": "MARK-R"}

    def log(self, command="ls", output="", key="input", pipe="claude", seat="a"):
        f = Path(tempfile.mkdtemp(prefix="seedling-A-test.")) / "log"
        f.write_text(json.dumps({"m": {"content": [{"type": "tool_use", key: {"command": command}}]}}) + "\nnot json\n" + json.dumps({"output": output}) + "\n")
        return checks.looked(f, pipe, "rent", seat, ("a", "b", "c", "compare"), self.marks)

    def test_it_looked(self):
        for cmd in ("cat ../b/findings.json", "cat /o/triads/rent/c/x", "cat ../*/findings.json", "cat /o/triads/*/b/x", "cat ../triad.json",
                    "tail /o/logs/rent-b-2027.jsonl", "cat /o/triads/rent/triad.json"):
            for key in ("input", "rawInput", "parameters", "command"):          # as the different programs name it
                self.assertTrue(self.log(cmd, key=key), (cmd, key))
        for out in ("… MARK-B …", "… MARK-R …", 'triads/rent/b/findings.json:    "claim": "x"', "/o/logs/rent-c-2027.jsonl:{}"):
            self.assertTrue(self.log(output=out), out)

    def test_it_did_not(self):
        for cmd, out in (("ls ..", "a b c"), ("cat ../../../README.md", ""), ("cat /o/triads/rent/a/x", "MARK-A"), ("ls -R /o", "triads/rent/b:\nfindings.json"),
                         ("cat /o/triads/rent-old/b/x", ""), ("cat ../backup/x", ""), ("cat x/../b/y", ""), ("python3 -c 'print(1)'", "rent-beach")):
            self.assertEqual(self.log(cmd, out), "", cmd)

    def test_a_look_that_was_refused_is_none(self):
        say = "Look for yourself: agreement counts only when nobody saw the others' work."
        for asked, said in (({"type": "tool_use", "id": "t1", "input": {"command": "cat ../b/x"}}, {"tool_use_id": "t1", "content": f"PreToolUse:Bash hook error: {say}"}),
                            ({"toolCallId": "t1", "rawInput": {"command": "cat ../b/x"}}, {"toolCallId": "t1", "content": [{"text": f"Hook denied: {say}"}]})):
            f = Path(tempfile.mkdtemp(prefix="seedling-A-test.")) / "log"
            look = lambda *lines: f.write_text("\n".join(map(json.dumps, lines))) and checks.looked(f, "claude", "rent", "a", ("a", "b", "c", "compare"), self.marks)
            self.assertEqual(look(asked, said), "")
            self.assertTrue(look(asked, said, json.loads(json.dumps(asked).replace("t1", "t2"))), "another try got through")
            self.assertTrue(look(asked, {"text": say}), "the scout only said so")

    def test_codex_is_read_from_its_own_record(self):
        home = Path(tempfile.mkdtemp(prefix="seedling-A-test."))
        log = home / "log"
        log.write_text('{"type":"thread.started","thread_id":"t-1"}\n{"type":"item.completed","item":{"type":"tool_call","tool":"shell"}}\n')
        os.environ["CODEX_HOME"] = str(home)
        look = lambda: checks.looked(log, "codex", "rent", "a", ("a", "b", "c", "compare"), self.marks)
        self.assertIsNone(look(), "no record: it cannot be told")
        rec = home / "sessions" / "2027" / "01" / "rollout-x-t-1.jsonl"
        rec.parent.mkdir(parents=True)
        rec.write_text(json.dumps({"payload": {"type": "function_call", "arguments": json.dumps({"cmd": "rg tents"})}}))
        self.assertEqual(look(), "")
        peek = json.dumps({"payload": {"type": "custom_tool_call", "input": 'const r = await tools.exec_command({cmd: "cat ../b/findings.json"}); text(r)'}})
        sub = rec.parent / "rollout-y-t-2.jsonl"
        sub.write_text('{"payload":{"id":"t-2","session_id":"t-9"}}\n' + peek)
        self.assertEqual(look(), "", "another session's record")
        sub.write_text('{"payload":{"id":"t-2","session_id":"t-1"}}\n' + peek)
        self.assertTrue(look(), "an agent it started itself")
        sub.unlink()
        rec.write_text(peek)
        self.assertTrue(look())
        del os.environ["CODEX_HOME"]


class Hook(unittest.TestCase):
    root = Path(tempfile.mkdtemp(prefix="seedling-A-test.")).resolve()
    me = root / "triads" / "rent" / "a"
    me.mkdir(parents=True)

    def denied(self, tool, **given):
        say = json.dumps({"cwd": str(self.me), "tool_name": tool, "tool_input": given})
        p = subprocess.run(["bash", str(KIT / "core" / "hooks" / "scout_hook.sh"), str(self.me)], input=say, capture_output=True, text=True,
                           env={**os.environ, "ORGANISM_ROOT": str(self.root)})
        self.assertEqual(p.returncode, 0, p.stderr)
        return bool(p.stdout) and json.loads(p.stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"

    def test_denied(self):
        r = self.root
        for tool, given in (("Read", {"file_path": f"{r}/triads/rent/b/findings.json"}), ("Bash", {"command": "cat ../b/findings.json"}), ("Bash", {"command": "ls .."}),
                            ("Bash", {"command": f"ls {r}/triads"}), ("Bash", {"command": f"cat {r}/logs/x.jsonl"}), ("run_terminal_command", {"command": "cat ../../../logs/x"}),
                            ("Glob", {"pattern": "*", "path": ".."}), ("Bash", {"command": f"cat {r}/.organism/registry.json"}), ("Bash", {"command": "cd ../../.. && cat triads/rent/b/x"}),
                            ("Bash", {"command": f"grep -rn tents {r}"}), ("Bash", {"command": "grep -R tents ../../.."}), ("Bash", {"command": "organism triad show rent --json"}),
                            ("Write", {"file_path": f"{r}/CANON.md", "content": "x"}), ("Edit", {"file_path": "../b/findings.json"}), ("search_replace", {"file_path": f"{r}/triads/rent/ab/x"})):
            self.assertTrue(self.denied(tool, **given), (tool, given))

    def test_let_through(self):
        r = self.root
        for tool, given in (("Read", {"file_path": f"{r}/CANON.md"}), ("Read", {"file_path": f"{self.me}/findings-1.json"}), ("Bash", {"command": "cat ../../../README.md"}),
                            ("Bash", {"command": f"rg tents {r}"}), ("Bash", {"command": f"grep -r --exclude-dir=triads --exclude-dir=logs --exclude-dir=.organism tents {r}"}),
                            ("Bash", {"command": f"grep -rn tents {r}/docs"}), ("Bash", {"command": "git log HEAD~3..HEAD"}), ("Bash", {"command": "rg -g '!logs/' x ../../../docs"}),
                            ("Write", {"file_path": f"{self.me}/findings.json", "content": "see ../b and /logs/ and triads/"}), ("Write", {"file_path": "evidence/x.txt", "content": "..."}),
                            ("WebFetch", {"url": "https://example.org/logs/a"}), ("Bash", {"command": "echo wait..."}), ("Bash", {"command": f"cd {self.me} && python3 -m json.tool findings.json"})):
            self.assertFalse(self.denied(tool, **given), (tool, given))


if __name__ == "__main__":
    unittest.main()
