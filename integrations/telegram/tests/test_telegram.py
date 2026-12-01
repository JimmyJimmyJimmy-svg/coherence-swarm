#!/usr/bin/env python3
"""Hermetic tests for integrations/telegram (fake Bot API on 127.0.0.1)."""
import json, sys, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True  # never write __pycache__ into the kit
sys.path.insert(0, str(HERE.parent)); sys.path.insert(0, str(HERE.parents[1] / "_lib"))
from fakeapi import FakeAPI, make_organism, run, last_line  # noqa: E402

S = HERE.parent
TOK = "123456:" + "A" * 30
OWNER, STRANGER, CHAT = 1111, 2222, "1111"
DEFAULT_CHAT, MEMBER_CHAT = "-100" + "5", "-100" + "7"


def fake(api, updates=None):
    st = {"sent": [], "updates": list(updates or []), "answered": [], "edited": 0}
    base = f"/bot{TOK}/"
    api.route("POST", base + "getMe", lambda r: (200, {"ok": True, "result": {"id": 9, "is_bot": True}}))
    api.route("POST", r"/bot[^/]+/getMe", lambda r: (401, {"ok": False, "description": "Unauthorized"}))
    def send(r):
        st["sent"].append(r["json"]); return 200, {"ok": True, "result": {"message_id": len(st["sent"])}}
    api.route("POST", base + "sendMessage", send)
    def upd(r):
        off = r["json"].get("offset", 0)
        return 200, {"ok": True, "result": [u for u in st["updates"] if u["update_id"] >= off]}
    api.route("POST", base + "getUpdates", upd)
    api.route("POST", base + "answerCallbackQuery", lambda r: (st["answered"].append(r["json"]["text"]) or (200, {"ok": True})))
    def edit(r):
        st["edited"] += 1; return 200, {"ok": True}
    api.route("POST", base + "editMessageReplyMarkup", edit)
    return st


def cb(uid, user, data, chat=CHAT):
    return {"update_id": uid, "callback_query": {"id": f"q{uid}", "from": {"id": user}, "data": data,
                                                 "message": {"chat": {"id": int(chat)}, "message_id": 1}}}


class T(unittest.TestCase):
    def org(self, api, **kw):
        return make_organism({"TELEGRAM_BOT_TOKEN": TOK, "TELEGRAM_API_BASE": api.base, "TELEGRAM_CHAT_ID": CHAT,
                              "TELEGRAM_APPROVER_IDS": str(OWNER), **kw})

    def test_smoke(self):
        cp = run(S / "smoke", root=make_organism())
        self.assertEqual((cp.returncode, last_line(cp)), (3, "SMOKE telegram SKIP missing TELEGRAM_BOT_TOKEN"))
        with FakeAPI() as api:
            st = fake(api)
            cp = run(S / "smoke", root=self.org(api))
            self.assertEqual(cp.returncode, 0, cp.stdout + cp.stderr); self.assertEqual(st["sent"], [])
            cp = run(S / "smoke", "--send", root=self.org(api))
            self.assertEqual(cp.returncode, 0); self.assertEqual(len(st["sent"]), 1)
            self.assertNotIn("parse_mode", st["sent"][0])
            cp = run(S / "smoke", root=self.org(api, TELEGRAM_BOT_TOKEN="999:bad"))
            self.assertEqual(cp.returncode, 1); self.assertIn("Unauthorized", last_line(cp))
            self.assertNotIn(TOK, cp.stdout + cp.stderr)

    def test_notify_skip_when_unconfigured(self):
        cp = run(S / "notify", "hello", root=make_organism())
        self.assertEqual(cp.returncode, 0); self.assertTrue(cp.stdout.startswith("SKIP"))

    def test_notify_routing_and_chunking(self):
        with FakeAPI() as api:
            st = fake(api)
            root = self.org(api)
            (root / ".organism" / "notify.json").write_text(json.dumps(
                {"telegram": {"default_chat": DEFAULT_CHAT, "members": {"steward-ops": MEMBER_CHAT}}}))
            self.assertEqual(run(S / "notify", "--member", "steward-ops", "a *raw* _text_", root=root).returncode, 0)
            self.assertEqual(run(S / "notify", "--member", "sub-other", "x", root=root).returncode, 0)
            self.assertEqual(run(S / "notify", root=root, stdin="y" * 9000).returncode, 0)
            chats = [m["chat_id"] for m in st["sent"]]
            self.assertEqual(chats, [MEMBER_CHAT] + [DEFAULT_CHAT] * 4)
            self.assertEqual(st["sent"][0]["text"], "a *raw* _text_")
            self.assertEqual(run(S / "notify", root=root, stdin="").returncode, 2)

    def test_approval_flow(self):
        with FakeAPI() as api:
            st = fake(api)
            root = self.org(api)
            self.assertEqual(run(S / "approve", "request", "deploy-v2", "Ship v2 to production?", root=root).returncode, 0)
            self.assertEqual(st["sent"][0]["reply_markup"]["inline_keyboard"][0][0]["callback_data"], "approve:deploy-v2")
            self.assertEqual(run(S / "approve", "status", "deploy-v2", root=root).returncode, 2)
            # a stranger's press and a press in another chat are ignored; then the approver presses Reject
            st["updates"] += [cb(10, STRANGER, "approve:deploy-v2"), cb(11, OWNER, "approve:deploy-v2", chat="999"),
                              cb(12, OWNER, "reject:deploy-v2")]
            cp = run(S / "approve", "poll", root=root)
            self.assertEqual(cp.returncode, 0, cp.stderr); self.assertIn("REJECTED: deploy-v2", cp.stdout)
            self.assertEqual(st["answered"], ["not accepted", "not accepted", "REJECTED"])
            self.assertEqual(run(S / "approve", "status", "deploy-v2", root=root).returncode, 1)
            self.assertEqual(json.loads((root / ".organism/run/telegram_offset.json").read_text())["offset"], 13)
            # replays do not flip an answered request; a reused id is refused
            st["updates"].append(cb(13, OWNER, "approve:deploy-v2"))
            run(S / "approve", "poll", root=root)
            self.assertEqual(run(S / "approve", "status", "deploy-v2", root=root).stdout.strip(), "REJECTED")
            self.assertEqual(run(S / "approve", "request", "deploy-v2", "again?", root=root).returncode, 2)
            # typed command path + wait
            run(S / "approve", "request", "rotate-keys", "Rotate keys?", root=root)
            st["updates"].append({"update_id": 14, "message": {"from": {"id": OWNER}, "chat": {"id": int(CHAT)},
                                                               "text": "/approve rotate-keys"}})
            cp = run(S / "approve", "wait", "rotate-keys", "--timeout", "5", "--interval", "0.1", root=root)
            self.assertEqual((cp.returncode, cp.stdout.strip()), (0, "APPROVED"))
            self.assertEqual(run(S / "approve", "status", "nope", root=root).returncode, 4)

    def test_approval_needs_approvers_and_valid_id(self):
        with FakeAPI() as api:
            fake(api)
            root = self.org(api, TELEGRAM_APPROVER_IDS="")
            self.assertEqual(run(S / "approve", "request", "x1", "q", root=root).returncode, 2)
            root = self.org(api)
            self.assertEqual(run(S / "approve", "request", "Bad Id", "q", root=root).returncode, 2)

    def test_wait_timeout(self):
        with FakeAPI() as api:
            fake(api)
            root = self.org(api)
            run(S / "approve", "request", "slow", "q", root=root)
            cp = run(S / "approve", "wait", "slow", "--timeout", "0.3", "--interval", "0.1", root=root)
            self.assertEqual((cp.returncode, cp.stdout.strip()), (2, "PENDING"))

    def test_chat_ids(self):
        with FakeAPI() as api:
            fake(api, updates=[{"update_id": 1, "message": {"from": {"id": OWNER, "first_name": "Sam"},
                                                            "chat": {"id": int(CHAT), "first_name": "Sam"}, "text": "secret words"}}])
            cp = run(S / "chat-ids", root=self.org(api))
            self.assertEqual(cp.returncode, 0); self.assertIn("1111", cp.stdout); self.assertNotIn("secret words", cp.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=1)
