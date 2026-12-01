# Telegram setup

1. In Telegram, message **@BotFather** > `/newbot` > pick a name. Copy the token into `.env` as `TELEGRAM_BOT_TOKEN`.
2. Send any message to your new bot (or add it to a group and send a message there).
3. `integrations/telegram/chat-ids` prints the chat id and your user id.
   `.env`: `TELEGRAM_CHAT_ID=<chat id>` and `TELEGRAM_APPROVER_IDS=<your user id>` (comma-separate several people).
4. `organism smoke telegram` (read-only), then `organism smoke telegram --send` to see a message arrive.

Permissions: a bot can only message chats that started it or added it. Anyone who has the token can act as the
bot, so keep it only in the organism `.env`. Cost: free.
