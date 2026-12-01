"""google_auth.py — mint a Google OAuth access token from a service-account JSON key (python3 stdlib + openssl CLI).

Signs an RS256 JWT with `openssl dgst -sha256 -sign` (no google-auth library needed) and exchanges it at the key's
token_uri. The private key is written only to a 0600 temp file that is deleted right after signing. The token is
returned to the caller, never logged. GOOGLE_TOKEN_URI overrides the token endpoint (tests)."""
from __future__ import annotations

import base64, json, os, shutil, subprocess, sys, tempfile, time
from pathlib import Path

sys.dont_write_bytecode = True  # never write __pycache__ into the kit
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "_lib"))
import integ  # noqa: E402

SHORT = {"webmasters.readonly", "webmasters", "analytics.readonly", "analytics.edit", "tagmanager.readonly",
         "cloud-platform", "drive.readonly", "spreadsheets.readonly"}


class GoogleAuthError(Exception):
    pass


def b64url(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def scope_url(s: str) -> str:
    return s if s.startswith("https://") else f"https://www.googleapis.com/auth/{s}"


def access_token(key_path: str, scopes: list[str], subject: str | None = None) -> str:
    if not shutil.which("openssl"):
        raise GoogleAuthError("openssl is not installed")
    try:
        sa = json.loads(Path(key_path).read_text())
        email, pem = sa["client_email"], sa["private_key"]
    except (OSError, ValueError, KeyError):
        raise GoogleAuthError("service-account key file unreadable or missing client_email/private_key") from None
    token_uri = integ.env("GOOGLE_TOKEN_URI") or sa.get("token_uri") or "https://oauth2.googleapis.com/token"
    now = int(time.time())
    claims = {"iss": email, "scope": " ".join(scope_url(s) for s in scopes), "aud": token_uri, "iat": now, "exp": now + 3600}
    if subject:
        claims["sub"] = subject  # domain-wide delegation only
    signing_input = b64url(b'{"alg":"RS256","typ":"JWT"}') + "." + b64url(json.dumps(claims).encode())
    d = tempfile.mkdtemp(prefix="seedling-google-")
    try:
        kf = os.path.join(d, "k.pem")
        fd = os.open(kf, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(pem)
        cp = subprocess.run(["openssl", "dgst", "-sha256", "-sign", kf], input=signing_input.encode(),
                            capture_output=True, timeout=30)
    finally:
        shutil.rmtree(d, ignore_errors=True)
    if cp.returncode != 0:
        raise GoogleAuthError("openssl could not sign with the key")
    jwt = signing_input + "." + b64url(cp.stdout)
    r = integ.request("POST", token_uri, form={"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": jwt})
    j = r.json() or {}
    if not r.ok or "access_token" not in j:
        raise GoogleAuthError("token exchange " + integ.err_summary(r))
    return j["access_token"]
