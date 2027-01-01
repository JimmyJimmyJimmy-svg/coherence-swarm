#!/usr/bin/env bash
# Alerts: what is true now, each sent once, gone when it is no longer true. The failures are real ones (session_logs/):
# every program was refused on purpose. Stopping sessions is in test_meter.sh.
source "$(dirname "$0")/lib.sh"
new_org alpha; grow_ops || { echo "setup failed"; exit 1; }
export ANTHROPIC_API_KEY=test-only CODEX_HOME="$T_TMP/codex"
LEDGER=.organism/spend/ledger.jsonl; L="$T_KIT/tests/runtime/session_logs"; SENT="$T_TMP/sent"; : > "$SENT"
printf '#!/bin/bash\nprintf "%%s\\n--\\n" "$*" >> %q; [[ ! -e %q ]]\n' "$SENT" "$T_TMP/broken" > "$T_TMP/tell"; chmod +x "$T_TMP/tell"
at() { date -u -d "$1" +%Y-%m-%dT%H:%M:%SZ; }
NOW="$(at now)"; : "${MONTH:=${NOW:0:7}}"
add() {  # add <member> <pipe> <dollars|null> [more fields]: one finished session
  mkdir -p .organism/spend; jq -cn --arg m "$1" --arg p "$2" --argjson c "$3" --arg t "$NOW" --argjson x "${4:-{\}}" '{ts: $t, started_at: $t,
    member: $m, pipe: $p, model: null, source: (if $c == null then "unknown" else "reported" end), cost: $c, cut: false,
    log: "logs/x.jsonl", tokens: {in: 9, cached: 0, written: 0, out: 9}, models: {x: {in: 9, cached: 0, written: 0, out: 9}}} + $x' >> $LEDGER; }
fresh() { rm -f $LEDGER .organism/run/alerts.json logs/alerts.jsonl; : > "$SENT"; }
limit() { organism spend limit "$@" >/dev/null; }
al() { organism alert list --json | jq -ce "$1"; }
has() { al "any(.[]; .key == \"$1\")"; }
not() { ! has "$1"; }
title() { al ".[] | select(.key == \"$1\") | .title" | tr -d '"'; }
field() { al ".[] | select(.key == \"$1\") | $2"; }
fails() { STUB_LOG="$1" organism water "${@:2}" --task t --wait >/dev/null; }      # a session that prints this real log
tell() { ORGANISM_ALERT_CMD="$T_TMP/tell" organism alert check >/dev/null; }

# the month
check "nothing is wrong: no alerts" test "$(organism alert list)" = "no alerts"
limit --month 100; add sub-billing claude 74; check "under three quarters: nothing" not spend-month
add sub-billing claude 2; check "75%: once" field spend-month '.level == "once" and .used == 76'
check "in words" test "$(title spend-month)" = "Three quarters of this month's \$100.00 is spent"
tell; tell; check "sent once" test "$(grep -c "^alpha: Three quarters" "$SENT")" = 1
add sub-billing claude 15; tell; check "90%: a new one" contains "$(cat "$SENT")" 'alpha: $9.00 left of this month'
add sub-billing claude 10; check "100%: needs you" test "$(field spend-month .level)" = '"needs you"'
tell; check "and says how to go on" contains "$(cat "$SENT")" "organism spend limit --month N"
check "needs you comes first" test "$(al '.[0].key')" = '"spend-month"'
check_rc "a member cannot hush it" 1 env ORGANISM_MEMBER=steward-ops organism alert quiet spend-month
organism alert quiet spend-month >/dev/null; check "you can: it stays, quietly" test "$(field spend-month .level)" = '"quiet"'
check "and says what follows" contains "$(title spend-month)" "Everyone waits until 1 "
limit --month 500; check "raised: it is gone" not spend-month
check "the log has its life" test "$(jq -rs 'map(select(.key == "spend-month") | .event) | join(" ")' logs/alerts.jsonl)" = "raised sent sent sent cleared"
limit --month 100; check "back at the same limit: still quiet" test "$(field spend-month .level)" = '"quiet"'
limit --month 101; check "another limit is another decision" test "$(field spend-month .level)" = '"needs you"'
check "a limit of 0 is a choice, not news" bash -c 'organism spend limit --month 0 >/dev/null; organism alert list --json | jq -e "all(.[]; .key != \"spend-month\")"'
fresh; limit --month 100 --day 5 --member steward-ops 3; add sub-billing claude 6 '{"stopped": "day"}'
check "the day is spent: quiet" test "$(field spend-day '[.level, .title]')" = '["quiet","Today'"'"'s $5.00 is spent"]'
check "with who was stopped" contains "$(field spend-day .detail)" "Stopped: sub-billing."
check "a member has spent its own" contains "$(title spend-member:steward-ops)" 'steward-ops has spent its $3.00'
tell; check "quiet ones are not sent" test ! -s "$SENT"
fresh; limit --day none --member steward-ops none
d="$(date -u +%d)"; add sub-billing claude 30 '{"ts": "'"$(at '6 days ago')"'"}'; add sub-billing claude 20
if (( 10#$d <= 20 )); then limit --month 110; (( 10#$d > 6 )) || limit --month 60; check "it will not last: quiet, with the day" contains "$(title spend-pace)" "runs out on"; fi
limit --month 9000; check "it will last: nothing" not spend-pace
check "the pace is in spend show" contains "$(organism spend show)" "by the end of the month"

# what nobody knows, and what somebody changed
fresh; add sub-billing codex null; check "a cost that is not known: quiet" contains "$(title cost-unknown:codex)" "Codex does not say what it costs"
organism spend price codex --in 1 --out 1 >/dev/null; check "a price is set: gone" not cost-unknown:codex
sed -i 's/9000/90000/' .organism/spend/settings.json
check "limits changed past the command: needs you" test "$(field spend-settings .level)" = '"needs you"'
limit --month 9000; check "set again: gone" not spend-settings

# pipes: each failure is told apart, and is over as soon as a session works
fresh; fails "$L/claude.jsonl" sub-billing; check "a pipe that works: nothing" not pipe:claude
for p in gemini grok; do organism spend price $p --in 1 --out 1 >/dev/null; done     # a limit is set: silent pipes need a price
says() { check "$3" test "$(field "pipe:$1" '[.kind, .title]')" = "$2"; }
fails "$L/claude_refused.jsonl" sub-billing; says claude '["key","Claude refuses the key"]' "Claude: the key is refused"
check "with how many run on it" test "$(field pipe:claude .members)" = 4
fails "$L/claude_refused.jsonl" sub-billing; tell; tell; check "sent once, however often it fails" test "$(grep -c "refuses the key" "$SENT")" = 1
fails "$L/claude.jsonl" sub-billing; check "it works again: gone" not pipe:claude
fails "$L/claude_refused.jsonl" sub-billing; tell; check "fails again later: that is news" test "$(grep -c "refuses the key" "$SENT")" = 2
fails "$L/claude_no_credit.jsonl" sub-billing; says claude '["credit","Claude has no credit left"]' "Claude: no credit"
fails "$L/claude_no_connection.jsonl" sub-billing; says claude '["down","Claude is not answering"]' "Claude: no connection"
later=$(( $(date +%s) + 7200 )); sed "s/1798843183/$later/g" "$L/claude_plan_used_up.jsonl" > "$T_TMP/plan"; fails "$T_TMP/plan" sub-billing
check "Claude: the plan is used up, and until when" test "$(title pipe:claude)" = "Claude is used up until $(date -u -d "@$later" +%H:%M) UTC"
fails "$L/claude_plan_used_up.jsonl" sub-billing; sed -i "s/1798843183/1000000000/g" $LEDGER; check "its hours are over: gone" not pipe:claude
fails "$L/codex_refused.jsonl" sub-billing --pipe codex; says codex '["key","Codex refuses the key"]' "Codex: the key is refused"
{ sed -n 3,5p "$L/codex_refused.jsonl"; cat "$L/codex.jsonl"; } > "$T_TMP/retried"; fails "$T_TMP/retried" sub-billing --pipe codex
check "an error it got over by itself is no news" not pipe:codex
fails "$L/codex_not_logged_in.jsonl" sub-billing --pipe codex; says codex '["key","Codex refuses the key"]' "Codex: not logged in, in plain text"
fails "$L/gemini_limit.jsonl" sub-billing --pipe gemini; says gemini '["limit","Gemini is used up for now"]' "Gemini: too much for now"
fails "$L/grok_refused.jsonl" sub-billing --pipe grok; says grok '["key","Grok refuses the key"]' "Grok: the key is refused"
fails "$L/grok_no_answer.jsonl" sub-billing --pipe grok; says grok '["down","Grok is not answering"]' "Grok: five silent minutes, then it gives up"
fails "$L/open_no_answer.jsonl" sub-billing --pipe open:local; says open:local '["down","Your own model (local) is not answering"]' "your own model: no answer"
check_not "no key ends up in an alert" grep -q "sk-" logs/alerts.jsonl
sed -i "s/\"ts\": \"$MONTH[^\"]*\"/\"ts\": \"$(at '2 days ago')\"/" $LEDGER; check "after a day it is not taken for true any more" not pipe:open:local
check "a refused key nobody runs on is not news either" not pipe:codex
fresh; add sub-billing claude 1 '{"plan": {"five_hour": 0.91, "seven_day": 0.4}, "plan_until": {"five_hour": '"$later"', "seven_day": '"$later"'}}'
check "a plan that is nearly used: quiet" test "$(title plan:claude)" = "Claude's plan is 91% used (5 hours)"
sed -i "s/$later/1000000000/g" $LEDGER; check "its hours are over: gone" not plan:claude

# loops that cost money and get no closer
fresh; lp() { organism loop "$@" --member sub-billing >/dev/null; }
lp open pages --waits-for "every page loads" --deadline 6h --on-success a --on-failure b --on-timeout c --limit 9 --measure "broken pages" --left 5
lp lap pages --left 3; sleep 1.1; NOW="$(at now)"; add sub-billing claude 4.1; for _ in 1 2; do lp lap pages --left 3; done
check "a loop that costs and gets no closer: quiet" contains "$(field loop:sub-billing:pages .detail)" '2 laps since it last did, 3 left. sub-billing has used $4.10'
lp lap pages --left 1; check "it gets closer: gone" not loop:sub-billing:pages

# sending
fresh; limit --month 1; add sub-billing claude 2; organism alert check >/dev/null; check "no channel: nothing is sent" test ! -s "$SENT"
check_rc "the test says so" 1 organism alert test
tell; check "a channel is set up later: what is still true goes out" grep -q "is spent" "$SENT"
fresh; add sub-billing claude 2; touch "$T_TMP/broken"; tell; tell; rm "$T_TMP/broken"; tell; tell
check "a message that did not get through is sent again, until it does" test "$(grep -c "^alpha" "$SENT")" = 3
fresh; add sub-billing claude 2; for _ in 1 2 3 4; do tell & done; wait; check "four looks at once send one message" test "$(grep -c "^alpha" "$SENT")" = 1
cat > "$T_TMP/tg.py" <<'P'
import http.server, sys
class H(http.server.BaseHTTPRequestHandler):
    def log_message(s, *a): pass
    def do_POST(s):
        open(sys.argv[1], "a").write(s.rfile.read(int(s.headers["content-length"])).decode() + "\n")
        b = b'{"ok": true, "result": {"message_id": 1}}'; s.send_response(200); s.send_header("content-length", str(len(b))); s.end_headers(); s.wfile.write(b)
h = http.server.HTTPServer(("127.0.0.1", 0), H); open(sys.argv[2], "w").write(str(h.server_port)); h.serve_forever()
P
python3 "$T_TMP/tg.py" "$T_TMP/got" "$T_TMP/port" & TG=$!; for _ in $(seq 50); do [[ -s "$T_TMP/port" ]] && break; sleep 0.1; done
tg() { TELEGRAM_BOT_TOKEN=test TELEGRAM_CHAT_ID=1 TELEGRAM_API_BASE="http://127.0.0.1:$(cat "$T_TMP/port")" NO_PROXY=127.0.0.1 no_proxy=127.0.0.1 "$@"; }
fresh; limit --month 10; add sub-billing claude 8; tg organism alert check >/dev/null; add sub-billing claude 8; tg organism alert check >/dev/null
check "Telegram: 75% without a sound, the spent month with one" test "$(jq -cs 'map(.disable_notification)' "$T_TMP/got")" = '[true,false]'
check "in the words of the alert" bash -c "tail -1 '$T_TMP/got' | jq -e '.text | startswith(\"alpha: This month\")'"
kill $TG; limit --month 1
echo "ORGANISM_ALERT_CMD=$T_TMP/tell" >> .env; check "the command can be in .env" organism alert test; check "the test arrives" grep -q "this is a test" "$SENT"
check "doctor knows where they go" contains "$(organism doctor)" "alerts are sent to you (command)"
check "doctor names what needs you" contains "$(organism doctor)" "This month's \$1.00 is spent"
check "root hears of it" contains "$(organism water root --task t --dry-run)" "Now: This month"
check "a session's end is enough to send it" bash -c ": > '$SENT'; rm .organism/run/alerts.json; organism water root --task t --wait >/dev/null; for _ in \$(seq 30); do grep -q 'is spent' '$SENT' && exit 0; sleep 0.1; done; exit 1"
check "cron looks every five minutes" contains "$(organism cron print)" "organism alert check"
echo '{"ts": 5, "member": [], "pipe": "x", "source": "?", "tokens": "?"}' >> $LEDGER; check "a damaged line does not hide the rest" has spend-month
done_t
