#!/usr/bin/env python3
"""Hermetic tests for integrations/supabase (fake Management API on 127.0.0.1)."""
import json, sys, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True  # never write __pycache__ into the kit
sys.path.insert(0, str(HERE.parent)); sys.path.insert(0, str(HERE.parents[1] / "_lib"))
from fakeapi import FakeAPI, make_organism, run, last_line  # noqa: E402

SMOKE, RLS, NEWMIG = HERE.parent / "smoke", HERE.parent / "rls-check", HERE.parent / "new-migration"
TOK = "sbp_" + "f" * 30


def fake(api, exposed=None, definer=None):
    projects = [{"id": "aaaa", "ref": "aaaa", "name": "demo-app", "status": "ACTIVE_HEALTHY"},
                {"id": "bbbb", "ref": "bbbb", "name": "paused-app", "status": "INACTIVE"}]
    def auth(req):
        return req["headers"].get("authorization") == f"Bearer {TOK}"
    api.route("GET", "/v1/projects", lambda r: (200, projects) if auth(r) else (401, {"message": "Unauthorized"}))
    def q(req):
        assert req["path"] == "/v1/projects/aaaa/database/query", "paused project must not be queried"
        sql = req["json"]["query"]
        rows = exposed if "relrowsecurity" in sql else definer
        return 201, [{"name": n} for n in (rows or [])]
    api.route("POST", r"/v1/projects/\w+/database/query", q)
    api.route("GET", "/auth/v1/health", lambda r: (200, {"name": "GoTrue"}) if r["headers"].get("apikey") == "pub" else (401, {"message": "no key"}))


class T(unittest.TestCase):
    def test_skip(self):
        cp = run(SMOKE, root=make_organism())
        self.assertEqual((cp.returncode, last_line(cp)), (3, "SMOKE supabase SKIP missing SUPABASE_ACCESS_TOKEN"))

    def test_smoke_pass_and_ping(self):
        with FakeAPI() as api:
            fake(api)
            cp = run(SMOKE, root=make_organism({"SUPABASE_ACCESS_TOKEN": TOK, "SUPABASE_API_BASE": api.base}))
            self.assertEqual(cp.returncode, 0, cp.stdout + cp.stderr); self.assertIn("2 project(s), 1 healthy", last_line(cp))
            cp = run(SMOKE, root=make_organism({"SUPABASE_ACCESS_TOKEN": TOK, "SUPABASE_API_BASE": api.base,
                                                "SUPABASE_URL": api.base, "SUPABASE_ANON_KEY": "pub"}))
            self.assertIn("reachable with public key", last_line(cp))
            cp = run(SMOKE, root=make_organism({"SUPABASE_ACCESS_TOKEN": TOK, "SUPABASE_API_BASE": api.base,
                                                "SUPABASE_URL": api.base, "SUPABASE_ANON_KEY": "wrong"}))
            self.assertEqual(cp.returncode, 1)

    def test_smoke_fail_bad_token(self):
        with FakeAPI() as api:
            fake(api)
            cp = run(SMOKE, root=make_organism({"SUPABASE_ACCESS_TOKEN": "sbp_bad", "SUPABASE_API_BASE": api.base}))
            self.assertEqual(cp.returncode, 1); self.assertIn("http 401", last_line(cp))

    def test_rls_check_clean(self):
        with FakeAPI() as api:
            fake(api)
            cp = run(RLS, "--json", root=make_organism({"SUPABASE_ACCESS_TOKEN": TOK, "SUPABASE_API_BASE": api.base}))
            self.assertEqual(cp.returncode, 0, cp.stderr)
            self.assertEqual(json.loads(cp.stdout)["exposed"], {})

    def test_rls_check_exposed_and_strict(self):
        with FakeAPI() as api:
            fake(api, exposed=["orders"], definer=["do_admin"])
            root = make_organism({"SUPABASE_ACCESS_TOKEN": TOK, "SUPABASE_API_BASE": api.base})
            cp = run(RLS, root=root)
            self.assertEqual(cp.returncode, 1)
            self.assertIn("EXPOSED demo-app (aaaa): orders", cp.stdout); self.assertIn("WARN", cp.stdout)
        with FakeAPI() as api:
            fake(api, definer=["do_admin"])
            root = make_organism({"SUPABASE_ACCESS_TOKEN": TOK, "SUPABASE_API_BASE": api.base})
            self.assertEqual(run(RLS, root=root).returncode, 0)
            self.assertEqual(run(RLS, "--strict", root=root).returncode, 1)

    def test_new_migration(self):
        root = make_organism()
        sql = run(NEWMIG, "notes", root=root).stdout
        for must in ["create table if not exists public.notes", "alter table public.notes enable row level security",
                     "revoke all on public.notes from anon", "set local role anon",
                     "exception when insufficient_privilege then null", "Zero policies on purpose"]:
            self.assertIn(must, sql)
        self.assertNotIn("{{", sql); self.assertNotIn("grant select on public.notes to anon", sql)
        sql = run(NEWMIG, "notes", "--scope-column", "member_id", "--claim", "member_id", "--authenticated-read", root=root).stdout
        self.assertIn("member_id uuid not null", sql); self.assertIn("auth.jwt() ->> 'member_id'", sql)
        self.assertEqual(run(NEWMIG, "bad;drop", root=root).returncode, 2)
        self.assertEqual(run(NEWMIG, "notes", "--authenticated-read", root=root).returncode, 2)


if __name__ == "__main__":
    unittest.main(verbosity=1)
