# Telegram

Alerts and yes/no approvals on your phone.

- `notify "<text>"`: one plain-text alert. If Telegram is not configured it prints `SKIP ...` and exits 0, so every
  sensor and cron job can call it unconditionally. `--member <id>` routes to that member's chat (see below).
- `approve`: ask a human, wait for the answer.
  ```bash
  ~/seedling/integrations/telegram/approve request deploy-v2 "Ship v2 to production?"
  ~/seedling/integrations/telegram/approve wait deploy-v2 --timeout 3600 && ./deploy.sh
  ~/seedling/integrations/telegram/approve status deploy-v2   # exit 0 APPROVED, 1 REJECTED, 2 PENDING
  ```
  Only user ids in `TELEGRAM_APPROVER_IDS` can answer (button or `/approve <id>`); everyone else is ignored and
  answers from a different chat than the question are ignored. An answered id cannot be flipped or reused.
- `chat-ids`: setup helper that lists chat and user ids your bot has seen (never message text).
- `smoke`: `getMe`; `--send` sends one test message.

`organism alert` sends through this once it is set up (docs/OPERATIONS.md, Alerts). Check it with `organism alert test`.

Per-member routing: `<organism>/.organism/notify.json`
```json
{"telegram": {"default_chat": "123456789", "members": {"steward-ops": "-1001234567890"}}}
```
A member without an entry goes to `default_chat`, then `TELEGRAM_CHAT_ID`.

Telegram lets one program read a bot's updates: do not run `approve poll/wait` while another tool (or a webhook)
reads the same bot. Messages are plain text on purpose: Markdown parsing rejects ordinary status text.
