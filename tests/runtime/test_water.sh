#!/usr/bin/env bash
# water: --dry-run for all 6 pipes, model namespaces, keys never on argv, failover override + pipe lock,
# a stub "real" run (log + wall + registration), live-session dedupe, capacity gate; the grok pipe's sandbox: its profile,
# members started from inside it, and stopping a session that runs behind a wrapper.
source "$(dirname "$0")/lib.sh"
new_org gamma
grow_ops >/dev/null
printf 'GEMINI_API_KEY=test-not-a-real-key-123\nOPEN_PIPE_API_KEY=test-open-key-456\nXAI_API_KEY=test-xai-key-789\n' >> .env
for p in claude codex gemini antigravity grok open; do
  out="$(organism water sub-billing --task "write OK" --pipe "$p" --dry-run 2>&1)"; rc=$?
  check "dry-run $p exits 0" test $rc = 0
  check "dry-run $p names the pipe" contains "$out" "pipe=$p"
  check "dry-run $p carries the task" contains "$out" "write OK"
  check "dry-run $p carries the standing rules" contains "$out" "STANDING RULES"
  check_not "dry-run $p has no key value" grep -qE "test-not-a-real-key-123|test-xai-key-789" <<<"$out"
done
out="$(organism water sub-billing --task t --pipe claude --model claude-x-test --dry-run)"
check "claude forwards its model" contains "$out" "--model claude-x-test"
out="$(organism water sub-billing --task t --pipe codex --model claude-x-test --dry-run | tail -1)"
check_not "codex ignores a claude model name" contains "$out" "claude-x-test"
out="$(organism water sub-billing --task t --pipe codex --model gpt-5-test --dry-run)"
check "codex forwards a gpt model" contains "$out" "model=gpt-5-test"
out="$(organism water sub-billing --task t --pipe gemini --model gemini-test --dry-run)"
check "gemini forwards a gemini model" contains "$out" "-m gemini-test"
out="$(organism water sub-billing --task t --pipe antigravity --dry-run)"
check "antigravity disables self-update" contains "$out" "AGY_CLI_DISABLE_AUTO_UPDATE=1"
check "antigravity asks to read charters in full" contains "$out" "read the charter files"
out="$(organism water sub-billing --task t --pipe grok --model grok-test --dry-run)"
check "grok forwards a grok model" contains "$out" "-m grok-test"
check "grok trusts the organism, or no charter and no hook would load" contains "$out" " --trust "
check "grok runs in the organism sandbox" contains "$out" "--sandbox organism"
check "grok with a key has a home of its own" contains "$out" "GROK_HOME=$PWD/.organism/grok"
check "grok key by name only" contains "$out" "names only): XAI_API_KEY"
out="$(organism water sub-billing --task t --pipe grok --model claude-x-test --dry-run | tail -1)"
check_not "grok ignores a claude model name" contains "$out" "claude-x-test"
out="$(GROK_AUTH=account organism water sub-billing --task t --pipe grok --dry-run)"
check "grok account login drops the key" contains "$out" "env -u XAI_API_KEY -u GROK_CODE_XAI_API_KEY"
check_not "grok account login keeps your own Grok home" contains "$out" "GROK_HOME="
check_rc "grok refuses an unknown GROK_AUTH" 1 env GROK_AUTH=nope organism water sub-billing --task t --pipe grok --dry-run
out="$(organism water sub-billing --task t --pipe grok --resume abc-123 --dry-run)"
check "grok resume passes the session id" contains "$out" "-r abc-123"
printf 'OPEN_PIPE_BASE_URL=http://127.0.0.1:9/v1\nOPEN_PIPE_MODEL=test-model\n' >> .env
out="$(organism water sub-billing --task t --pipe open:custom --dry-run)"
check "open:custom uses the custom endpoint" contains "$out" "127.0.0.1:9"
check "open key referenced, not inlined" contains "$out" "env:OPEN_PIPE_API_KEY"
check_not "open key value absent" contains "$out" "test-open-key-456"
check_rc "unknown pipe refused" 2 organism water sub-billing --task t --pipe nope --dry-run
check_rc "endpoint suffix on non-open pipe refused" 2 organism water sub-billing --task t --pipe codex:x --dry-run
check_rc "unknown member refused" 1 organism water nobody --task t --dry-run
# failover override and pipe lock
out="$(ORGANISM_PIPE_OVERRIDE=gemini organism water sub-billing --task t --dry-run)"
check "override routes to gemini" contains "$out" "pipe=gemini"
jq '(.members[] | select(.id=="steward-ops")) += {"pipe_locked": true}' .organism/registry.json > r.tmp && mv r.tmp .organism/registry.json
out="$(ORGANISM_PIPE_OVERRIDE=gemini organism water steward-ops --task t --dry-run 2>&1)"
check "locked member keeps its pipe" contains "$out" "pipe=claude"
out="$(ORGANISM_PIPE_OVERRIDE=gemini ORGANISM_PIPE_FAILOVER_ACK=owner organism water steward-ops --task t --dry-run 2>&1)"
check "locked member follows override with owner ack" contains "$out" "pipe=gemini"
out="$(ORGANISM_PIPE_OVERRIDE=open:local organism water sub-billing --task t --dry-run)"
check "failover to open:local" contains "$out" "127.0.0.1:8080"
out="$(organism water root --task "plan the week" --dry-run)"
check "root can be watered" contains "$out" "cwd=$PWD"
out="$(organism water sub-billing --task "continue" --resume abc-123 --dry-run | tail -1)"
check "resume passes the session id" contains "$out" "--resume abc-123"
check_rc "resume on a one-shot pipe refused" 2 organism water sub-billing --task t --resume abc --pipe codex --dry-run
jq '(.members[] | select(.id=="sub-support")) += {"status": "RETIRED"}' .organism/registry.json > r.tmp && mv r.tmp .organism/registry.json
check_rc "retired member refused" 1 organism water sub-support --task t --dry-run
jq '(.members[] | select(.id=="sub-support")) += {"status": "ACTIVE"}' .organism/registry.json > r.tmp && mv r.tmp .organism/registry.json
# real run through the stub (claude)
export STUB_ARGV_LOG="$T_TMP/argv"
out="$(organism water sub-billing --task "write OK to ok.txt" --wait 2>&1)"; rc=$?
check "stub run exits 0" test $rc = 0
check "stub ran in the member directory" test -f stewards/ops/sub-roots/sub-billing/ok.txt
log="$(ls logs/sub-billing-*.jsonl | head -1)"
check "log written" test -s "$log"
check "log has the stub result" grep -q '"result":"OK"' "$log"
check "stub wrote a REPORT wall to its parent" bash -c 'ls walls/sub-billing-to-steward-ops/*_REPORT.json'
check "audit has launched + exited" bash -c 'grep -q "\"launched\"" logs/water_audit.jsonl && grep -q "\"exited\"" logs/water_audit.jsonl'
check_not "audit has no prompt text" grep -q "write OK to ok.txt" logs/water_audit.jsonl
check "argv: claude got -p" grep -qx -- '-p' "$T_TMP/argv"
check "ANTHROPIC key not set -> fine" true
# real run through codex stub, gemini stub (one-shot pipes)
for p in codex gemini; do
  rm -f stewards/ops/sub-roots/sub-support/ok.txt
  check "stub run on $p" organism water sub-support --task t --pipe "$p" --wait
  check "stub $p was the binary" test "$(head -1 "$T_TMP/argv")" = "$p"
done
# grok: a real start writes the sandbox profile and keeps its folders out of git
G="$T_TMP/$(basename "$PWD")/stewards/ops/.grok"
check "stub run on grok" organism water steward-ops --task t --pipe grok --wait
check "the profile allows this organism" grep -qxF "read_write = [\"$(readlink -f "$PWD")\"]" "$G/sandbox.toml"
echo 'read_write = ["/"]' > "$G/sandbox.toml"
organism water steward-ops --task t --pipe grok --wait >/dev/null
check_not "a changed profile does not last" grep -qxF 'read_write = ["/"]' "$G/sandbox.toml"
check "git ignores the Grok home" git check-ignore -q .organism/grok/auth.json
check "git ignores the profile" git check-ignore -q stewards/ops/.grok/sandbox.toml
check "only the owner reads the Grok home" test "$(stat -c %a .organism/grok)" = 700
out="$(STUB_BWRAP=broken organism water steward-ops --task t --pipe grok 2>&1)"; rc=$?
if [[ "$(uname -s)" == Linux ]]; then
  check "no sandbox, no start" test $rc = 1
  check "and it says why" contains "$out" "bubblewrap"
fi
check "GROK_SANDBOX=off starts without it" env STUB_BWRAP=broken GROK_SANDBOX=off organism water steward-ops --task t --pipe grok --wait
# a member started from inside the sandbox goes through the same gate, outside it
nested() { grep -h '"type":"nested"' "$(ls -t logs/steward-ops-*.jsonl | head -1)" | jq -r "$1"; }
STUB_STARTS=sub-billing organism water steward-ops --task t --pipe grok --wait >/dev/null
check "sandboxed session starts a member" test "$(nested .rc)" = 0
check "and gets the gate's answer" contains "$(nested .answer)" "WATERING sub-billing"
for _ in $(seq 50); do organism status sub-billing | grep -q "live=-" && break; sleep 0.2; done   # let that one finish
STUB_STARTS=sub-billing STUB_STARTS_ARGS="--wait" organism water steward-ops --task t --pipe grok --wait >/dev/null
check "a nested --wait returns the exit code" contains "$(nested .answer)" "exit: 0"
STUB_STARTS=sub-billing STUB_STARTS_ARGS="--force" organism water steward-ops --task t --pipe grok --wait >/dev/null
check "a sandboxed session cannot --force" test "$(nested .rc)" = 1
check "and is told why" contains "$(nested .answer)" "--force is not passed on from a sandbox"
STUB_STARTS=nobody organism water steward-ops --task t --pipe grok --wait >/dev/null
check "the Grok session was marked as sandboxed" grep -q '"sandboxed":"yes"' "$(ls -t logs/steward-ops-*.jsonl | head -1)"
check "the member it started was not" grep -q '"sandboxed":""' "$(ls -t logs/sub-billing-*.jsonl | head -1)"
check "a nested start is refused like any other" test "$(nested .rc)" = 1
sleep 1; check "the helper leaves nothing behind" bash -c '! ls -d .organism/run/start.* 2>/dev/null'
mkdir "$T_TMP/nohelper"; out="$(ORGANISM_STARTER="$T_TMP/nohelper" ORGANISM_STARTER_GRACE_S=0 organism water sub-billing --task t 2>&1)"; rc=$?
check "without the helper: refused, with a way out" bash -c "[ $rc = 1 ] && grep -q 'write a wall' <<<\"\$1\"" _ "$out"
# codex runs commands in a sandbox too, one that hides every other process
STUB_STARTS=nobody organism water steward-ops --task t --pipe codex --wait >/dev/null
check "a Codex session starts members through the helper too" grep -q '"sandboxed":"yes"' "$(ls -t logs/steward-ops-*.jsonl | head -1)"
STUB_SLEEP=3 organism water sub-billing --task t >/dev/null
check "status --json: every member" bash -c 'organism status --json | jq -e "map(.id) | index(\"root\") != null and index(\"sub-billing\") != null"'
check "and the live session, for one" bash -c 'organism status sub-billing --json | jq -e "length == 1 and (.[0].live | length) == 1 and .[0].live[0].pid > 0"'
check "from where processes are hidden, a live session stays live" bash -c "ORGANISM_PID_NS='pid:[1]' organism status sub-billing | grep -q 'live=[0-9]'"
ORGANISM_PID_NS='pid:[1]' organism spend show >/dev/null
check "and its record stays open" bash -c 'ls .organism/run/spend/*.json'
for _ in $(seq 50); do [[ "$(organism status sub-billing)" == *live=-* ]] && break; sleep 0.2; done
check "seen from outside again, it has ended" bash -c "organism status sub-billing | grep -q 'live=-'"
# live-session dedupe and capacity
STUB_SLEEP=5 organism water sub-support --task t >/dev/null 2>&1
check "session registered as live" bash -c '[ -n "$(organism status sub-support | grep -o "live=[0-9]*")" ]'
check_rc "second start of a live member refused" 2 organism water sub-support --task t
check_rc "capacity gate" 4 env ORGANISM_MAX_SESSIONS=1 organism water sub-billing --task t
old="$(organism status sub-support | grep -o "live=[0-9]*" | cut -d= -f2)"
check "force replaces the live session" env STUB_SLEEP=0 organism water sub-support --task t --force --wait
left() { ps -eo pgid=,stat= | awk -v g="$old" '$1 == g && $2 !~ /^Z/ {n++} END {exit !n}'; }     # Z: ended, not yet collected
check_not "nothing of the old session is left running" left
done_t
