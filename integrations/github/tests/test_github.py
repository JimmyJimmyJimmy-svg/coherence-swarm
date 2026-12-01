#!/usr/bin/env python3
"""Hermetic tests for integrations/github (fake API on 127.0.0.1)."""
import sys, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True  # never write __pycache__ into the kit
sys.path.insert(0, str(HERE.parents[1] / "_lib"))
from fakeapi import FakeAPI, make_organism, run, last_line  # noqa: E402

S = HERE.parent / "smoke"


class T(unittest.TestCase):
    def test_smoke(self):
        self.assertEqual(run(S, root=make_organism()).returncode, 3)
        fg, classic = "github_pat_" + "a" * 30, "ghp_" + "b" * 30
        with FakeAPI() as api:
            def user(r):
                a = r["headers"].get("authorization", "")
                if a == f"Bearer {fg}":
                    return 200, {"login": "demo"}
                if a == f"Bearer {classic}":
                    return 200, {"login": "demo"}, {"X-OAuth-Scopes": "repo, read:org"}
                return 401, {"message": "Bad credentials"}
            api.route("GET", "/user", user)
            cp = run(S, root=make_organism({"GITHUB_TOKEN": fg, "GITHUB_API_BASE": api.base}))
            self.assertEqual(cp.returncode, 0); self.assertIn("fine-grained", last_line(cp))
            cp = run(S, root=make_organism({"GITHUB_TOKEN": classic, "GITHUB_API_BASE": api.base}))
            self.assertEqual(cp.returncode, 0); self.assertIn("broad", last_line(cp))
            cp = run(S, root=make_organism({"GITHUB_TOKEN": "nope", "GITHUB_API_BASE": api.base}))
            self.assertEqual(cp.returncode, 1); self.assertIn("Bad credentials", last_line(cp))
            self.assertNotIn(fg, cp.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=1)
