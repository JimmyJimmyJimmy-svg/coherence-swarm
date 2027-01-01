#!/usr/bin/env bash
# urgency_hook.sh — PreToolUse hook for Claude Code and Grok Build (installed by `organism hooks install`).
# Delivers walls/URGENT_<member-id>.json (or URGENT_all.json) to the member it names: denies this one tool call with the
# signal as the reason, which shows it to the session. The file then moves to walls/consumed/. The answer is JSON on
# stdout, not exit 2 with stderr, and names the file before the text: of a refusal Grok passes on only the first line of
# stderr, or the first 256 characters of the JSON reason.
# Only signals with a valid HMAC (key: .organism/urgent_hmac.key; `organism urgent send` signs) are delivered;
# unsigned or wrongly signed files move to walls/consumed/rejected/ and are logged, never shown.
# Identity: $ORGANISM_MEMBER (set by `organism water`), else the deepest member whose directory holds $PWD.
set -u
cat >/dev/null 2>&1 || true
KIT="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/../.." && pwd)"

root="${ORGANISM_ROOT:-}"
if [[ -z "$root" ]]; then
  d="$(pwd -P)"
  while [[ "$d" != / ]]; do [[ -f "$d/.organism/organism.json" ]] && { root="$d"; break; }; d="$(dirname "$d")"; done
fi
[[ -n "$root" && -d "$root/walls" ]] || exit 0
shopt -s nullglob
files=("$root"/walls/URGENT_*.json)
(( ${#files[@]} )) || exit 0

me="${ORGANISM_MEMBER:-}"
if [[ -z "$me" ]]; then
  me="$(ORGANISM_ROOT="$root" python3 -B "$KIT/core/pillars/urgent.py" whoami 2>/dev/null || true)"
fi
[[ -n "$me" ]] || exit 0

msg=""; where=""; ts="$(date -u +%Y-%m-%dT%H-%M-%SZ)_$$"
mkdir -p "$root/walls/consumed/rejected" 2>/dev/null; mkdir -p "$root/logs" 2>/dev/null   # a scout's sandbox may not write logs/
for f in "${files[@]}"; do
  target="$(basename "$f" .json)"; target="${target#URGENT_}"
  [[ "$target" == "$me" || "$target" == all ]] || continue
  if [[ "$target" == all ]]; then   # a broadcast is delivered once per member: remember it by content hash
    seen="$root/walls/consumed/seen_all/${me}_$(sha256sum "$f" | cut -c1-16)"
    [[ -e "$seen" ]] && continue
  fi
  if (( $(tr -d '[:space:]' < "$root/.organism/urgent_hmac.key" 2>/dev/null | wc -c) < 32 )); then
    mv "$f" "$root/walls/consumed/rejected/${ts}_$(basename "$f")" 2>/dev/null || true
    event=rejected_no_signing_key   # fail closed and say why: the organism's key is missing or short (organism doctor)
  elif ORGANISM_ROOT="$root" python3 -B "$KIT/core/pillars/urgent.py" verify "$f" >/dev/null 2>&1; then
    msg+=$'\n\n'"$(cat "$f")"
    if [[ "$target" == all ]]; then
      mkdir -p "$root/walls/consumed/seen_all"; : > "$seen"   # broadcast stays for the other members
      where+=" $(basename "$f")"
    else
      mv "$f" "$root/walls/consumed/${ts}_$(basename "$f")"
      where+=" consumed/${ts}_$(basename "$f")"
    fi
    event=delivered
  else
    mv "$f" "$root/walls/consumed/rejected/${ts}_$(basename "$f")" 2>/dev/null || true
    event=rejected_bad_signature
  fi
  { printf '{"ts":"%s","event":"%s","member":"%s","file":"%s"}\n' "$(date -u +%FT%TZ)" "$event" "$me" "$(basename "$f")" \
    ; } 2>/dev/null >> "$root/logs/urgent_signals.jsonl" || true
done
[[ -n "$msg" ]] || exit 0
msg="=== URGENT for $me (signature valid) ===
Read it in full and act on it first. In $root/walls:$where$msg"
if jq -cn --arg r "$msg" '{hookSpecificOutput: {hookEventName: "PreToolUse", permissionDecision: "deny", permissionDecisionReason: $r}}'
then exit 0; fi
printf '%s\n' "$msg" >&2   # jq missing or failed: the older form, which Claude Code shows in full
exit 2
