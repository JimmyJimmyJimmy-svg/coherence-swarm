#!/usr/bin/env bash
# loops: open / lap / close / list / show, the verdicts, the limit, ownership, and a record that survives a torn write
# and a hand-edited state.json.
source "$(dirname "$0")/lib.sh"
new_org theta
grow_ops >/dev/null
sd=stewards/ops/sub-roots/sub-billing/.swarms
how=(--waits-for "it is done" --deadline 6h --on-success s --on-failure f --on-timeout t)
L() { ORGANISM_MEMBER=sub-billing organism loop "$@"; }
v() { L show "$1" --json | jq -r '.[-1].verdict'; }
run() { local id="$1" x; shift; L open "$id" "${how[@]}" --measure m --limit 9 --left "$1" >/dev/null; shift; for x in "$@"; do L lap "$id" --left "$x" >/dev/null; done; v "$id"; L close "$id" --outcome stopped >/dev/null; }
check "one flat lap is too early to call" test "$(run a1 5 5)" = early
check "falling is closer" test "$(run a2 9 5 2)" = closer
check "one flat lap after progress is still closer" test "$(run a3 9 2 2)" = closer
check "two flat laps are stalled" test "$(run a4 9 2 2 2)" = stalled
check "rising is stalled" test "$(run a5 3 4 6)" = stalled
check "up and back to the old best is not progress" test "$(run a6 9 2 6 2)" = stalled
check "down again after a bad lap is closer" test "$(run a7 9 5 6 3)" = closer
check "nothing left is done" test "$(run a8 9 5 0)" = done
check "stall window is an env setting" test "$(ORGANISM_LOOP_STALL_LAPS=3 run a9 9 2 2 2)" = closer
# circling needs a named item that was fixed and came back
L open c1 "${how[@]}" --measure faults --limit 9 --item address --item voucher >/dev/null
L lap c1 --item voucher --item total >/dev/null
L lap c1 --item "Address!" --item total >/dev/null
check "an item that comes back is circling" test "$(L show c1 --json | jq -r '.[0] | .verdict + " " + .back[0]')" = "circling address"
L close c1 --outcome stopped >/dev/null
L open c2 "${how[@]}" --measure faults --limit 9 --item address --item voucher >/dev/null
for i in 1 2 3; do L lap c2 --item address --item voucher >/dev/null; done
check "the same items every lap is stalled, not circling" test "$(v c2)" = stalled
L close c2 --outcome stopped >/dev/null
L open c3 "${how[@]}" --measure faults --limit 9 --left 3 --item address >/dev/null
L lap c3 --left 3 --item voucher >/dev/null; L lap c3 --left 3 --item address >/dev/null
check "an item missing from a partial list was not proven fixed" test "$(v c3)" = stalled
L close c3 --outcome stopped >/dev/null
# limit
L open lim "${how[@]}" --measure m --limit 2 --left 3 >/dev/null
check_rc "below the limit: exit 0" 0 env ORGANISM_MEMBER=sub-billing organism loop lap lim --left 2
check_rc "at the limit: exit 4" 4 env ORGANISM_MEMBER=sub-billing organism loop lap lim --left 1
check_rc "past the limit it is recorded and still says stop" 4 env ORGANISM_MEMBER=sub-billing organism loop lap lim --left 1
check "a loop at its limit is listed first" bash -c "ORGANISM_MEMBER=steward-ops organism loop open fine --waits-for w --deadline 1d --on-success s --on-failure f --on-timeout t >/dev/null; organism loop list | head -1 | grep -q 'lim.*LIMIT REACHED'"
check_rc "success with something left refused" 1 env ORGANISM_MEMBER=sub-billing organism loop close lim --outcome success
check_rc "reaching 0 at the limit is fine" 0 env ORGANISM_MEMBER=sub-billing organism loop lap lim --left 0
check "then success closes it" env ORGANISM_MEMBER=sub-billing organism loop close lim --outcome success
check_rc "a closed loop takes no laps" 1 env ORGANISM_MEMBER=sub-billing organism loop lap lim --left 0
check "list --all keeps it" bash -c "organism loop list --all | grep -q 'lim .*closed, success'"
# refusals
O() { ORGANISM_MEMBER=sub-billing organism loop open "$@"; }
check_rc "no timeout handling refused" 2 O x1 --waits-for w --deadline 1h --on-success s --on-failure f
check_rc "blank handling refused" 1 O x1 --waits-for w --deadline 1h --on-success s --on-failure f --on-timeout " "
check_rc "past deadline refused" 1 O x1 "${how[@]}" --deadline 2020-01-01T00:00:00Z
check_rc "nonsense deadline refused" 1 O x1 "${how[@]}" --deadline soon
check_rc "a count without a measure refused" 1 O x1 "${how[@]}" --left 3
check_rc "nan refused" 2 O x1 "${how[@]}" --measure m --left nan
check_rc "negative refused" 2 O x1 "${how[@]}" --measure m --left -1
check_rc "bad id refused" 1 O "Bad Id" "${how[@]}"
check_rc "fewer left than named refused" 1 O x1 "${how[@]}" --measure m --left 1 --item a --item b
check_rc "another member's loop refused" 1 env ORGANISM_MEMBER=sub-support organism loop lap x --member sub-billing
check_rc "whose loop?" 1 organism loop open x1 "${how[@]}"
L open m1 "${how[@]}" --measure m >/dev/null
check_rc "a measured loop needs a count" 1 env ORGANISM_MEMBER=sub-billing organism loop lap m1
check_rc "same id twice refused" 1 O m1 "${how[@]}"
L open m2 "${how[@]}" >/dev/null; L lap m2 --note tried >/dev/null
check "no measure: unmeasured, laps still counted" test "$(L show m2 --json | jq -r '.[0] | "\(.verdict) \(.lap)"')" = "unmeasured 1"
# the record
check "active_loops mirrors the open ones" test "$(jq -r '[.active_loops[].id] | join(",")' $sd/state.json)" = m1,m2
jq '.active_loops = [] | .phase = "NORMAL"' $sd/state.json > s.tmp && mv s.tmp $sd/state.json
L lap m1 --left 4 >/dev/null
check "a session that overwrote active_loops loses nothing" test "$(jq -r '[.active_loops[].id] | join(",")' $sd/state.json)" = m1,m2
check "other state fields are kept" test "$(jq -r .phase $sd/state.json)" = NORMAL
printf '{"at":"2026-01-01T00:00:00Z","event":"lap","lo' >> $sd/loops.jsonl
L lap m1 --left 3 >/dev/null
check "a torn line costs only itself" test "$(L show m1 --json | jq '.[0].lap')" = 2
for i in 1 2 3 4 5 6; do L lap m2 >/dev/null 2>&1 & done; wait
check "laps recorded at once all count" test "$(L show m2 --json | jq '.[0].lap')" = 7
flock .organism/run/loops.lock sleep 3 & sleep 0.3
check_rc "a lap waits for another write to finish" 124 env ORGANISM_MEMBER=sub-billing timeout 1 organism loop lap m2; wait
jq '.active_loops += [{"id":"old-style","waits_for":"CI"}, "just text"]' $sd/state.json > s.tmp && mv s.tmp $sd/state.json
check "hand-written loops are listed" test "$(organism loop list --member sub-billing --json | jq '[.[] | select(.by_hand)] | length')" = 2
L open m3 "${how[@]}" >/dev/null
check "and survive the next write" test "$(jq '.active_loops | length' $sd/state.json)" = 5
check_rc "a sixth open loop refused" 1 O m4 "${how[@]}"
echo '{broken' > $sd/state.json
check "an unreadable state.json is left alone, the lap is kept" bash -c "ORGANISM_MEMBER=sub-billing organism loop lap m3 && grep -q broken $sd/state.json && tail -1 $sd/loops.jsonl | grep -q m3"
# request
r="$(organism request open "Fix the checkout")"
ORGANISM_REQUEST=$r ORGANISM_MEMBER=steward-ops organism loop open tied "${how[@]}" --measure m --left 2 >/dev/null
check "a loop carries its session's request" test "$(organism request show "$r" --json | jq -r '.loops[0].id')" = tied
check "and shows in the request list" test "$(organism request list --json | jq -r '.[0].loops[0].verdict')" = early
check "root can have loops" organism loop open top --member root "${how[@]}"
done_t
