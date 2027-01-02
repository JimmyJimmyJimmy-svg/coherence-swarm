#!/usr/bin/env bash
# organism triad from open to close: two laps, a fourth maker compares, a tension holds; and who may do what.
# The checks themselves: test_triad_checks.py. Other endings: test_triads_ends.sh. Money, room and time: test_triads_limits.sh.
source "$(dirname "$0")/triads_lib.sh"

# a whole one: two laps, a fourth maker compares, a tension holds
play tents <<'J'
{"a":[{"findings":[["A laundry cleans a tent for a third of the price","file"],["People ask for tents every week","https://example.org/asks"]]},{"findings":[["Nine in ten would rent again","file","q1"]]}],
 "b":[{"findings":[["The laundry in town does it for a third","file"],["Tents are blue","file"]],"dead_ends":["Renting by the month"]},{"findings":[["Most would rent again next year","file","q1"]]}],
 "c":[{"findings":[["Nobody rents a tent twice","file"]]},{"findings":[["Renters buy their own after one trip","file","q1"]]}],
 "compare":[{"agreed":[["A laundry does it for a third",{"A laundry cleans":"for a third of the price","The laundry in town":"does it for a third"}]],
   "open":[["Do people rent a tent more than once?",[["They come back",["ask for tents"],"Buy ten tents"],["They do not",["rents a tent twice"],"Sell used tents"]],"Lend ten tents, ask in spring"]],
   "led_nowhere":[["Tents are blue","the colour does not matter"]]},
  {"open":[["Does anybody rent a tent a second time?",[["They come back",["ask for tents","Nine in ten","Most would rent"],"Buy ten tents"],["They do not",["rents a tent twice","buy their own"],"Sell used tents"]],"Lend ten tents, ask in spring"]]}]}
J
for p in codex grok gemini; do organism spend price $p --remove >/dev/null; done     # as if no price had been set
dry="$(organism triad open tents "${Q[@]}" "${CCG[@]}" --budget 12 --dry-run)"
check "a dry run says who, and what it may cost" contains "$dry" "3 makers (Anthropic, OpenAI, xAI)"
check "and who compares" contains "$dry" "compared by gemini, which has no scout out"
check "and that a silent pipe cannot be held by the budget" contains "$dry" "codex and grok and gemini do not say what a session costs"
check "and sends nobody" test ! -e triads
check_rc "so it does not open" 5 organism triad open tents "${Q[@]}" "${CCG[@]}" --budget 12
check "and sends nobody" test ! -e triads/tents
for p in codex grok gemini; do organism spend price $p --in 1 --out 1 >/dev/null; done
check "three scouts go out" contains "$(organism triad open tents "${Q[@]}" "${CCG[@]}" --budget 12)" "3 of 3 scouts are out"
check "the owner's request waits on the triad or its result" contains "$(organism request show "$R")" "tents-compare"
check "it comes back by itself" ends tents
check "with a tension, after two laps" test "$(v tents '"\(.outcome) \(.lap) \(.tensions|length) \(.unclear|length)"')" = "tension 2 1 0"
check "what two makers found is seen again" test "$(v tents '.agreed[0] | "\(.seen) \(.makers|join(","))"')" = "again Anthropic,OpenAI"
check "each scout in its own words" test "$(v tents '[.agreed[0].from[] | select(.pipe == "codex") | .quote][0]')" = "does it for a third"
check "never more than provisional" contains "$(v tents '.for_canon[0]')" "PROVISIONAL (2 scouts, 2 makers; triad tents): A laundry"
check "the open way has two sides and a test" test "$(v tents '.tensions[0] | "\(.n) \(.id) \(.sides|map(.way)|join("")) \(.sides[1].leads_to) \(.settled_by)"')" = "1 q1 ab Sell used tents Lend ten tents, ask in spring"
check "what led nowhere is kept" test "$(v tents '.led_nowhere|sort|join("|")')" = "Renting by the month|the colour does not matter"
check "the fourth maker compared" test "$(v tents '.compare.by | map("\(.pipe) \(.has_scout_out)") | unique | join(",")')" = "gemini false"
check "nobody looked; Codex's log cannot tell" test "$(v tents '.scouts | map(.looked|tostring) | join("|")')" = "|null|"
b=.organism/run/tasks/triad-tents-a.md
check "the second brief asks the open point" grep -q "q1: Do people rent a tent more than once?" $b
check_not "a scout is not told who else is out, or what they found" grep -qiE "codex|grok|openai|what it costs|laundry|tents-b|three scouts" $b
m=triads/tents/compare/material.json
check_not "the one who compares sees no pipe, side or seat" grep -qiE "codex|grok|claude|what it costs|triads/tents/[abc]" $m
check "but copies of the evidence" test -f "triads/tents/compare/$(jq -r '[.findings[].evidence[] | select(startswith("evidence/"))][0]' $m)"
check "every finding was laid out with a voice" jq -e '[.findings[].voice] | unique | length == 3' $m
check "the result is a wall to root, for that request" test "$(jq -r '"\(.target) \(.request) \(.payload.outcome)"' walls/tents-compare-to-root/*_TRIAD_RESULT.json)" = "root $R tension"
check "its laps are a loop like any other" contains "$(organism loop show tents --member tents-compare)" "lap 1"
al="$(organism alert list --json | jq -r '.[] | select(.key == "triad:tents") | "\(.level) \(.title) \(.do[1])"')"
check "it needs you" test "$al" = "needs you Triad tents is back organism triad follow tents 1 --way a|b|both"
check_rc "no such way" 1 organism triad follow tents 2 --way a
check_rc "no such side" 1 organism triad follow tents 1 --way d
check "you choose, and root gets it" organism triad follow tents 1 --way b
d=(walls/owner-to-root/*_DIRECTION.json)
check "with the work it leads to, and the way not taken" test "$(jq -r '"\(.payload.do[0])|\(.anti_binder.statement)|\(.request)"' "${d[0]}")" = "Sell used tents|They come back|$R"
check "the alert is gone" test "$(organism alert list --json | jq '[.[] | select(.key == "triad:tents")] | length')" = 0
check "close" organism triad close tents
check "its scouts are retired and out of the way" bash -c "! organism status | grep -q tents- && organism registry get tents-a status | grep -q RETIRED"
check "what it found stays" test -f triads/tents/triad.json
check_rc "its name is used" 1 organism triad open tents "${Q[@]}" "${CCG[@]}"
check "the registry, hooks and rules are fine with it" bash -c "organism registry validate && organism hooks install --check && organism rules check && organism wall check"

# who may do what
no() { check_rc "$1" 1 "${@:2}"; }
no "not without a request" organism triad open xx "${Q[@]:2}" "${CCG[@]}"
no "not without three sides" organism triad open xx "${Q[@]:0:8}" "${CCG[@]}"
no "nor with the same side twice" organism triad open xx "${Q[@]:0:8}" --side "What it costs" "${CCG[@]}"
no "not with two pipes" organism triad open xx "${Q[@]}" --pipe claude --pipe codex
no "not by a steward" env ORGANISM_MEMBER=steward-ops organism triad open xx "${Q[@]}" "${CCG[@]}"
play s <<<'{"a":[{"sleep":30}],"b":[{"sleep":30}],"c":[{"sleep":30}],"compare":[{}]}'; organism triad open solo "${Q[@]}" "${CCG[@]}" >/dev/null
no "a scout sees no triad" env ORGANISM_MEMBER=solo-a organism triad show solo
no "starts nobody" env ORGANISM_MEMBER=solo-a organism water steward-ops --task x
STUB_RUN='env -u ORGANISM_MEMBER organism water steward-ops --task x >/dev/null 2>&1; echo "rc=$?"' organism triad open hide "${Q[@]}" "${CCG[@]}" >/dev/null
for _ in $(seq 100); do [[ "$(cat logs/hide-[abc]-*.jsonl 2>/dev/null | grep -c '^rc=')" -ge 3 ]] && break; sleep 0.1; done
check "nor when it unsets ORGANISM_MEMBER, on any of the three" test "$(cat logs/hide-[abc]-*.jsonl | grep -c '^rc=1$')" -ge 3
check_not "so nothing was started" bash -c "grep '\"event\": \"launched\"' logs/water_audit.jsonl | grep -q '\"member\": \"steward-ops\"'"
organism triad close hide >/dev/null 2>&1
no "grows nobody" env ORGANISM_MEMBER=solo-a organism speciate subroot sub-x --parent steward-ops --binder x
no "writes no wall" env ORGANISM_MEMBER=solo-a organism wall write --from solo-a --to root --type REPORT --cite F-CT-12 --anti-binder a --why-rejected b --resurrection c
no "gets none" organism wall write --from root --to solo-b --type REPORT --cite F-CT-12 --anti-binder a --why-rejected b --resurrection c
check "scouts take no steward's place" bash -c "for i in 1 2 3 4 5; do organism speciate steward more-\$i --binder x || exit 1; done"
check_not "Codex lets a scout write in its own folder only" bash -c "organism water solo-b --task x --dry-run | grep -q -- '--add-dir $ORGANISM_ROOT '"
check "Grok too" grep -q "read_write = \[\"$ORGANISM_ROOT/triads/solo/c\",\"$ORGANISM_ROOT/walls\"\]" triads/solo/c/.grok/sandbox.toml
check_not "but not in logs/, where its cost is read from" grep -q "$ORGANISM_ROOT/logs" triads/solo/c/.grok/sandbox.toml
check "and another member as before" bash -c "organism water steward-ops --pipe codex --task x --dry-run | grep -q -- '--add-dir $ORGANISM_ROOT '"
organism triad close solo >/dev/null
# root in a sandbox can open one: its scouts start outside
play box <<<'{'"$SAME"',"c":[{"findings":[["Tents are stolen","file"]]}],"compare":['"${AGREE%\}}"',"led_nowhere":[["Tents are stolen","not the question"]]}]}'
STUB_RUN="$(printf '%q ' organism triad open box "${Q[@]}" "${CCG[@]}")" organism water root --pipe codex --task x --wait >/dev/null
check "root's own sandboxed session opens one" ends box
check "a timer looks after those that wait" contains "$(organism cron print)" "triad step"
check "nothing is left running" bash -c "sleep 0.5; [[ -z \"\$(organism registry list >/dev/null; python3 -B '$T_KIT/core/registry/sessions.py' alive)\" ]]"
done_t
