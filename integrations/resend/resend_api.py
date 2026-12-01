"""resend_api.py — Resend email client (python3 stdlib). Auth: RESEND_API_KEY. Base: RESEND_API_BASE
(default https://api.resend.com)."""
from __future__ import annotations

import sys
from pathlib import Path

sys.dont_write_bytecode = True  # never write __pycache__ into the kit
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "_lib"))
import integ  # noqa: E402


class Resend:
    def __init__(self, key: str | None = None, base: str | None = None):
        self.key = key if key is not None else integ.env("RESEND_API_KEY")
        self.base = (base or integ.env("RESEND_API_BASE") or "https://api.resend.com").rstrip("/")
        if not self.key:
            raise ValueError("RESEND_API_KEY is not set")

    def _h(self, extra=None):
        return {"Authorization": f"Bearer {self.key}", **(extra or {})}

    def domains(self) -> integ.Response:
        return integ.request("GET", self.base + "/domains", headers=self._h())

    def send(self, sender: str, to: list[str], subject: str, text: str, idempotency_key: str | None = None) -> dict:
        """WRITE: sends a real email. Callers gate this behind an explicit flag."""
        if any(c in subject for c in "\r\n"):
            raise ValueError("subject must be one line")
        h = {"Idempotency-Key": idempotency_key[:256]} if idempotency_key else {}
        r = integ.request("POST", self.base + "/emails", headers=self._h(h),
                          json_body={"from": sender, "to": to, "subject": subject, "text": text})
        if not r.ok:
            raise RuntimeError("send " + integ.err_summary(r))
        return r.json() or {}


def is_send_only_key(r: integ.Response) -> bool:
    j = r.json()
    return r.status == 401 and isinstance(j, dict) and j.get("name") == "restricted_api_key"
