#!/usr/bin/env python3
"""stripe_client.py — minimal Stripe client for an organism (python3 stdlib, no SDK).

Library:
    from stripe_client import Stripe, verify_webhook, EventLedger
CLI (reads STRIPE_SECRET_KEY / STRIPE_WEBHOOK_SECRET from the organism .env):
    stripe_client.py get /v1/customers limit=3          read-only GET, prints JSON
    stripe_client.py verify-webhook --header "$SIG" < body.json
                                                         checks a webhook signature; prints id + type; exit 0 ok, 1 bad
    stripe_client.py poll-sessions [--since-hours 24] [--mark]
                                                         paid Checkout Sessions not yet handled (no-webhook pattern)
Live keys (sk_live_ / rk_live_) are refused unless --allow-live is given. STRIPE_API_BASE points at stripe-mock or a
fake server for tests (default https://api.stripe.com).
"""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import hmac
import json
import os
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True  # never write __pycache__ into the kit
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "_lib"))
import integ  # noqa: E402

DEFAULT_TOLERANCE = 300  # seconds; Stripe's own libraries use the same default


class LiveKeyRefused(Exception):
    pass


def is_live_key(key: str) -> bool:
    return key.startswith(("sk_live_", "rk_live_"))


def flatten(params: dict, prefix: str = "") -> list[tuple[str, str]]:
    """Stripe form encoding: {"metadata": {"a": 1}} -> metadata[a]=1; lists -> key[0]=..."""
    out: list[tuple[str, str]] = []
    for k, v in params.items():
        key = f"{prefix}[{k}]" if prefix else str(k)
        if isinstance(v, dict):
            out += flatten(v, key)
        elif isinstance(v, (list, tuple)):
            for i, item in enumerate(v):
                out += flatten(item, f"{key}[{i}]") if isinstance(item, dict) else [(f"{key}[{i}]", str(item))]
        elif isinstance(v, bool):
            out.append((key, "true" if v else "false"))
        elif v is not None:
            out.append((key, str(v)))
    return out


class Stripe:
    def __init__(self, key: str | None = None, base: str | None = None, allow_live: bool = False,
                 api_version: str | None = None):
        self.key = key if key is not None else integ.env("STRIPE_SECRET_KEY")
        self.base = (base or integ.env("STRIPE_API_BASE") or "https://api.stripe.com").rstrip("/")
        self.api_version = api_version or integ.env("STRIPE_API_VERSION")
        if not self.key:
            raise ValueError("STRIPE_SECRET_KEY is not set")
        if is_live_key(self.key) and not allow_live:
            raise LiveKeyRefused("live Stripe key refused (pass --allow-live / allow_live=True to use it)")

    @property
    def mode(self) -> str:
        return "live" if is_live_key(self.key) else "test"

    def _h(self, idempotency_key: str | None = None) -> dict:
        h = {"Authorization": f"Bearer {self.key}"}
        if self.api_version:
            h["Stripe-Version"] = self.api_version
        if idempotency_key:
            h["Idempotency-Key"] = idempotency_key
        return h

    def get(self, path: str, params: dict | None = None) -> integ.Response:
        return integ.request("GET", self.base + path, headers=self._h(), params=flatten(params or {}))

    def post(self, path: str, params: dict | None = None, idempotency_key: str | None = None) -> integ.Response:
        return integ.request("POST", self.base + path, headers=self._h(idempotency_key), form=flatten(params or {}))

    def delete(self, path: str) -> integ.Response:
        return integ.request("DELETE", self.base + path, headers=self._h())

    def list_all(self, path: str, params: dict | None = None, max_pages: int = 20):
        """Yield every object of a list endpoint, following starting_after pagination."""
        p = dict(params or {}); p.setdefault("limit", 100)
        for _ in range(max_pages):
            r = self.get(path, p)
            if not r.ok:
                raise RuntimeError(integ.err_summary(r))
            j = r.json() or {}
            data = j.get("data", [])
            yield from data
            if not j.get("has_more") or not data:
                return
            p["starting_after"] = data[-1]["id"]


class SignatureError(Exception):
    pass


def sign_payload(payload: bytes, secret: str, timestamp: int | None = None) -> str:
    """Build a Stripe-Signature header value (used by tests and by local replays)."""
    t = int(timestamp if timestamp is not None else time.time())
    sig = hmac.new(secret.encode(), f"{t}.".encode() + payload, hashlib.sha256).hexdigest()
    return f"t={t},v1={sig}"


def verify_webhook(payload: bytes, header: str, secret: str, tolerance: int = DEFAULT_TOLERANCE,
                   now: float | None = None) -> dict:
    """Verify a Stripe-Signature header against the RAW request body. Returns the parsed event or raises."""
    if not secret:
        raise SignatureError("webhook secret is empty")  # fail closed, never skip verification
    if not header:
        raise SignatureError("no signature header")
    parts = [p.split("=", 1) for p in header.split(",") if "=" in p]
    ts = [v for k, v in parts if k.strip() == "t"]
    sigs = [v for k, v in parts if k.strip() == "v1"]
    if not ts or not sigs:
        raise SignatureError("malformed signature header")
    try:
        t = int(ts[0])
    except ValueError:
        raise SignatureError("bad timestamp") from None
    expected = hmac.new(secret.encode(), f"{t}.".encode() + payload, hashlib.sha256).hexdigest()
    if not any(hmac.compare_digest(expected, s.strip()) for s in sigs):
        raise SignatureError("signature mismatch")
    if tolerance and abs((now if now is not None else time.time()) - t) > tolerance:
        raise SignatureError("timestamp outside tolerance")
    try:
        return json.loads(payload)
    except ValueError:
        raise SignatureError("body is not JSON") from None


class EventLedger:
    """Append-only set of handled ids (webhook event ids, session ids). Makes handlers idempotent on replays."""

    def __init__(self, path: Path):
        self.path = Path(path); self.path.parent.mkdir(parents=True, exist_ok=True); self.path.touch(exist_ok=True)

    def seen(self, ident: str) -> bool:
        with open(self.path) as f:
            return any(json.loads(l).get("id") == ident for l in f if l.strip())

    def mark(self, ident: str, **extra) -> bool:
        """Record ident; returns False if it was already recorded (duplicate delivery)."""
        with open(self.path, "a+") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            f.seek(0)
            if any(json.loads(l).get("id") == ident for l in f if l.strip()):
                return False
            f.write(json.dumps({"id": ident, "at": integ.oc.utc_now() if integ.oc else int(time.time()), **extra}) + "\n")
            return True


def _cli() -> int:
    integ.setup()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--allow-live", action="store_true", help="permit sk_live_/rk_live_ keys")
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("get", help="read-only GET"); g.add_argument("path"); g.add_argument("params", nargs="*")
    v = sub.add_parser("verify-webhook", help="verify a signature; body on stdin")
    v.add_argument("--header", required=True); v.add_argument("--secret-env", default="STRIPE_WEBHOOK_SECRET")
    v.add_argument("--tolerance", type=int, default=DEFAULT_TOLERANCE)
    p = sub.add_parser("poll-sessions", help="paid Checkout Sessions not yet handled")
    p.add_argument("--since-hours", type=float, default=24); p.add_argument("--mark", action="store_true")
    p.add_argument("--ledger", default=None, help="default: .organism/run/stripe_sessions_handled.jsonl")
    a = ap.parse_args()

    if a.cmd == "verify-webhook":
        try:
            ev = verify_webhook(sys.stdin.buffer.read(), a.header, integ.env(a.secret_env), a.tolerance)
        except SignatureError as e:
            print(f"invalid: {e}", file=sys.stderr); return 1
        print(json.dumps({"id": ev.get("id"), "type": ev.get("type"), "livemode": ev.get("livemode")}))
        return 0
    try:
        s = Stripe(allow_live=a.allow_live)
    except (ValueError, LiveKeyRefused) as e:
        print(f"stripe: {e}", file=sys.stderr); return 2
    if a.cmd == "get":
        r = s.get(a.path, dict(x.split("=", 1) for x in a.params))
        print(json.dumps(r.json(), indent=1) if r.ok else integ.err_summary(r))
        return 0 if r.ok else 1
    ledger = EventLedger(Path(a.ledger) if a.ledger else integ.organism_dir("run") / "stripe_sessions_handled.jsonl")
    since = int(time.time() - a.since_hours * 3600)
    n = 0
    for cs in s.list_all("/v1/checkout/sessions", {"status": "complete", "created": {"gte": since}}):
        if cs.get("payment_status") != "paid" or ledger.seen(cs["id"]):
            continue
        print(json.dumps({k: cs.get(k) for k in ("id", "amount_total", "currency", "customer", "metadata",
                                                 "payment_link", "created")}))
        n += 1
        if a.mark:
            ledger.mark(cs["id"])
    print(f"{n} new paid session(s)", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(_cli())
