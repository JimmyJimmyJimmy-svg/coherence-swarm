"""fakeapi.py — tiny local HTTP server for hermetic integration tests (127.0.0.1 only, no outside network).

    with FakeAPI() as api:
        api.route("GET", "/v1/things", lambda req: (200, {"data": []}))
        os.environ["THING_API_BASE"] = api.base
Handlers get a dict {method, path, query, headers, body, json, form} and return (status, body[, headers]).
body may be a dict/list (sent as JSON), str or bytes. Every request is recorded in api.calls.
"""
from __future__ import annotations

import json
import re
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class FakeAPI:
    def __init__(self):
        self.routes: list[tuple[str, re.Pattern, object]] = []
        self.calls: list[dict] = []
        outer = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):  # quiet
                pass

            def _do(self):
                u = urllib.parse.urlsplit(self.path)
                n = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(n) if n else b""
                req = {"method": self.command, "path": u.path, "query": urllib.parse.parse_qs(u.query),
                       "headers": {k.lower(): v for k, v in self.headers.items()}, "body": raw}
                try:
                    req["json"] = json.loads(raw) if raw else None
                except ValueError:
                    req["json"] = None
                req["form"] = urllib.parse.parse_qs(raw.decode(errors="replace")) if raw else {}
                outer.calls.append(req)
                for m, pat, fn in outer.routes:
                    if m == self.command and pat.fullmatch(u.path):
                        res = fn(req)
                        break
                else:
                    res = (404, {"error": {"message": f"no fake route {self.command} {u.path}"}})
                status, body, headers = (res + ({},))[:3] if len(res) == 2 else res
                if isinstance(body, (dict, list)):
                    body = json.dumps(body).encode(); headers = {"Content-Type": "application/json", **headers}
                elif isinstance(body, str):
                    body = body.encode()
                self.send_response(status)
                for k, v in headers.items():
                    self.send_header(k, v)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            do_GET = do_POST = do_DELETE = do_PATCH = do_PUT = _do

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"

    def route(self, method: str, path_regex: str, fn):
        self.routes.append((method.upper(), re.compile(path_regex), fn))

    def __enter__(self):
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *a):
        self.server.shutdown(); self.server.server_close()


# ---- test helpers -------------------------------------------------------------------------------------------
import os as _os
import subprocess as _sp
import tempfile as _tf
from pathlib import Path as _P

SCRUB_PREFIXES = ("STRIPE_", "SUPABASE_", "VERCEL_", "TELEGRAM_", "RESEND_", "NAMECHEAP_", "GOOGLE_", "GITHUB_",
                  "CLOUDFLARE_", "ORGANISM_", "GSC_")


import atexit as _ax
import shutil as _sh
_TMP: list = []


def tmpdir(tag: str = "t") -> _P:
    """A temp dir under /tmp/seedling-B-<tag>-*, removed when the test process exits."""
    d = _P(_tf.mkdtemp(prefix=f"seedling-B-{tag}-")); _TMP.append(d); return d


_ax.register(lambda: [_sh.rmtree(d, ignore_errors=True) for d in _TMP])


def make_organism(env_lines: dict | None = None) -> _P:
    """A throwaway organism dir with .organism/organism.json and a .env holding env_lines (fake values only)."""
    d = tmpdir("org")
    (d / ".organism").mkdir()
    (d / ".organism" / "organism.json").write_text('{"name":"test","schema":1}')
    (d / ".env").write_text("".join(f"{k}={v}\n" for k, v in (env_lines or {}).items()))
    return d


def run(script, *args, root: _P, extra_env: dict | None = None, stdin: str | None = None, timeout: float = 30):
    """Run a kit script with a clean env pointed at root. Returns CompletedProcess (text)."""
    env = {k: v for k, v in _os.environ.items() if not k.startswith(SCRUB_PREFIXES)}
    env["ORGANISM_ROOT"] = str(root)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env.update(extra_env or {})
    return _sp.run([str(script), *map(str, args)], capture_output=True, text=True, env=env, input=stdin,
                   timeout=timeout, cwd=str(root))


def last_line(cp) -> str:
    lines = [l for l in cp.stdout.splitlines() if l.strip()]
    return lines[-1] if lines else ""
