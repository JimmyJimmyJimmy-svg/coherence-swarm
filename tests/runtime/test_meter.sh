#!/usr/bin/env bash
# The meter beside each session: what a running session has cost by now, and what happens when a limit is used up under
# it: asked, then stopped, or let go on when the limit is raised. Alerts are in test_alerts.sh.
source "$(dirname "$0")/lib.sh"
new_org alpha; grow_ops || { echo "setup failed"; exit 1; }
organism speciate steward growth --binder "More people find the shop." >/dev/null
export ANTHROPIC_API_KEY=test-only CODEX_HOME="$T_TMP/codex" ORGANISM_SPEND_POLL_S=0.2 ORGANISM_SPEND_GRACE_S=600
LEDGER=.organism/spend/ledger.jsonl; L="$T_KIT/tests/runtime/session_logs"; RUN=.organism/run/spend
ago() { date -u -d "$1 minutes ago" +%Y-%m-%dT%H:%M:%SZ; }
# history: one finished session for each pipe, $7.30 for the tokens in claude_resumed.jsonl, $2 for 10 minutes of Codex
line() { jq -cn --arg p "$1" --argjson c "$2" --argjson k "$3" --arg a "$(ago 11)" --arg t "$(ago 1)" '{ts: $t, started_at: $a,
  member: "steward-growth", pipe: $p, model: null, source: "reported", cost: $c, cut: false, log: "logs/x.jsonl", tokens: $k}'; }
fresh() { mkdir -p .organism/spend; { line claude 7.3 '{"in":5300,"cached":4000,"written":300,"out":50}'
  line codex 2 '{"in":3000,"cached":1800,"written":0,"out":150}'
  line grok 3 '{"in":2000,"cached":1200,"written":0,"out":400}'; } > $LEDGER; }
limit() { organism spend limit "$@" >/dev/null; }
bg() { STUB_SLEEP=60 organism water "$@" --task t >/dev/null; REC="$(ls $RUN/$1-*.json)"; LOG="$(jq -r .log "$REC")"; PID="$(jq .pid "$REC")"; }
until_true() { local i; for i in $(seq 60); do "$@" >/dev/null 2>&1 && return 0; sleep 0.1; done; return 1; }
rec() { jq -e "$1" "$REC"; }
gone() { [[ ! -e "$REC" ]]; }
end() { kill -KILL -- "-$PID" 2>/dev/null; until_true gone; }
say() { echo '{"type":"assistant","message":{"id":"'"$1"'","model":"claude-model","content":[],"usage":{"input_tokens":'"$2"',"output_tokens":0}}}' >> "$LOG"; }
ended() { [[ "$(organism status "$1")" == *live=-* ]]; }
last() { tail -1 $LEDGER | jq -c "$1"; }
U=walls/URGENT_sub-billing.json

# what it has cost by now
fresh; limit --month 100
bg sub-billing; check "no answer yet: nothing spent" until_true rec '.spent == 0 and .counted_by == "tokens"'
cat "$L/claude_cut.jsonl" >> "$LOG"
check "tokens as they come, at what such tokens cost before" until_true rec '.spent > 5 and .spent < 7.3'
check "a limit counts it too" bash -c "organism spend show --json | jq -e '.limits[0].running > 5 and .so_far > 5'"
check "the month you read has it" contains "$(organism spend show)" "of that so far"
jq -c 'select(.type != "result") | if .type == "assistant" then .message.id = "msg_other" else . end' "$L/claude_resumed.jsonl" >> "$LOG"
check "more than was held: the next start sees that" until_true bash -c "organism spend show --json | jq -e '.held > 7.3'"
end; check "a session that was killed counts what the meter saw" test "$(last '.cut and .cost > 7.3')" = true
fresh; bg sub-billing --pipe codex
check "Codex says nothing before the end: counted by the minute" until_true rec '.counted_by == "time" and .spent > 0 and .spent < 0.5'
jq '.started_at = "'"$(ago 5)"'"' "$REC" > "$T_TMP/r" && cp "$T_TMP/r" "$REC"
head -3 "$L/codex_cut.jsonl" >> "$LOG"; check "five minutes at 20 cents each" until_true rec '.spent > 0.9 and .spent < 1.2'
echo '{"type":"error","message":"Reconnecting... waiting for network (Connection failed: error sending request)"}' >> "$LOG"
check "it notices that the service is gone" until_true rec '.trouble.kind == "down"'
end

# used up under a running session: asked, then stopped
fresh; limit --month 20
bg sub-billing; check "its own cap is what was left" rec '.cap == 7.7 and .cap_of == "month"'
check "nobody is asked while there is room" test ! -e $U
say msg_a 2000; check "near its own cap it is told to save" until_true grep -q "used about" $U
say msg_b 2000
check "over the limit it is asked to stop" until_true rec '.stopping_for == "month" and .stops_at != null'
check "by a signed wind-down" bash -c "organism urgent verify $U && jq -e '.action == \"WIND_DOWN\" and (.message | contains(\"is used up\"))' $U"
check "which the hook delivers" bash -c "ORGANISM_MEMBER=sub-billing bash '$T_KIT/core/hooks/urgency_hook.sh' </dev/null | grep -q 'HANDOFF.md'"
check "spend show says when it stops" contains "$(organism spend show)" "sub-billing is saving its work and stops at"
limit --month 60
check "the limit is raised: it goes on" until_true rec '.stopping_for == null'
check "and is told so" until_true grep -q "go on with your task" $U
check "it still runs" kill -0 "$PID"; rm -f $U
limit --month 20; check "lowered again: asked again" until_true rec '.stopping_for == "month"'
limit --month 60; check "raised before it was read: the signal is taken back" until_true test ! -e $U; end
export ORGANISM_SPEND_GRACE_S=1
limit --month 20; fresh; bg sub-billing; organism urgent send sub-billing --message "the invoice is wrong" >/dev/null
say msg_a 5000
check "an urgent message it had not read yet goes along" until_true grep -q "the invoice is wrong" $U
check "after the time it got, it is stopped" until_true gone
check "really" ended sub-billing
check "the ledger says for what" test "$(last '[.member, .stopped, .cut]')" = '["sub-billing","month",true]'
check "the audit too" grep -q '"event": "stopped_spend".*"limit": "month"' logs/water_audit.jsonl
check "its own unread signal is not left for the next session" grep -q '"source": "root"' $U; check_not "only the other one" grep -q "used up" $U; rm -f $U
limit --month 200; organism water sub-billing --task t --dry-run > "$T_TMP/d"
check "the next session is told that the last one was stopped" contains "$(cat "$T_TMP/d")" "last session was stopped"

# who is stopped, and who is not
fresh; limit --month 14.5; bg sub-billing --pipe codex; CR="$REC"
jq '.started_at = "'"$(ago 30)"'"' "$CR" > "$T_TMP/r" && cp "$T_TMP/r" "$CR"
check "Codex is stopped as well" until_true test ! -e "$CR"; check "really" ended sub-billing
check "but has no hook to be asked through" test ! -e $U
fresh; limit --month 13; bg root; cat "$L/claude_cut.jsonl" >> "$LOG"
check "root, started by you, goes over" until_true rec '.spent > 5'; sleep 1.6
check "and is not stopped" rec '.stopping_for == null and .talk'; end
fresh; limit --month 20; unset ANTHROPIC_API_KEY; export CLAUDE_USE_SUBSCRIPTION=1; bg sub-billing; cat "$L/claude_plan.jsonl" | grep -v '"result"' >> "$LOG"
check "work on a plan costs nothing" until_true rec '.counted_by == "plan" and .spent == 0'
limit --month 0; sleep 1.6; check "and is not stopped, not even at 0" test -e "$REC"; end
export ANTHROPIC_API_KEY=test-only; unset CLAUDE_USE_SUBSCRIPTION; limit --month 100 --member steward-ops 5
bg steward-growth; cat "$L/claude_cut.jsonl" >> "$LOG"; G="$REC" GP="$PID"
more() { line claude 4.9 '{"in":1,"cached":0,"written":0,"out":1}' | jq -c '.member = "sub-support"' >> $LEDGER; }; more
check "a member's limit: the others go on" until_true bash -c "jq -e '.spent > 5' $G"; sleep 1.6
check "and do" jq -e '.stopping_for == null' "$G"; REC="$G" PID="$GP"; end
limit --member steward-ops none --session 2; bg sub-billing --pipe grok; cat "$L/grok_cut.jsonl" >> "$LOG"
check "one session's limit stops Grok too" until_true gone; check "for that" test "$(last .stopped)" = '"session"'
limit --session none

# the meter itself
fresh; bg sub-billing; check "one meter to a session" test "$(pgrep -fc "meter.py $PWD/")" = 1
pkill -KILL -f "meter.py $PWD/"; sleep 0.2; organism spend show >/dev/null
check "a missing one is brought back" until_true test "$(pgrep -fc "meter.py $PWD/")" = 1
organism spend show >/dev/null; organism alert list >/dev/null; sleep 0.3; check "but never doubled" test "$(pgrep -fc "meter.py $PWD/")" = 1
end; sleep 0.3; check "nothing is left behind" test -z "$(ls $RUN)"
STUB_LOG="$T_TMP/capped" && jq -c 'if .type == "result" then .subtype = "error_max_budget_usd" else . end' "$L/claude.jsonl" > "$STUB_LOG"
out="$(STUB_LOG=$STUB_LOG organism water sub-billing --task t --wait)"; check "ended at its own cap: the ledger says which limit" test "$(last .stopped)" = '"month"'
check "and so does the command" contains "$out" "stopped: this month's limit is used up"
done_t
