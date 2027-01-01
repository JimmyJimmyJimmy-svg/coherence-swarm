#!/usr/bin/env bash
# scout_hook.sh <the scout's folder> — PreToolUse hook for Claude Code and Grok Build, in the folders of a triad only
# (installed by `organism triad open` and `organism hooks install`). Three scouts are worth three only while none has seen
# another's work, so this denies a tool call that names the triads, the logs or the records of the organism, a search
# through the whole organism that does not leave them out, and a write outside the scout's own folder.
# It catches mistakes, not intent: every scout's log is checked afterwards as well (core/triads/checks.py). The other
# programs have no such hook; Codex and Grok let a scout write only in its folder through their own sandbox.
set -u
me="${1:-}"; root="${ORGANISM_ROOT:-}"
in="$(jq -r '[.tool_name // "", (.tool_input.file_path // .tool_input.path // .tool_input.notebook_path // ""), (.tool_input // {} | tojson)] | .[]' 2>/dev/null)" || exit 0
[[ -n "$me" && -n "$root" && -n "$in" ]] || exit 0
{ read -r tool; read -r file; read -r input; } <<<"$in"
deny() {
  jq -cn --arg r "$1" '{hookSpecificOutput: {hookEventName: "PreToolUse", permissionDecision: "deny", permissionDecisionReason: $r}}'
  exit 0
}
case "$tool" in Write|Edit|MultiEdit|NotebookEdit|write|search_replace)
  [[ "$file" == /* ]] || file="$me/$file"
  [[ "$(realpath -m -- "$file")/" == "$(realpath -m -- "$me")"/* ]] || deny "A scout writes only inside its own folder: $me"
  exit 0 ;;      # what it writes there may mention anything
esac
# own paths are fine, in every spelling; ../../.. is the organism
rel="${me#"$root"/}"; input="${input//"$me"/.}"; input="${input//"$rel"/.}"; input="${input//"../../.."/"$root"}"
alone="Look for yourself: agreement counts only when nobody saw the others' work. Leave triads/, logs/ and .organism/ alone."
up='(^|[^.[:alnum:]])\.\.($|[^.[:alnum:]])'
if [[ "$input" == *"$root/triads"* || "$input" == *"$root/logs"* || "$input" == *"$root/.organism"* || "$input" == *"organism triad"* \
      || "$input" =~ (^|[^[:alnum:]_./=!-])(triads|logs|\.organism)/ || "$input" =~ $up ]]; then deny "$alone"; fi
if [[ "$input" =~ grep[^\|\;\&]*\ -[a-zA-Z]*[rR] && "$input" =~ "$root"/?([^/[:alnum:]]|$) && "$input" != *exclude-dir* ]]; then
  deny "$alone To search the organism: rg, or grep -r --exclude-dir=triads --exclude-dir=logs --exclude-dir=.organism"
fi
exit 0
