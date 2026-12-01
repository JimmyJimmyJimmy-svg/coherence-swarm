#!/usr/bin/env python3
"""Hermetic tests for integrations/stripe (fake API on 127.0.0.1; no network, no real keys)."""
import json, os, sys, tempfile, time, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True  # never write __pycache__ into the kit
sys.path.insert(0, str(HERE.parent)); sys.path.insert(0, str(HERE.parents[1] / "_lib"))
from fakeapi import tmpdir, FakeAPI, make_organism, run, last_line  # noqa: E402
import stripe_client as sc  # noqa: E402

SMOKE = HERE.parent / "smoke"
FAKE_TEST_KEY = "sk_test_" + "x" * 24
FAKE_LIVE_KEY = "rk_live_" + "y" * 24


def fake_stripe(api, store):
    def auth_ok(req):
        return req["headers"].get("authorization", "").startswith("Bearer sk_test_")
    def lst(req):
        return (200, {"object": "list", "data": [], "has_more": False}) if auth_ok(req) else (401, {"error": {"message": "Invalid API Key provided"}})
    def create(req):
        store["n"] += 1; cid = f"cus_fake{store['n']}"; store["live"].add(cid)
        assert req["form"]["metadata[created_by]"] == ["organism-smoke"]
        return 200, {"id": cid, "object": "customer"}
    def delete(req):
        cid = req["path"].rsplit("/", 1)[1]; store["live"].discard(cid)
        return 200, {"id": cid, "deleted": True}
    api.route("GET", "/v1/customers", lst)
    api.route("POST", "/v1/customers", create)
    api.route("DELETE", r"/v1/customers/cus_\w+", delete)


class T(unittest.TestCase):
    def test_smoke_skip_without_key(self):
        cp = run(SMOKE, root=make_organism())
        self.assertEqual(cp.returncode, 3); self.assertEqual(last_line(cp), "SMOKE stripe SKIP missing STRIPE_SECRET_KEY")

    def test_smoke_refuses_live_key_without_network(self):
        cp = run(SMOKE, root=make_organism({"STRIPE_SECRET_KEY": FAKE_LIVE_KEY, "STRIPE_API_BASE": "http://127.0.0.1:9"}))
        self.assertEqual(cp.returncode, 1); self.assertIn("live key refused", last_line(cp))

    def test_smoke_read_and_write(self):
        store = {"n": 0, "live": set()}
        with FakeAPI() as api:
            fake_stripe(api, store)
            root = make_organism({"STRIPE_SECRET_KEY": FAKE_TEST_KEY, "STRIPE_API_BASE": api.base})
            cp = run(SMOKE, root=root)
            self.assertEqual(cp.returncode, 0, cp.stdout + cp.stderr); self.assertIn("PASS test key", last_line(cp))
            self.assertEqual([c["method"] for c in api.calls], ["GET"])  # read-only by default
            cp = run(SMOKE, "--write", root=root)
            self.assertEqual(cp.returncode, 0, cp.stdout + cp.stderr); self.assertIn("created + deleted", last_line(cp))
            self.assertEqual(store["live"], set())
            self.assertNotIn(FAKE_TEST_KEY, cp.stdout + cp.stderr)

    def test_smoke_fail_on_bad_key(self):
        with FakeAPI() as api:
            fake_stripe(api, {"n": 0, "live": set()})
            cp = run(SMOKE, root=make_organism({"STRIPE_SECRET_KEY": "sk_tset_bad", "STRIPE_API_BASE": api.base}))
            self.assertEqual(cp.returncode, 1); self.assertIn("http 401", last_line(cp))

    def test_live_key_refused_in_library(self):
        with self.assertRaises(sc.LiveKeyRefused):
            sc.Stripe(key=FAKE_LIVE_KEY)
        self.assertEqual(sc.Stripe(key=FAKE_LIVE_KEY, allow_live=True).mode, "live")

    def test_flatten(self):
        self.assertEqual(sc.flatten({"metadata": {"a": 1}, "expand": ["x", "y"], "created": {"gte": 5}, "n": None}),
                         [("metadata[a]", "1"), ("expand[0]", "x"), ("expand[1]", "y"), ("created[gte]", "5")])

    def test_webhook_signature(self):
        secret = "whsec_" + "t" * 20
        body = json.dumps({"id": "evt_1", "type": "invoice.paid"}).encode()
        hdr = sc.sign_payload(body, secret)
        self.assertEqual(sc.verify_webhook(body, hdr, secret)["id"], "evt_1")
        for bad_body, bad_hdr, bad_secret in [(body + b" ", hdr, secret), (body, hdr, secret + "x"), (body, "", secret),
                                              (body, "t=1", secret), (body, hdr, "")]:
            with self.assertRaises(sc.SignatureError):
                sc.verify_webhook(bad_body, bad_hdr, bad_secret)
        old = sc.sign_payload(body, secret, timestamp=int(time.time()) - 1000)
        with self.assertRaises(sc.SignatureError):
            sc.verify_webhook(body, old, secret)
        # several v1 signatures (secret rotation): any match is accepted
        rot = sc.sign_payload(body, secret) + ",v1=" + "0" * 64
        self.assertEqual(sc.verify_webhook(body, rot, secret)["type"], "invoice.paid")

    def test_verify_webhook_cli(self):
        secret = "whsec_" + "c" * 20
        body = json.dumps({"id": "evt_9", "type": "checkout.session.completed", "livemode": False})
        root = make_organism({"STRIPE_WEBHOOK_SECRET": secret})
        cp = run(HERE.parent / "stripe_client.py", "verify-webhook", "--header", sc.sign_payload(body.encode(), secret), root=root, stdin=body)
        self.assertEqual(cp.returncode, 0, cp.stderr); self.assertEqual(json.loads(cp.stdout)["id"], "evt_9")
        cp = run(HERE.parent / "stripe_client.py", "verify-webhook", "--header", "t=1,v1=00", root=root, stdin=body)
        self.assertEqual(cp.returncode, 1)

    def test_ledger_dedup(self):
        p = tmpdir("stripe") / "l.jsonl"
        L = sc.EventLedger(p)
        self.assertTrue(L.mark("evt_1")); self.assertFalse(L.mark("evt_1")); self.assertTrue(L.seen("evt_1"))
        self.assertFalse(L.seen("evt_2")); self.assertEqual(len(p.read_text().splitlines()), 1)

    def test_poll_sessions_pagination_and_mark(self):
        pages = {None: ([{"id": "cs_1", "payment_status": "paid"}, {"id": "cs_2", "payment_status": "unpaid"}], True),
                 "cs_2": ([{"id": "cs_3", "payment_status": "paid"}], False)}
        with FakeAPI() as api:
            def sessions(req):
                after = (req["query"].get("starting_after") or [None])[0]
                data, more = pages[after]
                return 200, {"object": "list", "data": data, "has_more": more}
            api.route("GET", "/v1/checkout/sessions", sessions)
            root = make_organism({"STRIPE_SECRET_KEY": FAKE_TEST_KEY, "STRIPE_API_BASE": api.base})
            cp = run(HERE.parent / "stripe_client.py", "poll-sessions", "--mark", root=root)
            self.assertEqual(cp.returncode, 0, cp.stderr)
            self.assertEqual([json.loads(l)["id"] for l in cp.stdout.splitlines()], ["cs_1", "cs_3"])
            cp = run(HERE.parent / "stripe_client.py", "poll-sessions", root=root)
            self.assertEqual(cp.stdout.strip(), "")  # already handled
            self.assertTrue((root / ".organism/run/stripe_sessions_handled.jsonl").is_file())


if __name__ == "__main__":
    unittest.main(verbosity=1)
