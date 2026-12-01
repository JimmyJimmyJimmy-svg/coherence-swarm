#!/usr/bin/env python3
"""Hermetic tests for integrations/google: a throwaway RSA key made with openssl, a fake token endpoint that checks
the JWT signature with openssl, and a fake Search Console API (127.0.0.1 only)."""
import base64, json, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
from urllib.parse import parse_qs

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True  # never write __pycache__ into the kit
sys.path.insert(0, str(HERE.parents[1] / "_lib"))
from fakeapi import tmpdir, FakeAPI, make_organism, run, last_line  # noqa: E402

S = HERE.parent


def unb64(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


@unittest.skipUnless(shutil.which("openssl"), "openssl not installed")
class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = tmpdir("google")
        subprocess.run(["openssl", "genpkey", "-algorithm", "RSA", "-pkeyopt", "rsa_keygen_bits:2048",
                        "-out", str(cls.d / "k.pem")], check=True, capture_output=True)
        subprocess.run(["openssl", "pkey", "-in", str(cls.d / "k.pem"), "-pubout", "-out", str(cls.d / "pub.pem")],
                       check=True, capture_output=True)
        cls.sa = cls.d / "sa.json"
        cls.sa.write_text(json.dumps({"type": "service_account", "client_email": "bot@demo-project.iam.example.test",
                                      "private_key": (cls.d / "k.pem").read_text()}))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.d, ignore_errors=True)

    def fake(self, api):
        def token(r):
            jwt = parse_qs(r["body"].decode())["assertion"][0]
            h, c, s = jwt.split(".")
            (self.d / "msg").write_bytes(f"{h}.{c}".encode()); (self.d / "sig").write_bytes(unb64(s))
            ok = subprocess.run(["openssl", "dgst", "-sha256", "-verify", str(self.d / "pub.pem"), "-signature",
                                 str(self.d / "sig"), str(self.d / "msg")], capture_output=True).returncode == 0
            claims = json.loads(unb64(c))
            if not ok or claims["scope"] != "https://www.googleapis.com/auth/webmasters.readonly":
                return 400, {"error": "invalid_grant", "error_description": "bad signature"}
            return 200, {"access_token": "ya29.fake", "expires_in": 3600}
        api.route("POST", "/token", token)
        api.route("GET", "/webmasters/v3/sites", lambda r: (200, {"siteEntry": [{"siteUrl": "https://example.com/"}]})
                  if r["headers"].get("authorization") == "Bearer ya29.fake" else (401, {"error": {"message": "no"}}))

    def org(self, api, **kw):
        return make_organism({"GOOGLE_APPLICATION_CREDENTIALS": str(self.sa), "GOOGLE_TOKEN_URI": api.base + "/token",
                              "GOOGLE_API_BASE": api.base, **kw})

    def test_smoke(self):
        self.assertEqual(last_line(run(S / "smoke", root=make_organism())), "SMOKE google SKIP missing GOOGLE_APPLICATION_CREDENTIALS")
        with FakeAPI() as api:
            self.fake(api)
            cp = run(S / "smoke", root=self.org(api))
            self.assertEqual(cp.returncode, 0, cp.stdout + cp.stderr); self.assertIn("1 Search Console site", last_line(cp))
            self.assertNotIn("ya29.fake", cp.stdout)
            cp = run(S / "smoke", root=self.org(api, GOOGLE_APPLICATION_CREDENTIALS=str(self.d / "missing.json")))
            self.assertEqual(cp.returncode, 1)

    def test_token_cli_and_no_key_left_behind(self):
        with FakeAPI() as api:
            self.fake(api)
            before = set(Path(tempfile.gettempdir()).glob("seedling-google-*"))
            cp = run(S / "token", "webmasters.readonly", root=self.org(api))
            self.assertEqual((cp.returncode, cp.stdout.strip()), (0, "ya29.fake"))
            after = set(Path(tempfile.gettempdir()).glob("seedling-google-*"))
            self.assertEqual(after - before, set())
            cp = run(S / "token", "analytics.readonly", root=self.org(api))  # fake rejects other scopes
            self.assertEqual(cp.returncode, 1); self.assertIn("token exchange", cp.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=1)
