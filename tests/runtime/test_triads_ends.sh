#!/usr/bin/env bash
# organism triad: they converge, the lap limit, two pipes of one maker, and what goes wrong on the way.
source "$(dirname "$0")/triads_lib.sh"

# three at a time: they converge with nobody else to compare; two pipes of one maker; the lap limit
play one <<<'{'"$SAME"',"c":[{"findings":[["Tent cleaning costs little","file"]]}],"compare":[{"agreed":[["Cleaning is cheap",{"A laundry cleans":"cleans a tent cheaply","Cleaning a tent":"a tent is cheap","Tent cleaning":"tent cleaning costs little"}]]}]}'
o="$(GEMINI_API_KEY='' organism triad open one "${Q[@]}" "${CCG[@]}")"
check "no fourth maker: it says so" contains "$o" "in turn, with the names hidden: no other maker is connected"
play goog <<<'{'"$SAME"',"c":[{"findings":[["Something else entirely","file"]]}],"compare":['"${AGREE%\}}"',"led_nowhere":[["Something else","not the question"]]}]}'
o="$(organism triad open goog "${Q[@]}" --pipe gemini --pipe antigravity --pipe claude)"
check "Gemini and Antigravity are one maker" contains "$o" "3 scouts, 2 makers (Anthropic, Google)"
play lim <<<'{'"$SAME"',"c":[{"findings":[["Tents are stolen","file"]]},{"findings":[["Two of ten were stolen","file","q1"]]}],
 "compare":['"${AGREE%\}}"',"open":[["Are tents stolen?",[["Yes",["Tents are stolen"],""]],""]]},{"led_nowhere":[["stolen","few enough to live with"],["A laundry","asked before"],["Cleaning a tent","asked before"]]}]}'
jq '.a += [{"no_answer": {"q1": "no shop keeps count"}}] | .b += [{"no_answer": {"q1": "no shop keeps count"}}] | .compare[1].led_nowhere |= .[:1]' "$STUB_PLAY" > "$T_TMP/x" && cp "$T_TMP/x" "$STUB_PLAY"
organism triad open lim "${Q[@]}" "${CCG[@]}" --laps 1 >/dev/null
check "they converge" bash -c "$(declare -f T is wait_for ends); ends one"
check "nothing is open" test "$(v one '"\(.outcome) \(.lap) \(.agreed[0].scouts)"')" = "converged 1 3"
check "one of the three compared, and that is said" contains "$(organism triad show one)" "It had a scout of its own out"
check "agreeing needs nothing from you but a look" test "$(organism alert list --json | jq -r '.[] | select(.key == "triad:one") | .level')" = once
ends goog; check "two pipes of one maker: seen once" test "$(v goog '.agreed[0] | "\(.seen) \(.scouts) \(.makers|join(","))"')" = "once 2 Google"
check "and only preliminary" contains "$(v goog '.for_canon[0]')" "PRELIMINARY"
ends lim; check "the lap limit: what is unclear stays unclear" test "$(v lim '"\(.outcome) \(.why) \(.tensions|length) \(.unclear|length)"')" = "limit laps 0 1"
check_rc "no way to follow there" 1 organism triad follow lim 1 --way a
organism triad more lim --laps 1 >/dev/null; ends lim
check "one more lap goes on from there" test "$(v lim '"\(.outcome) \(.lap) \(.laps) \(.led_nowhere|length)"')" = "converged 2 2 1"
check "a reason why it cannot be told is an answer" is lim '.laps[1].scouts.a.no_answer.q1 == "no shop keeps count" and .laps[1].scouts.a.tries == 1'
check_rc "nothing left to ask again" 1 organism triad more lim --laps 1

# what goes wrong: a scout that hands in nothing at first, one that never does, a comparison that loses a finding
play bad <<<'{"a":[{"nothing":1},{"raw":"{ not json"},{"findings":[["A laundry cleans a tent cheaply","file"]]}],"b":[{"findings":[["Cleaning a tent is cheap in town","file"],["It rains","file"]]}],
 "c":[{"nothing":1}],"compare":['"$AGREE"','"${AGREE%\}}"',"led_nowhere":[["It rains","not the question"]]}]}'
organism triad open bad "${Q[@]}" "${CCG[@]}" >/dev/null
# a scout that looked at another's work, or has no evidence, cannot support an agreement
play peek <<<'{"a":[{"findings":[["A laundry cleans a tent cheaply","file"]]}],"b":[{"findings":[["Cleaning a tent is cheap in town",""]]}],
 "c":[{"say":"{\"type\":\"tool_use\",\"parameters\":{\"command\":\"cat @TRIAD@/a/findings.json\"}}","findings":[["Tent cleaning costs little","file"]]}],
 "compare":[{"agreed":[["Cleaning is cheap",{"A laundry cleans":"cleans a tent cheaply","Tent cleaning":"tent cleaning costs little"}]],"led_nowhere":[["Cleaning a tent","x"]]},
  '"${AGREE%\}}"',"led_nowhere":[["Tent cleaning","x"]]}]}'
organism triad open peek "${Q[@]}" "${CCG[@]}" >/dev/null
ends bad; check "it goes on with two, after three tries" test "$(v bad '"\(.outcome) \(.scouts|map("\(.state)\(.tries)")|join(" "))"')" = "converged in3 in1 failed3"
check "the next try is told what was wrong" grep -q "findings.json is not there" .organism/run/tasks/triad-bad-c.md
check "a comparison that loses a finding is done again" is bad '.laps[0].compare.tries == 2 and (.agreed|length) == 1'
ends peek; check "the scout that looked is found out" test "$(v peek '.scouts[2].looked')" = "it opened triads/peek/a"
check "without two that count there is no agreement" test "$(v peek '"\(.outcome) \(.agreed|length)"')" = "failed 0"
check "and it says why" contains "$(v peek .why)" "needs two voices whose findings count"
# the fourth maker cannot do it: one of the three does; a scout that points at another's file has looked too
play hand <<<'{"a":[{"findings":[["A laundry cleans a tent cheaply","file"]]}],"b":[{"findings":[["Cleaning a tent is cheap in town","file"]]}],
 "c":[{"findings":[["Tents are stolen","theirs"]]}],"compare":[{"nothing":1},{"raw":"[]"},'"${AGREE%\}}"',"led_nowhere":[["Tents are stolen","not the question"]]}]}'
organism triad open hand "${Q[@]}" "${CCG[@]}" >/dev/null; ends hand
check "the fourth fails twice, then one of the three compares" test "$(v hand '"\(.outcome) \(.compare.by[0].pipe) \(.compare.by[0].has_scout_out)"')" = "converged claude true"
check "another scout's file is no evidence of its own" test "$(v hand '.scouts[2].looked')" = "its evidence is another scout's"
# keys that are only in .env reach every scout, whoever moves the triad on
printf 'GEMINI_API_KEY=env-g\nANTHROPIC_API_KEY=env-a\nXAI_API_KEY=env-x\n' > .env
cat > "$T_TMP/keys" <<'K'
#!/usr/bin/env bash
echo "$ORGANISM_MEMBER ${GEMINI_API_KEY:-}${ANTHROPIC_API_KEY:-}${XAI_API_KEY:-}" >> "$KEYS"; exec "$STUB" "$@"
K
chmod +x "$T_TMP/keys"; cp "$T_TMP/hand/play.json" "$T_TMP/x"; play env < "$T_TMP/x"
( export KEYS="$T_TMP/seen" STUB="$(command -v claude)" CLAUDE_BIN="$T_TMP/keys" GEMINI_BIN="$T_TMP/keys" GROK_BIN="$T_TMP/keys"; unset GEMINI_API_KEY ANTHROPIC_API_KEY XAI_API_KEY
  organism triad open env "${Q[@]}" "${CCG[@]}" >/dev/null; ends env )
check "keys from .env: each gets its own and no other" test "$(sort -u "$T_TMP/seen" | tr '\n' ' ')" = "env-a env-a env-c env-x env-compare env-a env-compare env-g "
check "you can have it tried again" contains "$(organism triad show peek)" "organism triad more peek"
check "nothing is left running" bash -c "sleep 0.5; [[ -z \"\$(organism registry list >/dev/null; python3 -B '$T_KIT/core/registry/sessions.py' alive)\" ]]"
done_t
