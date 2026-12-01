#!/usr/bin/env bash
# pillars: wall lifecycle + refusals, surprise file/dedupe/triage, patch round trip (apply + rollback), archive,
# refresh dashboards, prune.
source "$(dirname "$0")/lib.sh"
new_org delta
grow_ops >/dev/null
ab=(--anti-binder "do it inline" --why-rejected "not mine to change" --resurrection "owner asks")
w="$(organism wall write --from sub-billing --to steward-ops --type REQUEST --cite "F-CT-10: owner of the path" "${ab[@]}" --message hi)"
check "wall written" test -f "$w"
check "wall has anti_binder" jq -e '.anti_binder.resurrection_condition' "$w"
check_rc "wall without anti_binder refused" 1 organism wall write --from sub-billing --to steward-ops --type X1 --cite F-CT-1
check_rc "wall without citation refused" 1 organism wall write --from sub-billing --to steward-ops --type X1 "${ab[@]}"
check_rc "wall to unknown member refused" 1 organism wall write --from sub-billing --to nobody --type X1 --cite F-CT-1 "${ab[@]}"
check "list --to shows it" bash -c "organism wall list --to steward-ops --status PENDING | grep -q REQUEST"
check "ack ACCEPTED" organism wall ack "$w" --status ACCEPTED --by steward-ops
check_rc "ACCEPTED -> RETRY not allowed" 1 organism wall ack "$w" --status RETRY
check "ack FAILED" organism wall ack "$w" --status FAILED
for i in 1 2 3; do organism wall ack "$w" --status RETRY >/dev/null; organism wall ack "$w" --status FAILED >/dev/null; done
check_rc "4th retry refused" 1 organism wall ack "$w" --status RETRY
check "escalate" organism wall ack "$w" --status ESCALATED
check "history has every transition" test "$(jq '.history | length' "$w")" -ge 9
check "wall check clean" organism wall check
echo '{"id":"x","source":"a","target":"b","type":"T","status":"PENDING","created_at":"2026-01-01T00:00:00Z","payload":{}}' > walls/steward-ops-to-sub-billing/bad.json
check_rc "wall check finds a malformed wall" 1 organism wall check
rm walls/steward-ops-to-sub-billing/bad.json
# surprises
s="$(organism surprise file --originator sub-billing --direction "invoice API returns a new field" --urgency elevated --affects sub-billing --anti-binder "ignore the field" --key api-field)"
check "surprise filed" test -f "$s"
s2="$(organism surprise file --originator sub-billing --direction "invoice API returns a new field again" --urgency critical --affects sub-billing --anti-binder "ignore the field" --key api-field)"
check "same key updates the open surprise" test "$s" = "$s2"
check "count raised and urgency escalated" test "$(jq -r '"\(.count) \(.urgency)"' "$s")" = "2 critical"
check "list orders critical first" bash -c "organism surprise list | head -1 | grep -q critical"
check "triage ACKNOWLEDGED" organism surprise triage "$s" --status ACKNOWLEDGED --by steward-ops
check "triage INTEGRATED" organism surprise triage "$s" --status INTEGRATED --by steward-ops
check_rc "INTEGRATED is final" 1 organism surprise triage "$s" --status DEFERRED
# patches: sub-billing changes a file owned by sub-support
tgt=stewards/ops/sub-roots/sub-support
printf 'line one\n' > "$tgt/notes.txt"
cp "$tgt/notes.txt" "$T_TMP/a.txt"; printf 'line one\nline two\n' > "$T_TMP/b.txt"
b="$(organism patch create --from sub-billing --to sub-support --desc add-line --target-base "$tgt" --gate "grep -q 'line two' notes.txt" "${ab[@]}")"
(cd "$T_TMP" && diff -u a.txt b.txt | sed 's#^--- a.txt.*#--- a/notes.txt#; s#^+++ b.txt.*#+++ b/notes.txt#') > "$b/change.patch"
mkdir -p "$b/new_files/docs"; echo "new doc" > "$b/new_files/docs/README.txt"
jq '.payload.patch_files=["change.patch"]' "$b/manifest.json" > m.tmp && mv m.tmp "$b/manifest.json"
check "patch dry-run ok" organism patch apply "$b" --dry-run
check "patch dry-run changed nothing" test "$(cat $tgt/notes.txt)" = "line one"
check "patch apply" organism patch apply "$b"
check "patched file changed" grep -q 'line two' "$tgt/notes.txt"
check "new file copied" test -f "$tgt/docs/README.txt"
check "bundle moved to applied" bash -c 'ls -d patches/applied/*_add-line'
check "outcome wall to the source" bash -c 'ls walls/sub-support-to-sub-billing/*_PATCH_APPLIED.json'
# failing gate -> rollback
b2="$(organism patch create --from sub-billing --to sub-support --desc bad-gate --target-base "$tgt" --gate "false" "${ab[@]}")"
mkdir -p "$b2/new_files"; echo x > "$b2/new_files/extra.txt"
check_rc "patch with failing gate rejected" 1 organism patch apply "$b2"
check "rollback removed the new file" test ! -e "$tgt/extra.txt"
check "bundle moved to rejected" bash -c 'ls -d patches/rejected/*_bad-gate'
check "patch list --all shows both" bash -c "organism patch list --all | grep -c -E \"APPLIED|REJECTED\" | grep -qx 2"
# archive
check "archive snapshots every CANON.md" bash -c '[ "$(organism archive | tail -1)" = "archive: 4 snapshot(s)" ]'
check "archive is idempotent" bash -c '[ "$(organism archive | tail -1)" = "archive: 0 snapshot(s)" ]'
echo "- F-CT-12 finding" >> "$tgt/CANON.md"
check "changed canon snapshotted" bash -c '[ "$(organism archive | tail -1)" = "archive: 1 snapshot(s)" ]'
check "index has citation delta" bash -c 'tail -1 archive/index.jsonl | jq -e ".rule_citation_delta >= 1"'
# dashboards
check "refresh" organism refresh
check "walls dashboard counts" jq -e '.total >= 5 and (.channels | length) >= 3' walls/state.json
check "surprises dashboard" jq -e '.open == 0 and .integrated_7d >= 1' surprises/state.json
check "patches dashboard" jq -e '.by_status.APPLIED == 1 and .by_status.REJECTED == 1' patches/state.json
check "archive dashboard" jq -e '.members["sub-support"].snapshot_count == 2' archive/state.json
# prune
touch -d '10 days ago' "$w"
organism wall ack "$w" --status COMPLETED >/dev/null; touch -d '10 days ago' "$w"
check "prune dry-run lists it" bash -c "organism prune --dry-run | grep -q 'would move'"
check "prune moves it" organism prune
check "pruned wall kept under .pruned" bash -c "ls walls/.pruned/*/sub-billing-to-steward-ops/"
done_t
