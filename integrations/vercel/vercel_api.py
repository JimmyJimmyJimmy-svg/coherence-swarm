"""vercel_api.py — Vercel REST client (python3 stdlib). Auth: VERCEL_TOKEN; team: VERCEL_TEAM_ID (optional; personal
account when unset). Base: VERCEL_API_BASE (default https://api.vercel.com). Never prints the token."""
from __future__ import annotations

import sys
from pathlib import Path

sys.dont_write_bytecode = True  # never write __pycache__ into the kit
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "_lib"))
import integ  # noqa: E402


class Vercel:
    def __init__(self, token: str | None = None, team: str | None = None, base: str | None = None):
        self.token = token if token is not None else integ.env("VERCEL_TOKEN")
        self.team = team if team is not None else (integ.env("VERCEL_TEAM_ID") or integ.env("VERCEL_ORG_ID"))
        self.base = (base or integ.env("VERCEL_API_BASE") or "https://api.vercel.com").rstrip("/")
        if not self.token:
            raise ValueError("VERCEL_TOKEN is not set")

    def call(self, method: str, path: str, params: dict | None = None, body=None) -> integ.Response:
        p = dict(params or {})
        if self.team:
            p["teamId"] = self.team
        return integ.request(method, self.base + path, headers={"Authorization": f"Bearer {self.token}"},
                             params=p, json_body=body, timeout=60)

    def ok_json(self, method: str, path: str, params: dict | None = None, body=None):
        r = self.call(method, path, params, body)
        if not r.ok:
            raise RuntimeError(f"{method} {path.split('?')[0]} " + integ.err_summary(r))
        return r.json() or {}

    def user(self) -> dict:
        return self.ok_json("GET", "/v2/user").get("user", {})

    def projects(self, limit: int = 20) -> list[dict]:
        return self.ok_json("GET", "/v9/projects", {"limit": limit}).get("projects", [])

    def project(self, id_or_name: str) -> dict:
        return self.ok_json("GET", f"/v9/projects/{id_or_name}")

    def ready_production_deployments(self, project_id: str, limit: int = 5) -> list[dict]:
        return self.ok_json("GET", "/v6/deployments", {"projectId": project_id, "target": "production",
                                                       "state": "READY", "limit": limit}).get("deployments", [])

    def envs(self, id_or_name: str) -> list[dict]:
        return self.ok_json("GET", f"/v9/projects/{id_or_name}/env").get("envs", [])

    def deploy_files(self, project_name: str, files: dict[str, str], production: bool = False) -> dict:
        """Create a deployment from inline text files. WRITE: callers must gate this behind an explicit flag."""
        body = {"name": project_name, "project": project_name,
                "files": [{"file": k, "data": v} for k, v in files.items()],
                "projectSettings": {"framework": None, "buildCommand": "", "outputDirectory": "public"}}
        if production:
            body["target"] = "production"
        return self.ok_json("POST", "/v13/deployments", body=body)


PLACEHOLDER = {
    "public/index.html": '<!doctype html><html lang="en"><head><meta charset="utf-8">'
                         '<meta name="robots" content="noindex,nofollow"><title>Coming soon</title></head><body></body></html>\n',
    "public/robots.txt": "User-agent: *\nDisallow: /\n",
}
