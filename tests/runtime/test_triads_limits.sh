#!/usr/bin/env bash
# organism triad: money, room for fewer sessions, scouts that take too long.
source "$(dirname "$0")/triads_lib.sh"

# money, room, time
play cheap <<<'{'"$SAME"',"c":[{"findings":[["Tents are stolen","file"]]}],"compare":['"${AGREE%\}}"',"led_nowhere":[["Tents are stolen","not the question"]]}]}'
organism spend price codex --in 1 --out 1 >/dev/null; organism spend price gemini --in 1 --out 1 >/dev/null; organism spend price grok --in 1 --out 1 >/dev/null
organism triad open cheap "${Q[@]}" "${CCG[@]}" --budget 0.5 >/dev/null
check "a budget that is too small ends it" ends cheap
check "and it says so" test "$(v cheap '"\(.outcome) \(.why) \(.cost.budget)"')" = "limit money 0.5"
check_rc "a member cannot give it more" 1 env ORGANISM_MEMBER=root organism triad more cheap --budget 20
organism triad more cheap --budget 20 >/dev/null; ends cheap
check "more money, and it goes on" test "$(v cheap '"\(.outcome) \(.cost.budget)"')" = "converged 20.5"
organism spend limit --triad 7 >/dev/null
check "a limit for every triad without its own" contains "$(organism triad open xx "${Q[@]}" "${CCG[@]}" --dry-run)" "It stops at \$7.00"
play turns <<<'{"a":[{"sleep":2,"findings":[["A laundry cleans a tent cheaply","file"]]}],"b":[{"findings":[["Cleaning a tent is cheap in town","file"]]}],"c":[{"findings":[["Tents are stolen","file"]]}],"compare":['"${AGREE%\}}"',"led_nowhere":[["Tents are stolen","not the question"]]}]}'
o="$(ORGANISM_MAX_SESSIONS=1 organism triad open turns "${Q[@]}" "${CCG[@]}")"
check "room for one: they take turns" contains "$o" "1 of 3 scouts is out; the others follow"
check "and all get there" ends turns
check "one after the other, and waiting was no try" is turns '[.laps[0].scouts[].tries] == [1,1,1] and .laps[0].scouts.b.at > .laps[0].scouts.a.at'
play slow <<<'{"a":[{"sleep":30}],"b":[{"findings":[["Cleaning a tent is cheap in town","file"]]}],"c":[{"findings":[["Tents are stolen","file"]]}],
 "compare":[{"led_nowhere":[["Cleaning a tent","x"],["Tents are stolen","x"]]}]}'
organism triad open slow "${Q[@]}" "${CCG[@]}" >/dev/null; wait_for slow '[.laps[0].scouts[] | select(.state == "in")] | length == 2'
check_rc "it waits for the third" 1 is slow '.status == "back"'
organism triad compare slow >/dev/null; check "unless you do not want to" ends slow
check "then that one is stopped" bash -c "[[ \"\$(organism status slow-a)\" == *live=-* ]]"
play long <<<'{"a":[{"sleep":30}],"b":[{"sleep":30}],"c":[{"sleep":30}],"compare":[{}]}'
organism triad open long "${Q[@]}" "${CCG[@]}" >/dev/null; sleep 1
ORGANISM_TRIAD_MAX_MIN=0.01 organism triad step long >/dev/null
check "a session that takes too long is stopped and tried again" is long '.laps[0].scouts.a | .tries == 2 and .state == "out" and .why == ""'
organism triad close long >/dev/null
check "closing one that is out stops it" bash -c "sleep 0.5; [[ \"\$(organism status long-b)\" == *live=-* ]] && jq -e '.outcome == \"stopped\"' triads/long/triad.json"
check "nothing is left running" bash -c "sleep 0.5; [[ -z \"\$(organism registry list >/dev/null; python3 -B '$T_KIT/core/registry/sessions.py' alive)\" ]]"
done_t
