#!/usr/bin/env python3
"""Hermetic tests for integrations/cloudflare-tunnel with a stub `cloudflared` on PATH (never a real tunnel)."""
import os, sys, tempfile, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True  # never write __pycache__ into the kit
sys.path.insert(0, str(HERE.parents[1] / "_lib"))
from fakeapi import tmpdir, make_organism, run, last_line  # noqa: E402

S = HERE.parent
STUB = r"""#!/usr/bin/env bash
echo "$*" >> "$STUB_LOG"
state="$STUB_STATE"
case "$*" in
  --version) echo "cloudflared version 2099.1.0 (built test)";;
  "tunnel list --output json") if [[ -f "$state" ]]; then echo '[{"id":"11111111-2222-3333-4444-555555555555","name":"hooks"}]'; else echo '[]'; fi;;
  "tunnel create hooks") touch "$state"; echo "Created tunnel hooks";;
  tunnel\ --config\ *\ ingress\ validate) grep -q 'http_status:404' "$3" && echo OK || { echo "bad config" >&2; exit 1; };;
  "tunnel route dns hooks hooks.example.com") echo "added CNAME";;
  *) echo "unexpected: $*" >&2; exit 9;;
esac
"""


class T(unittest.TestCase):
    def setUp(self):
        self.d = tmpdir("cf")
        (self.d / "bin").mkdir(); (self.d / "cf").mkdir(); (self.d / "cfg").mkdir()
        stub = self.d / "bin" / "cloudflared"; stub.write_text(STUB); stub.chmod(0o755)
        self.env = {"PATH": f"{self.d / 'bin'}:/usr/bin:/bin", "STUB_LOG": str(self.d / "log"),
                    "STUB_STATE": str(self.d / "state"), "CLOUDFLARED_DIR": str(self.d / "cf"),
                    "XDG_CONFIG_HOME": str(self.d / "cfg")}

    def log(self):
        return (self.d / "log").read_text().splitlines() if (self.d / "log").exists() else []

    def test_smoke_skip_without_cloudflared(self):
        py = self.d / "py"; py.mkdir(); (py / "python3").symlink_to(sys.executable)
        cp = run(S / "smoke", root=make_organism(), extra_env={"PATH": str(py)})  # python3 only, no cloudflared
        self.assertEqual((cp.returncode, last_line(cp)), (3, "SMOKE cloudflare-tunnel SKIP cloudflared not installed"))

    def test_dry_run_touches_nothing(self):
        root = make_organism()
        cp = run(S / "tunnel-setup", "hooks", "hooks.example.com", "http://127.0.0.1:8787", root=root, extra_env=self.env)
        self.assertEqual(cp.returncode, 0, cp.stderr); self.assertIn("dry run", cp.stdout)
        self.assertEqual(self.log(), []); self.assertFalse((root / ".organism/cloudflared").exists())

    def test_apply_needs_login(self):
        cp = run(S / "tunnel-setup", "hooks", "hooks.example.com", "http://127.0.0.1:8787", "--apply", root=make_organism(), extra_env=self.env)
        self.assertEqual(cp.returncode, 1); self.assertIn("tunnel login", cp.stderr)

    def test_apply_then_reuse_then_smoke(self):
        (self.d / "cf" / "cert.pem").write_text("stub")
        root = make_organism()
        args = ["hooks", "hooks.example.com", "http://127.0.0.1:8787", "--apply"]
        cp = run(S / "tunnel-setup", *args, root=root, extra_env=self.env)
        self.assertEqual(cp.returncode, 0, cp.stdout + cp.stderr)
        cfg = (root / ".organism/cloudflared/hooks.yml").read_text()
        self.assertIn("tunnel: 11111111-2222-3333-4444-555555555555", cfg); self.assertIn("service: http://127.0.0.1:8787", cfg)
        unit = (self.d / "cfg/systemd/user/cloudflared-hooks.service").read_text()
        self.assertIn("run hooks", unit); self.assertNotIn("{{", unit)
        self.assertIn("tunnel create hooks", self.log()); self.assertIn("tunnel route dns hooks hooks.example.com", self.log())
        self.assertFalse(any("systemctl" in l or l.endswith("run hooks") for l in self.log()))  # never starts it
        cp = run(S / "tunnel-setup", *args, root=root, extra_env=self.env)
        self.assertIn("reusing tunnel hooks", cp.stdout)
        self.assertEqual(sum(1 for l in self.log() if l == "tunnel create hooks"), 1)
        cp = run(S / "smoke", root=root, extra_env=self.env)
        self.assertEqual(cp.returncode, 0, cp.stdout); self.assertIn("2099.1.0; 1 tunnel config(s) valid", last_line(cp))
        (root / ".organism/cloudflared/bad.yml").write_text("tunnel: x\n")
        cp = run(S / "smoke", root=root, extra_env=self.env)
        self.assertEqual(cp.returncode, 1); self.assertIn("bad.yml invalid", last_line(cp))

    def test_bad_input(self):
        cp = run(S / "tunnel-setup", "Bad Name", "x", "nope", root=make_organism(), extra_env=self.env)
        self.assertEqual(cp.returncode, 2)


if __name__ == "__main__":
    unittest.main(verbosity=1)
