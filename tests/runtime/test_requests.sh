#!/usr/bin/env bash
# requests: open / list / show, the id travelling through walls, sessions, patches and wake, answers that follow the
# wall they answer, "waits on", refusals, and the trail surviving prune.
source "$(dirname "$0")/lib.sh"
new_org eta
grow_ops >/dev/null
ab=(--cite F-CT-6 --anti-binder a --why-rejected b --resurrection c)
wj() { jq -r "$2" "$1"; }
r="$(organism request open "Launch the winter range in the UK")"
check "open prints an id" bash -c "[[ '$r' =~ ^req-[0-9TZ-]+$ ]]"
rf="walls/owner-to-root/$(sed 's/^req-//' <<<"$r")_REQUEST.json"
check "a request is a wall from the owner" test "$(wj "$rf" '.payload.message + "|" + .request')" = "Launch the winter range in the UK|$r"
check "request wall is well-formed" organism wall check
check "nobody has it yet: waits on root" test "$(organism request list --json | jq -r '.[0].waits_on[0].member')" = root
check_rc "empty request refused" 1 organism request open "  "
check_rc "a sub-root cannot open one" 1 env ORGANISM_MEMBER=sub-billing organism request open x
check "root's session can" env ORGANISM_MEMBER=root organism request open "from a session"
for i in 1 2 3 4 5 6; do organism request open "same second $i" > "$T_TMP/id$i" & done; wait
check "requests opened at once get different ids" test "$(cat "$T_TMP"/id? | sort -u | wc -l)" = 6
check "and none is lost" test "$(organism request list --json | jq length)" = 8
flock .organism/run/requests.lock sleep 3 & sleep 0.3
check_rc "open waits for another open to finish" 124 timeout 1 organism request open "while locked"; wait
fake="$(organism wall write --from owner --to root --type REQUEST "${ab[@]}")"
fid="req-$(basename "$fake" .json | sed 's/_REQUEST//')"
check_rc "a wall that only looks like a request is not one" 1 organism wall write --from root --to steward-ops --type X1 --request "$fid" "${ab[@]}"
check "ack takes a request id" organism wall ack "$r" --status ACCEPTED --by root
# the id on walls
w="$(organism wall write --from root --to steward-ops --type REQUEST --request "$r" "${ab[@]}")"
check "wall carries --request" test "$(wj "$w" .request)" = "$r"
check "wall that answers nothing says so" test "$(wj "$w" .in_reply_to)" = null
check_rc "unknown request refused" 1 organism wall write --from root --to steward-ops --type X1 --request req-2020-01-01T00-00-00Z "${ab[@]}"
check_rc "malformed request refused" 1 organism wall write --from root --to steward-ops --type X1 --request nope "${ab[@]}"
p="$(ORGANISM_REQUEST=$r organism wall write --from steward-ops --to sub-billing --type REQUEST "${ab[@]}")"
check "a session's walls inherit its request" test "$(wj "$p" .request)" = "$r"
p="$(ORGANISM_REQUEST=$r organism wall write --from steward-ops --to sub-billing --type NOTE --request none "${ab[@]}")"
check "--request none opts out" test "$(wj "$p" .request)" = null
p="$(ORGANISM_REQUEST=req-2020-01-01T00-00-00Z organism wall write --from steward-ops --to sub-billing --type NOTE "${ab[@]}" 2>/dev/null)"
check "an unknown inherited id is dropped, the wall still goes out" test "$(wj "$p" .request)" = null
# answers
r2="$(cat "$T_TMP/id1")"
a="$(ORGANISM_REQUEST=$r2 organism wall write --from steward-ops --to root --type REPORT --reply-to "$w" "${ab[@]}")"
check "an answer follows the wall it answers, not the session" test "$(wj "$a" .request)" = "$r"
check "and names it" test "$(wj "$a" .in_reply_to)" = "$(wj "$w" .id)"
plain="$(organism wall write --from root --to steward-ops --type NOTE "${ab[@]}")"
a2="$(ORGANISM_REQUEST=$r2 organism wall write --from steward-ops --to root --type REPORT --reply-to "$(wj "$plain" .id)" "${ab[@]}")"
check "an answer to a wall without a request has none (found by id)" test "$(wj "$a2" .request)" = null
check_rc "an answer cannot change requests" 1 organism wall write --from steward-ops --to root --type REPORT --reply-to "$w" --request "$r2" "${ab[@]}"
check_rc "answer to a missing wall refused" 1 organism wall write --from steward-ops --to root --type REPORT --reply-to nothing "${ab[@]}"
check "wall list --request filters" test "$(organism wall list --request "$r" --json | jq length)" = 4
# sessions
out="$(organism water sub-support --task t --request "$r" --dry-run)"
check "dry-run names the request" contains "$out" "request: $r"
check "the prompt quotes the owner" contains "$out" "Launch the winter range"
check_rc "water refuses an unknown request" 1 organism water sub-support --task t --request req-2020-01-01T00-00-00Z --dry-run
check_not "no request, no request line" contains "$(organism water sub-support --task t --dry-run)" "request: "
check "a session's sessions inherit it" contains "$(ORGANISM_REQUEST=$r organism water sub-support --task t --dry-run)" "request: $r"
check_not "unless told none" contains "$(ORGANISM_REQUEST=$r organism water sub-support --task t --request none --dry-run)" "request: "
organism water sub-support --task t --request "$r" --wait >/dev/null
check "a real session's report carries the id by itself" bash -c "jq -e '.request == \"$r\"' walls/sub-support-to-steward-ops/*_REPORT*.json"
check "audit has the id" bash -c "grep launched logs/water_audit.jsonl | tail -1 | jq -e '.request == \"$r\"'"
ORGANISM_REQUEST=$r organism water sub-support --task t --request none --wait >/dev/null; sleep 1
check "a session told none does not see the caller's id" bash -c "grep launched logs/water_audit.jsonl | tail -1 | jq -e '.request == null' && jq -se 'map(select(.request == null)) | length == 1' walls/sub-support-to-steward-ops/*_REPORT*.json"
STUB_SLEEP=4 organism water sub-billing --task t --request "$r" >/dev/null
check "show sees who is working now" test "$(organism request show "$r" --json | jq -r '.live_sessions[0]')" = sub-billing
# patches, new members, wake
b="$(organism patch create --from sub-billing --to sub-support --desc d --target-base stewards/ops/sub-roots/sub-support --request "$r" "${ab[@]:2}")"
mkdir -p "$b/new_files"; echo x > "$b/new_files/n.txt"
ORGANISM_REQUEST=$r2 organism patch apply "$b" >/dev/null
check "a patch outcome belongs to the patch's request, not the applier's" bash -c "jq -e '.request == \"$r\"' walls/sub-support-to-sub-billing/*_PATCH_APPLIED.json"
ORGANISM_REQUEST=$r organism speciate subroot sub-web --parent steward-ops --binder "Web." >/dev/null
check "a seed wall carries the request it was grown for" bash -c "jq -e '.request == \"$r\"' walls/steward-ops-to-sub-web/*_SEED.json"
for f in walls/steward-ops-to-sub-web/*_SEED.json; do jq '.created_at = (now - 7200 | strftime("%Y-%m-%dT%H:%M:%SZ"))' "$f" > w.tmp && mv w.tmp "$f"; done
check "wake keeps the request when all the walls share one" test "$(organism wake --json | sed -n '/^\[/,/^\]/p' | jq -r '.[] | select(.member=="sub-web") | .request')" = "$r"
m="$(organism wall write --from steward-ops --to sub-web --type NOTE --request "$r2" "${ab[@]}")"
jq '.created_at = (now - 7200 | strftime("%Y-%m-%dT%H:%M:%SZ"))' "$m" > w.tmp && mv w.tmp "$m"
check "wake passes none when they are mixed" test "$(organism wake --json | sed -n '/^\[/,/^\]/p' | jq -r '.[] | select(.member=="sub-web") | .request')" = null
# waits on, finish, prune
r3="$(organism request open "Move the ads budget")"
g="$(organism wall write --from root --to owner --type APPROVAL --request "$r3" "${ab[@]}")"
check "an owner gate waits on the owner" test "$(organism request show "$r3" --json | jq -r '[.waits_on[].member] | join(",")')" = owner
organism wall ack "$g" --status FAILED --by owner >/dev/null
check "a failed wall waits on its sender" test "$(organism request show "$r3" --json | jq -r '[.waits_on[].member] | join(",")')" = root
organism wall ack "$r3" --status COMPLETED --by root --result "Not moved" >/dev/null
check "a finished request waits on nobody" test "$(organism request show "$r3" --json | jq '.waits_on | length')" = 0
check "a finished request leaves the open list" bash -c "! organism request list | grep -q '$r3'"
touch -d '10 days ago' "$g" "walls/owner-to-root/$(sed 's/^req-//' <<<"$r3")_REQUEST.json"
organism prune >/dev/null
check "the trail survives prune" test "$(organism request show "$r3" --json | jq '.walls | length')" = 2
check "list --all still has it" bash -c "organism request list --all | grep -q '$r3'"
check "human view" bash -c "organism request show '$r' | grep -q 'waits on: '"
check_rc "show of an unknown id" 1 organism request show req-2020-01-01T00-00-00Z
echo '{"id":"x","source":"a","target":"b","type":"T","status":"PENDING","created_at":"2026-01-01T00:00:00Z","payload":{},"citations":["F-CT-6"],"anti_binder":{"statement":"a","why_rejected":"b","resurrection_condition":"c"}}' > walls/steward-ops-to-sub-billing/old.json
check "walls written before request ids are still fine" organism wall check
jq '.request="the launch"' walls/steward-ops-to-sub-billing/old.json > w.tmp && mv w.tmp walls/steward-ops-to-sub-billing/old.json
check_rc "a hand-written bad id is reported" 1 organism wall check
done_t
