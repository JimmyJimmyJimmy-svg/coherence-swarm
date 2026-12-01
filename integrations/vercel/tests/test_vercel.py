#!/usr/bin/env python3
"""Hermetic tests for integrations/vercel (fake REST API on 127.0.0.1)."""
import json, sys, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True  # never write __pycache__ into the kit
sys.path.insert(0, str(HERE.parent)); sys.path.insert(0, str(HERE.parents[1] / "_lib"))
from fakeapi import FakeAPI, make_organism, run, last_line  # noqa: E402

S = HERE.parent
TOK = "vtok_" + "z" * 20


def fake(api, prod_held=True, envs=None):
    st = {"deploys": []}
    def a(r):
        return r["headers"].get("authorization") == f"Bearer {TOK}"
    def wrap(fn):
        return lambda r: fn(r) if a(r) else (403, {"error": {"code": "forbidden", "message": "Not authorized"}})
    api.route("GET", "/v2/user", wrap(lambda r: (200, {"user": {"username": "demo"}})))
    api.route("GET", "/v9/projects", wrap(lambda r: (200, {"projects": [{"id": "prj_1", "name": "site-a"}]})))
    api.route("GET", "/v9/projects/site-a", wrap(lambda r: (200, {"id": "prj_1", "name": "site-a"})))
    api.route("GET", "/v9/projects/site-a/env", wrap(lambda r: (200, {"envs": envs or []})))
    api.route("GET", "/v6/deployments", wrap(lambda r: (200, {"deployments": [{"uid": "d1"}] if prod_held else []})))
    def dep(r):
        st["deploys"].append(r["json"])
        return 200, {"id": "dpl_1", "target": r["json"].get("target")}
    api.route("POST", "/v13/deployments", wrap(dep))
    return st


class T(unittest.TestCase):
    def env(self, api, **kw):
        return make_organism({"VERCEL_TOKEN": TOK, "VERCEL_API_BASE": api.base, **kw})

    def test_skip(self):
        cp = run(S / "smoke", root=make_organism())
        self.assertEqual((cp.returncode, last_line(cp)), (3, "SMOKE vercel SKIP missing VERCEL_TOKEN"))

    def test_smoke_readonly_and_team_param(self):
        with FakeAPI() as api:
            st = fake(api)
            cp = run(S / "smoke", root=self.env(api, VERCEL_TEAM_ID="team_x"))
            self.assertEqual(cp.returncode, 0, cp.stdout + cp.stderr); self.assertIn("1 project(s)", last_line(cp))
            self.assertTrue(all(c["query"].get("teamId") == ["team_x"] for c in api.calls))
            self.assertEqual(st["deploys"], [])
            self.assertNotIn(TOK, cp.stdout + cp.stderr)

    def test_smoke_bad_token(self):
        with FakeAPI() as api:
            fake(api)
            cp = run(S / "smoke", root=make_organism({"VERCEL_TOKEN": "nope", "VERCEL_API_BASE": api.base}))
            self.assertEqual(cp.returncode, 1); self.assertIn("http 403", last_line(cp))

    def test_smoke_deploy_preview_only_when_held(self):
        with FakeAPI() as api:
            st = fake(api, prod_held=False)
            cp = run(S / "smoke", "--deploy", root=self.env(api, VERCEL_SMOKE_PROJECT="site-a"))
            self.assertEqual(cp.returncode, 1); self.assertIn("deploy-guard --hold", last_line(cp)); self.assertEqual(st["deploys"], [])
        with FakeAPI() as api:
            st = fake(api, prod_held=True)
            cp = run(S / "smoke", "--deploy", root=self.env(api, VERCEL_SMOKE_PROJECT="site-a"))
            self.assertEqual(cp.returncode, 0, cp.stdout); self.assertNotIn("target", st["deploys"][0])

    def test_deploy_guard(self):
        with FakeAPI() as api:
            fake(api, prod_held=True)
            self.assertEqual(run(S / "deploy-guard", "--check", "site-a", root=self.env(api)).returncode, 0)
        with FakeAPI() as api:
            st = fake(api, prod_held=False)
            cp = run(S / "deploy-guard", "--check", "site-a", root=self.env(api))
            self.assertEqual(cp.returncode, 3); self.assertIn("GUARD STOP", cp.stdout); self.assertEqual(st["deploys"], [])
            cp = run(S / "deploy-guard", "--hold", "site-a", root=self.env(api))
            self.assertEqual(cp.returncode, 0, cp.stdout); self.assertEqual(st["deploys"][0]["target"], "production")
            files = {f["file"]: f["data"] for f in st["deploys"][0]["files"]}
            self.assertIn("noindex", files["public/index.html"])
        self.assertEqual(run(S / "deploy-guard", root=make_organism()).returncode, 2)

    def test_env_audit(self):
        envs = [{"key": "STRIPE_SECRET_KEY", "type": "plain", "target": ["production"]},
                {"key": "NEXT_PUBLIC_API_TOKEN", "type": "encrypted", "target": ["production"]},
                {"key": "NEXT_PUBLIC_SUPABASE_ANON_KEY", "type": "plain", "target": ["production"]},
                {"key": "SUPABASE_SERVICE_ROLE_KEY", "type": "sensitive", "target": ["production"]},
                {"key": "SITE_URL", "type": "plain", "target": ["production"]}]
        with FakeAPI() as api:
            fake(api, envs=envs)
            cp = run(S / "env-audit", "site-a", "--json", root=self.env(api))
            self.assertEqual(cp.returncode, 1)
            flags = {(f["flag"], f["key"]) for f in json.loads(cp.stdout)["findings"]}
            self.assertEqual(flags, {("PLAIN", "STRIPE_SECRET_KEY"), ("PUBLIC", "NEXT_PUBLIC_API_TOKEN")})
            cp = run(S / "env-audit", "site-a", "--json", root=self.env(api, VERCEL_ENV_BLOCKLIST="SERVICE_ROLE"))
            self.assertIn(("BLOCKED", "SUPABASE_SERVICE_ROLE_KEY"), {(f["flag"], f["key"]) for f in json.loads(cp.stdout)["findings"]})
        with FakeAPI() as api:
            fake(api, envs=[envs[-1]])
            self.assertEqual(run(S / "env-audit", "site-a", root=self.env(api)).returncode, 0)


if __name__ == "__main__":
    unittest.main(verbosity=1)
