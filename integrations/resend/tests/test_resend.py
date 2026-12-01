#!/usr/bin/env python3
"""Hermetic tests for integrations/resend (fake API on 127.0.0.1)."""
import sys, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True  # never write __pycache__ into the kit
sys.path.insert(0, str(HERE.parents[1] / "_lib"))
from fakeapi import FakeAPI, make_organism, run, last_line  # noqa: E402

S = HERE.parent
KEY = "re_" + "k" * 20


def fake(api, restricted=False):
    sent = []
    def dom(r):
        if r["headers"].get("authorization") != f"Bearer {KEY}":
            return 401, {"statusCode": 401, "name": "validation_error", "message": "API key is invalid"}
        if restricted:
            return 401, {"statusCode": 401, "name": "restricted_api_key", "message": "This API key is restricted to only send emails"}
        return 200, {"data": [{"name": "example.com", "status": "verified"}, {"name": "example.test", "status": "pending"}]}
    api.route("GET", "/domains", dom)
    api.route("POST", "/emails", lambda r: (sent.append(r) or (200, {"id": "em_1"})))
    return sent


class T(unittest.TestCase):
    def org(self, api, **kw):
        return make_organism({"RESEND_API_KEY": KEY, "RESEND_API_BASE": api.base, **kw})

    def test_smoke(self):
        self.assertEqual(run(S / "smoke", root=make_organism()).returncode, 3)
        with FakeAPI() as api:
            sent = fake(api)
            cp = run(S / "smoke", root=self.org(api))
            self.assertEqual(cp.returncode, 0); self.assertIn("2 domain(s), 1 verified", last_line(cp)); self.assertEqual(sent, [])
            cp = run(S / "smoke", root=self.org(api, RESEND_API_KEY="re_bad"))
            self.assertEqual(cp.returncode, 1); self.assertIn("invalid", last_line(cp))
            cp = run(S / "smoke", "--send", root=self.org(api))
            self.assertEqual(cp.returncode, 1)  # needs --to and RESEND_FROM
            cp = run(S / "smoke", "--send", "--to", "me@example.test", root=self.org(api, RESEND_FROM="bot@example.test"))
            self.assertEqual(cp.returncode, 0); self.assertEqual(len(sent), 1)
        with FakeAPI() as api:
            fake(api, restricted=True)
            cp = run(S / "smoke", root=self.org(api))
            self.assertEqual(cp.returncode, 0); self.assertIn("send-only", last_line(cp))

    def test_send_dry_run_default(self):
        with FakeAPI() as api:
            sent = fake(api)
            root = self.org(api, RESEND_FROM="bot@example.test")
            cp = run(S / "send", "--to", "a@example.test", "--subject", "hi", "--text", "body", root=root)
            self.assertEqual(cp.returncode, 0); self.assertIn("dry run", cp.stdout); self.assertEqual(sent, [])
            cp = run(S / "send", "--to", "a@example.test", "--subject", "hi", "--text", "body", "--idempotency-key", "k1", "--send", root=root)
            self.assertEqual(cp.returncode, 0, cp.stderr); self.assertEqual(sent[0]["headers"]["idempotency-key"], "k1")
            self.assertEqual(sent[0]["json"]["to"], ["a@example.test"])


if __name__ == "__main__":
    unittest.main(verbosity=1)
