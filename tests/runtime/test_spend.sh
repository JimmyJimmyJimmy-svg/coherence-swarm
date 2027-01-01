#!/usr/bin/env bash
# spend, the record: one line per session, read from real logs of every program (session_logs/), what is and is not
# added up, prices set later, sessions nobody closed. The limits are in test_spend_limits.sh.
source "$(dirname "$0")/lib.sh"
new_org alpha; grow_ops || { echo "setup failed"; exit 1; }
L="$T_KIT/tests/runtime/session_logs"; LEDGER=.organism/spend/ledger.jsonl
run() { local log="$1"; shift; STUB_LOG="$L/$log.jsonl" organism water "$@" --task t --wait; }   # run <log> <member> [args]
last() { tail -1 "$LEDGER" | jq -c "$1"; }
shows() { local d="$1" want="$2" got; got="$(last "$3")"; if [[ "$got" == "$want" ]]; then pass "$d"; else failt "$d (got $got, want $want)"; fi; }
ALL='[.source, .cost, .tokens.in, .tokens.cached, .tokens.out, .cut]'

# every program's log, read as it is
export ANTHROPIC_API_KEY=test-only GEMINI_API_KEY=test-only XAI_API_KEY=test-only CODEX_HOME="$T_TMP/codex"
out="$(run claude sub-billing)"
shows "claude: the cost it reports" '["reported",0.0146,10600,8000,100,false]' "$ALL"
check "the session ends with its cost" contains "$out" 'cost: $0.01 reported'
run claude_resumed sub-billing >/dev/null
shows "claude: a resumed session adds only its own part, not the total it prints" '["reported",0.0073,5300,4000,50,false]' "$ALL"
run claude_refused sub-billing >/dev/null
shows "claude: a refused key costs nothing" '["none",0,0,0,0,false]' "$ALL"
run codex sub-billing --pipe codex >/dev/null
shows "codex: tokens, and a cost that is not known" '["unknown",null,3000,1800,150,false]' "$ALL"
run gemini sub-billing --pipe gemini >/dev/null
shows "gemini: thinking counts as output" '["unknown",null,4000,1000,100,false]' "$ALL"
run grok sub-billing --pipe grok >/dev/null
shows "grok: the cost it reports" '["reported",0.038067,3000,1800,600,false]' "$ALL"
run grok_no_cost sub-billing --pipe grok >/dev/null
shows "grok: no cost reported is not free" '["unknown",null,3000,1800,600,false]' "$ALL"
run grok_cut sub-billing --pipe grok >/dev/null
shows "grok: cut short, at least what it cost last time" '["estimated",0.038067,2000,1200,400,true]' "$ALL"
run claude sub-billing --pipe antigravity >/dev/null
shows "antigravity: a log nobody can read is not free" '["unknown",null]' '[.source, .cost]'
mkdir -p "$CODEX_HOME"; echo '{"auth_mode":"chatgpt","tokens":{}}' > "$CODEX_HOME/auth.json"
run codex sub-billing --pipe codex >/dev/null
shows "codex signed in to a plan" '"plan"' .source

# your own model is free, a zero from a hosted one is not
run open_no_price sub-support --pipe open >/dev/null; shows "open, on this machine" '["local",0]' '[.source, .cost]'
OPEN_PIPE_BASE_URL=https://models.example.com/v1 OPEN_PIPE_API_KEY=test-only OPEN_PIPE_MODEL=big-model \
  run open_no_price sub-support --pipe open:custom >/dev/null
shows "open, hosted: a zero without a price is not free" '["unknown",null,"big-model"]' '[.source, .cost, .model]'

# a plan is kept, not added up
before="$(organism spend show --json | jq .used)"
unset ANTHROPIC_API_KEY; run claude_plan sub-support >/dev/null
shows "claude on a plan" '["plan",0.0073,{"five_hour":0.91,"seven_day":0.4}]' '[.source, .cost, .plan]'
check "plan work is not added up" test "$(organism spend show --json | jq .used)" = "$before"

# a price set later counts what was not known; the longest memory is the ledger, never rewritten
n="$(wc -l < $LEDGER)"; sum="$(sha256sum < $LEDGER)"
check "what is not known is said" contains "$(organism spend show)" "session on codex, cost not known"
organism spend price codex --in 2 --cached 1 --out 10 >/dev/null     # 1200 x 2 + 1800 x 1 + 150 x 10 = $0.0057
check "a price set later counts it after all" test "$(organism spend show --json | jq -c '[.by_pipe.codex | .used, .unknown]')" = "[0.0057,0]"
check "the ledger is not rewritten" test "$(sha256sum < $LEDGER)" = "$sum"
organism spend price codex --remove >/dev/null
check "and without it, it is unknown again" test "$(organism spend show --json | jq .by_pipe.codex.unknown)" = 1
rid="$(organism request open "Invoices by Friday")"; run claude sub-billing --request "$rid" >/dev/null
check "the cost of a request" test "$(organism spend show --json | jq -c --arg r "$rid" '.by_request[$r].used')" = 0.0146

# nobody is waiting: the meter beside the session writes the line, once
n="$(wc -l < $LEDGER)"
STUB_LOG="$L/claude.jsonl" organism water sub-billing --task t >/dev/null
for _ in $(seq 50); do (( $(wc -l < $LEDGER) > n )) && break; sleep 0.1; done
check "a session in the background gets its line" test "$(wc -l < $LEDGER)" = $((n+1))
organism spend settle >/dev/null; check "and only one" test "$(wc -l < $LEDGER)" = $((n+1))

# the machine stops: session and meter are gone, the next look closes the record
export ANTHROPIC_API_KEY=test-only
STUB_SLEEP=60 organism water sub-billing --task t >/dev/null
f="$(ls .organism/run/spend/*.json)"; check "what is held is on file while it runs" test "$(jq -c '[.hold, .hold_from]' "$f")" = '[0.0146,"history"]'
pid="$(jq .pid "$f")"; log="$(jq -r .log "$f")"; pkill -KILL -f "spend.py watch $PWD/" ; cp "$L/claude_cut.jsonl" "$log"; kill -KILL -- "-$pid"; sleep 0.3
check "the record waits" test -e "$f"
out="$(organism spend settle)"; check "settle closes it" contains "$out" "1 session(s) closed"
shows "cut short: at least what was held counts" '["estimated",0.0146,true]' '[.source, .cost, .cut]'
check "nothing is held any more" test "$(organism spend show --json | jq .held)" = 0

# sessions from before spend was tracked
mv $LEDGER "$T_TMP/old"; before="$(jq -r 'select(.event == "launched") | .log' logs/water_audit.jsonl | sort -u | wc -l)"
organism spend settle --past >/dev/null
check "settle --past reads the old logs" test "$(wc -l < $LEDGER)" = "$before"
organism spend settle --past >/dev/null; check "and only once" test "$(wc -l < $LEDGER)" = "$before"

# kept and left out
echo '{"ts": "torn' >> $LEDGER; echo '{"ts":"2030-01-01T00:00:00Z"}' >> $LEDGER
check "a damaged line costs only itself" organism spend show
git init -q . && check "the ledger stays out of git" git check-ignore -q $LEDGER
organism backup --dest "$T_TMP/b" >/dev/null
check "and goes into backups" bash -c "tar tzf $T_TMP/b/*.tar.gz | grep -q '.organism/spend/ledger.jsonl'"
done_t
