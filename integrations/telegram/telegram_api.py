"""telegram_api.py — Telegram Bot API client + per-member chat routing (python3 stdlib).
Auth: TELEGRAM_BOT_TOKEN. Default chat: TELEGRAM_CHAT_ID. Base: TELEGRAM_API_BASE (default https://api.telegram.org).
Routing file (optional, in your organism): .organism/notify.json
    {"telegram": {"default_chat": "<chat id>", "members": {"steward-ops": "<chat id>", "sub-billing": "<chat id>"}}}
A member without its own chat falls back to default_chat, then to TELEGRAM_CHAT_ID.
Messages are sent as plain text (no parse_mode): Markdown parsing rejects ordinary status text with stray * or _.
The token is part of the URL path, so error messages are built without the URL."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # never write __pycache__ into the kit
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "_lib"))
import integ  # noqa: E402

MAX_LEN = 4000  # Telegram's limit is 4096 characters per message


class Telegram:
    def __init__(self, token: str | None = None, base: str | None = None):
        self.token = token if token is not None else integ.env("TELEGRAM_BOT_TOKEN")
        self.base = (base or integ.env("TELEGRAM_API_BASE") or "https://api.telegram.org").rstrip("/")
        if not self.token:
            raise ValueError("TELEGRAM_BOT_TOKEN is not set")

    def call(self, method: str, body: dict | None = None, timeout: float = 30) -> dict:
        r = integ.request("POST", f"{self.base}/bot{self.token}/{method}", json_body=body or {}, timeout=timeout)
        j = r.json()
        if not isinstance(j, dict):
            j = {"ok": False, "description": f"http {r.status}" + (" network error" if r.status == 0 else "")}
        return j

    def send(self, chat_id: str, text: str, buttons: list | None = None, silent: bool = False) -> list[dict]:
        out = []
        chunks = [text[i:i + MAX_LEN] for i in range(0, len(text), MAX_LEN)] or [""]
        for n, chunk in enumerate(chunks):
            body = {"chat_id": chat_id, "text": chunk, "disable_web_page_preview": True, "disable_notification": silent}
            if buttons and n == len(chunks) - 1:
                body["reply_markup"] = {"inline_keyboard": buttons}
            out.append(self.call("sendMessage", body))
        return out


def route(member: str | None) -> str:
    """Chat id for a member: notify.json members[member] > notify.json default_chat > TELEGRAM_CHAT_ID > ''."""
    root = integ.find_root()
    cfg = {}
    if root and (root / ".organism" / "notify.json").is_file():
        try:
            cfg = json.loads((root / ".organism" / "notify.json").read_text()).get("telegram", {}) or {}
        except ValueError:
            cfg = {}
    if member and str((cfg.get("members") or {}).get(member, "")).strip():
        return str(cfg["members"][member]).strip()
    return str(cfg.get("default_chat") or "").strip() or integ.env("TELEGRAM_CHAT_ID")
