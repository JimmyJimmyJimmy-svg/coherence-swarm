#!/usr/bin/env bash
# refocus_hook.sh — PreToolUse hook for Claude Code and Grok Build (installed by `organism hooks install`).
#  - Write of a NEW wall file (walls/<a>-to-<b>/*.json) without an "anti_binder" field: denied (F-DRIFT-5, SW-11).
#  - Any other write under walls/: prints the rule ids to cite (F-DRIFT-3).
#  - A Bash call that starts a member (`organism water`): prints the dispatch rule ids (F-CT-7, F-CT-6, F-CT-14).
# Grok names its tools write, search_replace and run_terminal_command; both sets of names are handled.
# Never blocks anything else; always exits 0. Citation strings come from rules/generated/banner.sh (SW-7).
set -u
KIT="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/../.." && pwd)"
RULES_VERSION="?"; RULES_CITE_WALL_WRITE="F-DRIFT-3 + F-DRIFT-5"; RULES_CITE_DISPATCH="F-CT-7 + F-CT-6 + F-CT-14"
# shellcheck source=../../rules/generated/banner.sh
[[ -r "$KIT/rules/generated/banner.sh" ]] && source "$KIT/rules/generated/banner.sh"

INPUT="$(cat 2>/dev/null || true)"
TOOL=""
if [[ "$INPUT" == *'"tool_name"'* ]]; then
  TOOL="${INPUT#*\"tool_name\"}"; TOOL="${TOOL#*\"}"; TOOL="${TOOL%%\"*}"
fi

banner() { printf '=== RULES [%s] cite: %s (%s; full text: %s/theory/FORMULAS.md)\n' "$1" "$2" "$RULES_VERSION" "$KIT" >&2; exit 0; }

case "$TOOL" in
  Write|Edit|write|search_replace)
    FP=""
    if [[ "$INPUT" == *'"file_path"'* ]]; then FP="${INPUT#*\"file_path\"}"; FP="${FP#*\"}"; FP="${FP%%\"*}"; fi
    if [[ "$TOOL" == [Ww]rite && "$FP" =~ /walls/[^/]+-to-[^/]+/[^/]+\.json$ && ! -e "$FP" && "$INPUT" != *anti_binder* ]]; then
      printf '%s\n' '{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"deny","permissionDecisionReason":"F-DRIFT-5: every wall needs \"anti_binder\": {\"statement\", \"why_rejected\", \"resurrection_condition\"}. Add it and write again (or use: organism wall write ...)."}}'
      exit 0
    fi
    [[ "$FP" == */walls/* ]] && banner WALL_WRITE "$RULES_CITE_WALL_WRITE"
    ;;
  Bash|run_terminal_command)
    [[ "$INPUT" == *'organism water'* || "$INPUT" == *'core/water/water.sh'* ]] && banner DISPATCH "$RULES_CITE_DISPATCH"
    ;;
esac
exit 0
