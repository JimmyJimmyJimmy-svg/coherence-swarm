#!/usr/bin/env bash
# rules: one source, drift detection (charter + KIT copy); hooks: install merge, refocus gate, signed URGENT delivery.
source "$(dirname "$0")/lib.sh"
new_org eps
grow_ops >/dev/null
check "rules check OK" organism rules check
c=stewards/ops/CLAUDE.md
sed -i 's/F-CT-12   SENSORY-GROUND-TRUTH/F-CT-12   EDITED-BY-HAND/' "$c"
check_rc "hand-edited charter block detected" 1 organism rules check
check "rules render refreshes charters" organism rules render
check "rules check OK again" organism rules check
check "charter text outside the block kept" grep -q 'steward charter' "$c"
# KIT drift: on a copy of the rules folder, so the toolkit itself is never written
mkdir -p "$T_TMP/kitcopy/theory" && cp -r "$T_KIT/rules" "$T_TMP/kitcopy/" && cp "$T_KIT/theory/FORMULAS.md" "$T_TMP/kitcopy/theory/"
(unset ORGANISM_ROOT; cd "$T_TMP" && python3 -B kitcopy/rules/render.py check >/dev/null) && pass "kit copy starts clean" || failt "kit copy starts clean"
jq '.rows[0].line = "changed wording"' "$T_TMP/kitcopy/rules/source.json" > "$T_TMP/s.json" && mv "$T_TMP/s.json" "$T_TMP/kitcopy/rules/source.json"
(unset ORGANISM_ROOT; cd "$T_TMP" && python3 -B kitcopy/rules/render.py check >/dev/null); rc=$?
check "source edit without render detected" test $rc = 1
(unset ORGANISM_ROOT; cd "$T_TMP" && python3 -B kitcopy/rules/render.py render --kit >/dev/null && python3 -B kitcopy/rules/render.py check >/dev/null) \
  && pass "render --kit fixes the copy" || failt "render --kit fixes the copy"
check "standing block in prompt has the version" bash -c "organism water sub-billing --task t --dry-run | grep -q 'rules v1 sha256'"
# hooks install keeps other settings
jq '. + {"model":"keep-me"} | .hooks.PreToolUse += [{"matcher":"Read","hooks":[{"type":"command","command":"echo mine"}]}]' \
  .claude/settings.json > s.tmp && mv s.tmp .claude/settings.json
check "hooks install" organism hooks install
check "other settings kept" jq -e '.model == "keep-me"' .claude/settings.json
check "other hooks kept" jq -e '[.hooks.PreToolUse[] | select(.matcher=="Read")] | length == 1' .claude/settings.json
check "no duplicate toolkit hooks" jq -e '[.hooks.PreToolUse[] | select(.matcher=="*")] | length == 1' .claude/settings.json
# refocus hook
H="$T_KIT/core/hooks"
newwall="$PWD/walls/sub-billing-to-steward-ops/new.json"
out="$(printf '{"tool_name":"Write","tool_input":{"file_path":"%s","content":"{}"}}' "$newwall" | bash "$H/refocus_hook.sh" 2>/dev/null)"
check "new wall without anti_binder denied" contains "$out" '"permissionDecision":"deny"'
out="$(printf '{"tool_name":"Write","tool_input":{"file_path":"%s","content":"{\\"anti_binder\\":{}}"}}' "$newwall" | bash "$H/refocus_hook.sh" 2>&1)"
check_not "wall with anti_binder allowed" contains "$out" deny
check "wall write gets the citation banner" contains "$out" "RULES [WALL_WRITE]"
out="$(printf '{"tool_name":"Bash","tool_input":{"command":"organism water sub-billing --task x"}}' | bash "$H/refocus_hook.sh" 2>&1)"
check "dispatch banner" contains "$out" "RULES [DISPATCH]"
# the same, under the names Grok Build gives its tools
out="$(printf '{"tool_name":"write","tool_input":{"file_path":"%s","content":"{}"}}' "$newwall" | bash "$H/refocus_hook.sh" 2>/dev/null)"
check "grok: new wall without anti_binder denied" contains "$out" '"permissionDecision":"deny"'
out="$(printf '{"tool_name":"search_replace","tool_input":{"file_path":"%s"}}' "$newwall" | bash "$H/refocus_hook.sh" 2>&1)"
check "grok: wall edit gets the citation banner" contains "$out" "RULES [WALL_WRITE]"
out="$(printf '{"tool_name":"run_terminal_command","tool_input":{"command":"organism water sub-billing --task x"}}' | bash "$H/refocus_hook.sh" 2>&1)"
check "grok: dispatch banner" contains "$out" "RULES [DISPATCH]"
# urgency hook: signed delivery, forged rejection, broadcast once
check "urgent send" organism urgent send sub-billing --message "stop invoicing" --from steward-ops
check "signature verifies" organism urgent verify walls/URGENT_sub-billing.json
out="$(cd stewards/ops/sub-roots/sub-billing && echo '{}' | ORGANISM_MEMBER= bash "$H/urgency_hook.sh" 2>/dev/null)"; rc=$?
check "hook answers in JSON, exit 0" test $rc = 0
check "hook denies the call" jq -e '.hookSpecificOutput | .hookEventName == "PreToolUse" and .permissionDecision == "deny"' <<<"$out"
why="$(jq -r .hookSpecificOutput.permissionDecisionReason <<<"$out")"
check "hook shows the message" contains "$why" "stop invoicing"
said="$(sed -n 's/.* In \(.*\/walls\): \(.*\)$/\1\/\2/p' <<<"$why")"
check "the first lines name the file that holds it" grep -q "stop invoicing" "$said"
check "within the 256 characters Grok passes on (any root up to 90)" test $(( $(head -2 <<<"$why" | wc -c) - ${#PWD} + 90 )) -le 256
check "delivered file moved to consumed" test ! -e walls/URGENT_sub-billing.json
out="$(echo '{}' | ORGANISM_MEMBER=sub-billing bash "$H/urgency_hook.sh" 2>&1)"; rc=$?
check "nothing pending -> exit 0" test $rc = 0
organism urgent send sub-support --message "real" >/dev/null
jq '.message = "forged"' walls/URGENT_sub-support.json > f.tmp && mv f.tmp walls/URGENT_sub-support.json
check_rc "forged signal fails verify" 1 organism urgent verify walls/URGENT_sub-support.json
out="$(echo '{}' | ORGANISM_MEMBER=sub-support bash "$H/urgency_hook.sh" 2>&1)"; rc=$?
check "forged signal not delivered" test $rc = 0
check "forged signal set aside" bash -c 'ls walls/consumed/rejected/*URGENT_sub-support.json'
organism urgent send sub-billing --message "other member's" >/dev/null
out="$(echo '{}' | ORGANISM_MEMBER=sub-support bash "$H/urgency_hook.sh" 2>&1)"; rc=$?
check "another member's signal ignored" test $rc = 0
check "and left in place" test -e walls/URGENT_sub-billing.json
organism urgent send sub-support --message "logs cannot be written" >/dev/null
mv logs "$T_TMP/logs.kept"; : > logs     # as in a scout's sandbox: logs/ cannot be written
out="$(echo '{}' | ORGANISM_MEMBER=sub-support bash "$H/urgency_hook.sh" 2>"$T_TMP/hook.err")"
rm -f logs; mv "$T_TMP/logs.kept" logs
check "delivered where logs/ cannot be written" contains "$out" "logs cannot be written"
check "and quietly: no error for the session to read" test ! -s "$T_TMP/hook.err"
organism urgent send all --message "everyone read this" >/dev/null
check "broadcast delivered to sub-support" bash -c "echo '{}' | ORGANISM_MEMBER=sub-support bash $H/urgency_hook.sh | grep -q 'everyone read this'"
check "broadcast not repeated to sub-support" bash -c "[ -z \"\$(echo '{}' | ORGANISM_MEMBER=sub-support bash $H/urgency_hook.sh)\" ]"
mkdir "$T_TMP/nojq" && printf '#!/bin/sh\nexit 1\n' > "$T_TMP/nojq/jq" && chmod +x "$T_TMP/nojq/jq"
out="$(echo '{}' | PATH="$T_TMP/nojq:$PATH" ORGANISM_MEMBER=sub-billing bash "$H/urgency_hook.sh" 2>&1)"; rc=$?
check "jq broken: still delivered, the older way" bash -c "[ $rc = 2 ] && grep -q \"other member's\" <<<\"\$1\"" _ "$out"
check_rc "wind-down flag" 0 organism urgent send steward-ops --message "close now" --wind-down
check "wind-down action recorded" jq -e '.action == "WIND_DOWN"' walls/URGENT_steward-ops.json
done_t
