#!/usr/bin/env bash
# spend, the limits: who may set them, what each phase of the month still starts, day and branch limits, starts at the
# same moment, timers without a limit, Claude Code's own cap. What a session cost is in test_spend.sh.
source "$(dirname "$0")/lib.sh"
new_org alpha; grow_ops || { echo "setup failed"; exit 1; }
export ANTHROPIC_API_KEY=test-only CODEX_HOME="$T_TMP/codex"     # billed by use
LEDGER=.organism/spend/ledger.jsonl; NOW="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
spent() {  # spent <member> <dollars> [pipe] [time]: the month so far is this one line
  mkdir -p .organism/spend; jq -cn --arg m "$1" --argjson c "$2" --arg p "${3:-gemini}" --arg t "${4:-$NOW}" \
    '{ts: $t, member: $m, pipe: $p, model: null, source: "reported", cost: $c, cut: false, log: "logs/x.jsonl",
      tokens: {in: 1, cached: 0, written: 0, out: 1}}' > $LEDGER; }
more() { cp $LEDGER "$T_TMP/l"; spent "$@"; cat "$T_TMP/l" >> $LEDGER; }
start() { organism water "$@" --task t --wait; }
limit() { organism spend limit "$@" >/dev/null; }
member() { ORGANISM_MEMBER=steward-ops "$@"; }
timer() { ORGANISM_UNATTENDED=1 "$@"; }

# without a limit: you can start anything, a timer nothing
check "no limit: what you start runs" start sub-billing
check "and so does what a member starts" member start sub-billing
check_rc "a timer waits" 5 timer start sub-billing
check "and says how to change that" contains "$(timer start sub-billing 2>&1)" "organism spend limit --month N"
cp "$(command -v bash)" "$T_TMP/cron"
check_rc "cron is recognised without being told" 5 "$T_TMP/cron" -c 'organism water sub-billing --task t --wait; exit $?'
check "unless it is told otherwise" env ORGANISM_UNATTENDED=0 "$T_TMP/cron" -c 'organism water sub-billing --task t --wait; exit $?'
check "a refused start is in the audit" grep -q refused_spend logs/water_audit.jsonl

# only the owner sets limits
check_rc "a member cannot set a limit" 1 member organism spend limit --month 1000
check_rc "nor a price" 1 member organism spend price claude --in 0 --out 0
for bad in -5 nan inf abc; do check_rc "'$bad' is not an amount" 2 organism spend limit --month=$bad; done
check_rc "root has no limit of its own" 1 organism spend limit --member root 5
limit --month 100 --day 50 --session 5 --member steward-ops 40; limit --day none --member steward-ops none
check "limits are set and removed one by one" jq -e '.limits == {month: 100, session: 5}' .organism/spend/settings.json
limit --session none
check "with a limit, timers run" timer start sub-billing
STUB_STARTS=sub-support timer start sub-billing >/dev/null
check "a session knows it was started by a timer, and so does what it starts" bash -c "grep -h nested logs/sub-billing-*.jsonl | tail -1 | jq -e '.rc == 0'"
limit --month none; STUB_STARTS=sub-support ORGANISM_UNATTENDED=1 organism water sub-billing --task t --wait >/dev/null 2>&1
ORGANISM_MEMBER=sub-billing ORGANISM_UNATTENDED=1 check_rc "so without a limit neither runs" 5 start sub-support

# the phases of the month
limit --month 100
spent sub-support 1; spent sub-support 74.9
check_not "74%: nothing is said" bash -c 'organism water sub-billing --task t --dry-run | grep -q "Money:"'
loop() { organism loop open "$1" --waits-for x --deadline 1h --on-success x --on-failure x --on-timeout x "${@:2}"; }
ORGANISM_MEMBER=steward-ops check "74%: a member opens a loop" loop one
spent sub-support 76
check "75%: the prompt says so" bash -c 'organism water sub-billing --task t --dry-run | grep -q "Money: .*Open no new loops"'
ORGANISM_MEMBER=steward-ops check_rc "75%: a member opens no new loop" 5 loop two
check "75%: you can" loop three --member steward-ops
spent steward-growth 1; more sub-support 90
rid="$(organism request open "Finish the tax fix")"
check_rc "90%: a member starts nothing new" 5 member start sub-billing
check "90%: it starts work for an open request" member start sub-billing --request "$rid"
organism wall ack "$rid" --status COMPLETED --by root >/dev/null
check_rc "90%: not for a finished one" 5 member start sub-billing --request "$rid"
check "90%: you can start what you like" start sub-billing
spent sub-support 100
check_rc "100%: nobody starts" 5 start sub-billing
check "it says what was used and how to raise it" contains "$(start sub-billing 2>&1)" 'this month'"'"'s limit of $100.00 is reached ($100.00 used)'
check "100%: you can still reach root" start root
check_rc "100%: a member cannot start root" 5 member start root
check_rc "100%: nor can a timer" 5 timer start root
spent sub-support 500 gemini "$(date -u -d "$(date -u +%Y-%m-01) -1 day" +%Y-%m-%dT12:00:00Z)"
check "last month is last month" start sub-billing

# the day, and a branch
limit --day 10; spent sub-support 10
check_rc "the day's limit" 5 start sub-billing
limit --day none --member steward-ops 20; spent sub-support 19.5; more steward-ops 0.9
check_rc "a steward's limit counts its sub-roots" 5 start sub-billing
check "and holds nobody else" start root
limit --member steward-ops none

# what a start holds back
many="sub-billing sub-support steward-ops"
limit --month 100; spent sub-billing 1 claude; more sub-billing 4 claude; more steward-growth 85.5     # 90.5 used, 9.5 left
check "its dearest recent session" contains "$(organism water sub-billing --task t --dry-run)" '$4.00 held back'
for m in $many; do STUB_SLEEP=6 organism water "$m" --task t >"$T_TMP/$m.out" 2>&1 & done; wait
check "three starts at once: only the two that fit" test "$(grep -l WATERING "$T_TMP"/s*.out | wc -l)" = 2
check "the third says what is held" bash -c "grep -hq 'held for running sessions' $T_TMP/s*.out"
check "what is held shows" bash -c "organism spend show --json | jq -e '.held == 8 and (.running | length) == 2'"
live="$(grep -l WATERING "$T_TMP"/s*.out | head -1)"; live="$(basename "$live" .out)"
limit --month 90
check_rc "a refused --force" 5 organism water "$live" --task t --force
check_not "leaves the session it would have replaced" bash -c "organism status $live | grep -q 'live=-'"
for _ in $(seq 60); do [[ "$(organism status)" == *live=[0-9]* ]] || break; sleep 0.2; done     # let both finish
organism spend settle >/dev/null; check "then nothing is held" bash -c "organism spend show --json | jq -e '.held == 0'"

# Claude Code's own cap: the smaller of the session limit and what is left
budget() { STUB_ARGV_LOG="$T_TMP/argv" start sub-billing "$@" >/dev/null 2>&1; grep -A1 -- --max-budget-usd "$T_TMP/argv" | tail -1; }
spent sub-billing 1; limit --month 100 --session 5; check "the session limit" test "$(budget)" = 5.0
spent sub-billing 1; more sub-support 96.5; check "what is left" test "$(budget)" = 2.5
limit --session none --month none; spent sub-billing 1; check "no limit, no cap" test -z "$(budget)"
limit --month 100; check "nor has a plan" test -z "$(CLAUDE_USE_SUBSCRIPTION=1 budget)"

# Claude Code's own login may be billed by use: it counts as billed unless the owner says it is a plan
( unset ANTHROPIC_API_KEY
  check "its own login is held to the limit" contains "$(organism water sub-billing --task t --dry-run)" "held back (key)"
  check "and gets the cap" test -n "$(budget)"
  check "unless it is a plan" contains "$(CLAUDE_USE_SUBSCRIPTION=1 organism water sub-billing --task t --dry-run)" "held back (plan)"
  echo CLAUDE_USE_SUBSCRIPTION=1 >> .env
  check "which .env can say" contains "$(organism water sub-billing --task t --dry-run)" "held back (plan)"
  sed -i '/^CLAUDE_USE_SUBSCRIPTION=/d' .env
  check "a log that said plan before proves nothing now" bash -c 'jq -cn "{ts: \"$(date -u +%FT%TZ)\", member: \"sub-billing\", pipe: \"claude\", source: \"plan\", billing: \"plan\", cost: 0, tokens: {in: 1, cached: 0, written: 0, out: 1}, log: \"logs/p.jsonl\"}" >> .organism/spend/ledger.jsonl; organism water sub-billing --task t --dry-run | grep -q "held back (key)"' )

# a limit cannot hold what nobody can count: a pipe that does not say its cost needs a price while any limit is set
spent sub-billing 1 codex; sed -i 's/"reported"/"unknown"/; s/"cost":1/"cost":null,"models":{"codex":{"in":10,"cached":0,"written":0,"out":10}}/' $LEDGER
check_rc "a timer on a pipe without a price waits" 5 timer start sub-billing --pipe codex
check_rc "and so does what you start, while a limit is set" 5 start sub-billing --pipe codex
check "and says how to set a price" contains "$(start sub-billing --pipe codex 2>&1)" "organism spend price codex --in N --out N"
check_rc "a first session with no history too" 5 start sub-billing --pipe gemini
limit --month none --member steward-ops 40
check_rc "a member's limit holds it as well" 5 start sub-billing --pipe codex
check "root, when you start it, is held by no month or member limit" start root --pipe codex
limit --member steward-ops none --session 5
check_rc "but by the session limit" 5 start root --pipe codex
limit --session none
check "without any limit you start it" start sub-billing --pipe codex
limit --month 100
organism spend price codex --in 1 --out 1 >/dev/null
check "with a price it starts" start sub-billing --pipe codex
check "and so does the timer" timer start sub-billing --pipe codex
check "and Claude Code gets no cap for it" test -z "$(budget --pipe codex)"
check "a price for the model is enough" bash -c 'organism spend price codex --remove >/dev/null && organism spend price gpt-test --in 1 --out 1 >/dev/null && organism water sub-billing --pipe codex --model gpt-test --task t --wait'
check_rc "but not for another model" 5 start sub-billing --pipe codex --model gpt-other
organism spend price gpt-test --remove >/dev/null

# a limit of 0: nothing that is billed
limit --month 0; spent sub-billing 0
check_rc "0: nothing billed starts" 5 start sub-billing
CLAUDE_USE_SUBSCRIPTION=1 check "0: a plan does, for timers too" timer start sub-billing
check "0: your own model does" timer start sub-billing --pipe open

# the file edited past the command
limit --month 100; sed -i 's/100.0/900.0/' .organism/spend/settings.json
check_rc "an edited limit stops the timers" 5 timer start sub-billing
check "and is reported" bash -c 'organism surprise list | grep -q "changed past"'
limit --month 100; check "set again, they run" timer start sub-billing
check_not "and the report is closed" bash -c 'organism surprise list | grep -q "changed past"'

out="$(organism water sub-billing --task t --dry-run)"
check "a dry run says what would be held" contains "$out" 'spend: would start, $'
spent sub-billing 100; check "or why not" contains "$(organism water sub-billing --task t --dry-run)" "spend: would be refused. this month's limit"
check "the doctor is content" bash -c 'organism doctor | grep -q "monthly spend limit set"'

# a session that hides who it is is still a member: the process tree says so, not only $ORGANISM_MEMBER
limit --month 100; spent sub-billing 1
said() { grep -ho 'rc=[0-9]*' logs/sub-billing-*.jsonl | tail -1; }
STUB_RUN='env -u ORGANISM_MEMBER -u ORGANISM_UNATTENDED organism spend limit --month 9000; echo "rc=$?"' start sub-billing >/dev/null
check "a session that unsets ORGANISM_MEMBER cannot set a limit" test "$(said)" = rc=1
check "and the limit stays" jq -e '.limits.month == 100' .organism/spend/settings.json
STUB_RUN='env -u ORGANISM_MEMBER organism spend price codex --in 0 --out 0; echo "rc=$?"' start sub-billing >/dev/null
check "nor a price" test "$(said)" = rc=1
spent sub-billing 95
STUB_RUN='env -u ORGANISM_MEMBER organism water root --task t --wait >/dev/null 2>&1; echo "rc=$?"' start sub-billing >/dev/null
check "nor start root as if it were the owner" test "$(said)" = rc=5
check "which the owner can" start root

# the settings edited or removed past the command: the check is keyed, and a missing file is noticed
spent sub-billing 1
python3 -c 'import hashlib, json; p=".organism/spend/settings.json"; s=json.load(open(p)); s["limits"]["month"]=9000.0
s["check"]=hashlib.sha256(json.dumps({k: v for k, v in s.items() if k != "check"}, sort_keys=True).encode()).hexdigest(); json.dump(s, open(p, "w"))'
check_rc "a check computed again without the key is not trusted" 5 timer start sub-billing
check_rc "and a member starts nothing billed" 5 member start sub-billing
check "it says why" contains "$(member start sub-billing 2>&1)" "changed or removed past the command"
check "the owner still can" start sub-billing
limit --month 100; rm .organism/spend/settings.json
check_rc "a removed file: a member starts nothing billed" 5 member start sub-billing
check_rc "nor does a timer" 5 timer start sub-billing
CLAUDE_USE_SUBSCRIPTION=1 check "a plan still runs" member start sub-billing
limit --month 100; rm -r .organism/spend
check_rc "the whole folder removed: still not 'never set'" 5 member start sub-billing
limit --month 100; check "set again, a member starts" member start sub-billing
echo short > .organism/spend/settings.key
check_rc "a broken key: not trusted" 5 member start sub-billing
check "and the owner repairs it by setting the limit" bash -c 'organism spend limit --month 100 >/dev/null && ORGANISM_MEMBER=steward-ops organism water sub-billing --task t --wait >/dev/null'
cp .organism/run/pid_ns "$T_TMP/ns"; echo 'pid:[1]' > .organism/run/pid_ns     # as seen from a sandbox that hides processes
check_rc "in another process space nobody is the owner" 1 organism spend limit --month 9000
check "and it says so" contains "$(organism spend limit --month 9000 2>&1)" "only the owner"
check "and says how the owner gets back" contains "$(organism spend limit --month 9000 2>&1)" "run organism doctor once"
organism doctor >/dev/null 2>&1
check "the owner's doctor records the organism's process space again" organism spend limit --month 100
echo 'pid:[1]' > .organism/run/pid_ns; organism water sub-billing --task t --wait >/dev/null
check "and so does the owner's next start" organism spend limit --month 100
rm "$T_TMP/ns"
check "the key is private" test "$(stat -c %a .organism/spend/settings.key)" = 600
check "a session whose spend record cannot be written does not run on" bash -c 'rm -rf .organism/run/spend; touch .organism/run/spend
  STUB_SLEEP=30 organism water sub-billing --task t >/dev/null 2>&1; rc=$?; rm -f .organism/run/spend; [[ $rc == 6 ]]'
pid="$(grep stopped_no_meter logs/water_audit.jsonl | tail -1 | jq -r .pid)"
check "it is stopped" bash -c "[[ -n '$pid' && '$pid' != null ]] && ! kill -0 $pid 2>/dev/null"
check "and nothing is left live" bash -c "organism status sub-billing | grep -q 'live=-'"
check "and not in git" bash -c 'git init -q . && git add -A && ! git ls-files | grep -q settings.key'
done_t
