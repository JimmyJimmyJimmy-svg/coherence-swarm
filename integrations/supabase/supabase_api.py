"""supabase_api.py — Supabase Management API client (python3 stdlib). Base: SUPABASE_API_BASE (default
https://api.supabase.com). Auth: SUPABASE_ACCESS_TOKEN (a personal access token). Never prints the token."""
from __future__ import annotations

import sys
from pathlib import Path

sys.dont_write_bytecode = True  # never write __pycache__ into the kit
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "_lib"))
import integ  # noqa: E402


class Supabase:
    def __init__(self, token: str | None = None, base: str | None = None):
        self.token = token if token is not None else integ.env("SUPABASE_ACCESS_TOKEN")
        self.base = (base or integ.env("SUPABASE_API_BASE") or "https://api.supabase.com").rstrip("/")
        if not self.token:
            raise ValueError("SUPABASE_ACCESS_TOKEN is not set")

    def _h(self):
        return {"Authorization": f"Bearer {self.token}"}

    def projects(self) -> list[dict]:
        r = integ.request("GET", self.base + "/v1/projects", headers=self._h())
        if not r.ok:
            raise RuntimeError("list projects " + integ.err_summary(r))
        return r.json() or []

    def query(self, ref: str, sql: str) -> list[dict]:
        """Run SQL through the Management API (read-only use here). Returns rows."""
        r = integ.request("POST", f"{self.base}/v1/projects/{ref}/database/query", headers=self._h(),
                          json_body={"query": sql}, timeout=60)
        if not r.ok:
            raise RuntimeError("query " + integ.err_summary(r))
        return r.json() or []


def project_ref(p: dict) -> str:
    return p.get("ref") or p.get("id") or ""
