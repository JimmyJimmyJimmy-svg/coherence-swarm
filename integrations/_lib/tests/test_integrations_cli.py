#!/usr/bin/env python3
"""Hermetic tests for core/integrations-cli/{env_example,smoke} and every integration's smoke contract."""
import os, re, subprocess, sys, tempfile, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
KIT = HERE.parents[2]
sys.dont_write_bytecode = True  # never write __pycache__ into the kit
sys.path.insert(0, str(HERE.parent))
from fakeapi import tmpdir, make_organism, run  # noqa: E402

CLI = KIT / "core" / "integrations-cli"
INTEG = KIT / "integrations"
NAMES = sorted(p.parent.name for p in INTEG.glob("*/smoke") if not p.parent.name.startswith("_"))


class T(unittest.TestCase):
    def py_only_path(self):
        d = tmpdir("cli"); (d / "python3").symlink_to(sys.executable)
        return str(d)

    def test_every_integration_has_contract_files(self):
        self.assertGreaterEqual(len(NAMES), 4)
        for n in NAMES:
            for f in ("README.md", "SETUP.md", "env.example", "smoke"):
                self.assertTrue((INTEG / n / f).is_file(), f"{n}/{f} missing")
            self.assertTrue(os.access(INTEG / n / "smoke", os.X_OK), f"{n}/smoke not executable")
            self.assertTrue(list((INTEG / n / "tests").glob("test_*")), f"{n} has no tests")
            for line in (INTEG / n / "env.example").read_text().splitlines():
                self.assertTrue(line.startswith("#") or re.fullmatch(r"[A-Z][A-Z0-9_]*=", line), f"{n}: {line!r}")

    def test_env_example_one_source_no_values(self):
        cp = subprocess.run([str(CLI / "env_example")], capture_output=True, text=True)
        self.assertEqual(cp.returncode, 0, cp.stderr)
        keys = [l.split("=")[0] for l in cp.stdout.splitlines() if re.match(r"^[A-Z][A-Z0-9_]*=", l)]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertTrue(all(l.endswith("=") for l in cp.stdout.splitlines() if re.match(r"^[A-Z][A-Z0-9_]*=", l)))
        for k in ("ORGANISM_PIPE_OVERRIDE", "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY", "OPEN_PIPE_ENDPOINT",
                  "STRIPE_SECRET_KEY", "SUPABASE_ACCESS_TOKEN", "VERCEL_TOKEN", "TELEGRAM_BOT_TOKEN"):
            self.assertIn(k, keys)
        chk = subprocess.run([str(CLI / "env_example"), "--check"], capture_output=True, text=True)
        self.assertEqual(chk.returncode, 0, "kit env.example is stale: run `organism env-example --write`")

    def test_smoke_all_skips_cleanly_without_keys(self):
        cp = run(CLI / "smoke", "all", root=make_organism(), extra_env={"PATH": self.py_only_path()})
        self.assertEqual(cp.returncode, 0, cp.stdout + cp.stderr)
        rows = [l.split()[:2] for l in cp.stdout.splitlines()[1:]]
        self.assertEqual(sorted(r[0] for r in rows), NAMES)
        self.assertTrue(all(r[1] == "SKIP" for r in rows), cp.stdout)

    def test_smoke_fail_propagates_and_unknown(self):
        root = make_organism({"STRIPE_SECRET_KEY": "sk_live_" + "q" * 20, "STRIPE_API_BASE": "http://127.0.0.1:9"})
        cp = run(CLI / "smoke", "stripe", "--json", root=root)
        self.assertEqual(cp.returncode, 1); self.assertIn('"result": "FAIL"', cp.stdout)
        self.assertEqual(run(CLI / "smoke", "nope", root=root).returncode, 2)
        self.assertEqual(run(CLI / "smoke", "--list", root=root).stdout.split(), NAMES)

    def test_smokes_read_env_from_organism_not_cwd_parent(self):
        # outside any organism with no keys: every smoke SKIPs instead of crashing
        d = tmpdir("cli")
        env = {k: v for k, v in os.environ.items() if not k.endswith(("_KEY", "_TOKEN", "_SECRET")) and not k.startswith("ORGANISM_")}
        env["PATH"] = self.py_only_path()
        env["HOME"] = str(d)
        for n in NAMES:
            cp = subprocess.run([str(INTEG / n / "smoke")], capture_output=True, text=True, cwd=d, env=env)
            self.assertEqual(cp.returncode, 3, f"{n}: {cp.stdout}{cp.stderr}")
            self.assertTrue(cp.stdout.strip().splitlines()[-1].startswith(f"SMOKE {n} SKIP"))


if __name__ == "__main__":
    unittest.main(verbosity=1)
