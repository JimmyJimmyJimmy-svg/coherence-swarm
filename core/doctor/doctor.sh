#!/usr/bin/env bash
# organism doctor — checks that cost nothing and change nothing. Exit 1 if any FAIL (WARN does not fail).
#   tools      bash, jq, python3 (>= 3.8), git, curl, flock, setsid (required); gpg, crontab (optional)
#   pipes      which agent CLIs are installed, and signs that each is logged in (files / keys present; no API call)
#   organism   registry valid (bounds, owns, dirs), charters + AGENTS.md mirrors, rules copies current, hooks current,
#              .env mode 600, URGENT key present, spend limit set, root binder filled in, uncertified members, sensor liveness
#   keys       for each integration: which of its keys are missing from .env (names only, never values)
set -uo pipefail
HERE="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd)"
# shellcheck source=../../lib/common.sh
source "$HERE/../../lib/common.sh"
[[ "${1:-}" == -h || "${1:-}" == --help ]] && { sed -n '2,8p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0; }
PY="python3 -B"; FAILS=0; WARNS=0
ok()   { printf '  ok    %s\n' "$*"; }
warn() { printf '  WARN  %s\n' "$*"; WARNS=$((WARNS+1)); }
fail() { printf '  FAIL  %s\n' "$*"; FAILS=$((FAILS+1)); }

echo "tools"
for c in bash jq python3 git curl flock setsid; do
  command -v "$c" >/dev/null 2>&1 && ok "$c" || fail "$c not found"
done
python3 -c 'import sys; sys.exit(sys.version_info < (3, 8))' 2>/dev/null && ok "python3 >= 3.8" || fail "python3 >= 3.8 needed"
for c in gpg crontab; do command -v "$c" >/dev/null 2>&1 && ok "$c (optional)" || warn "$c not found (optional)"; done

ROOT=""
if ROOT="$(org_root 2>/dev/null)"; then :; else ROOT=""; fi
[[ -z "$ROOT" ]] || ORGANISM_ROOT="$ROOT" $PY "$KIT/core/registry/sessions.py" mark-home 2>/dev/null || true
# same rule as lib/common.sh load_env: a key counts as set when some line gives it a non-empty value (quotes/space trimmed)
envhas() { [[ -n "$ROOT" && -f "$ROOT/.env" ]] && grep -Eq "^[[:space:]]*(export[[:space:]]+)?$1=[[:space:]]*[\"']?[^[:space:]\"']" "$ROOT/.env"; }

envval() {  # envval NAME [default]: the value of a non-secret setting, environment first (never used for keys)
  local v="${!1:-}"
  [[ -n "$v" || -z "$ROOT" || ! -f "$ROOT/.env" ]] || v="$(ORGANISM_ROOT="$ROOT"; load_env; printf '%s' "${!1:-}")"
  printf '%s' "${v:-${2:-}}"
}

echo "pipes (installed / logged in; no API calls)"
pipe_line() {  # name binary auth-description auth-ok
  local name="$1" bin="$2" how="$3" authok="$4"
  if command -v "$bin" >/dev/null 2>&1; then
    if [[ "$authok" == 1 ]]; then ok "$name: $bin found; $how"; else warn "$name: $bin found; not logged in ($how)"; fi
  else
    printf '  --    %s: %s not installed (optional)\n' "$name" "$bin"
  fi
}
a=0; [[ -s "$HOME/.claude/.credentials.json" || -s "$HOME/.claude.json" ]] || envhas ANTHROPIC_API_KEY && a=1
pipe_line claude "${CLAUDE_BIN:-claude}" "login in ~/.claude or ANTHROPIC_API_KEY in .env" $a
a=0; [[ -s "$HOME/.codex/auth.json" ]] && a=1
pipe_line codex "${CODEX_BIN:-codex}" "~/.codex/auth.json (printenv OPENAI_API_KEY | codex login --with-api-key)" $a
a=0; envhas GEMINI_API_KEY || [[ -n "${GEMINI_API_KEY:-}" ]] && a=1
pipe_line gemini "${GEMINI_BIN:-gemini}" "GEMINI_API_KEY in .env" $a
pipe_line antigravity "${AGY_BIN:-agy}" "GEMINI_API_KEY in .env (AGY_AUTH=apikey) or a signed-in account" $a
a=0; envhas XAI_API_KEY || [[ -n "${XAI_API_KEY:-}" ]] && a=1
[[ "$(envval GROK_AUTH)" == account ]] && { a=0; [[ -s "${GROK_HOME:-$HOME/.grok}/auth.json" ]] && a=1; }
pipe_line grok "$(envval GROK_BIN grok)" "XAI_API_KEY in .env, or GROK_AUTH=account after grok login" $a
if command -v "$(envval GROK_BIN grok)" >/dev/null 2>&1; then
  # shellcheck source=../../lib/pipes/grok.sh
  source "$KIT/lib/pipes/grok.sh"; box="$(envval GROK_SANDBOX)"
  why="$(GROK_SANDBOX="$box" check_grok "${ROOT:-/}")" && ok "grok: sandbox ${box:-organism}" || warn "grok: $why"
fi
a=1; pipe_line open "${OPENCODE_BIN:-opencode}" "endpoint from lib/pipes/open_endpoints.json (check: organism water <id> --pipe open --dry-run)" $a

echo "organism"
if [[ -z "$ROOT" ]]; then
  warn "not inside an organism (run: organism init <dir>)"
else
  ok "root: $ROOT"
  kit_rec="$(jq -r '.kit // empty' "$ROOT/.organism/organism.json" 2>/dev/null)"
  [[ "$kit_rec" == "$KIT" ]] && ok "toolkit path matches organism.json" \
    || warn "organism.json records kit $kit_rec but this toolkit is $KIT (moved? run: organism hooks install)"
  out="$($PY "$KIT/core/registry/registry.py" validate 2>&1)" && ok "registry valid" || fail "registry: $(tr '\n' ';' <<<"$out")"
  out="$($PY "$KIT/core/speciate/agents_md.py" --report 2>&1)" && ok "AGENTS.md mirrors" \
    || warn "AGENTS.md: $(grep -v SYMLINK_OK <<<"$out" | tr '\n' ';') (fix: organism agents-md)"
  out="$($PY "$KIT/rules/render.py" check 2>&1)" && ok "rules copies current" || fail "rules: $(grep STALE <<<"$out" | tr '\n' ';') (fix: organism rules render)"
  out="$($PY "$KIT/core/hooks/install.py" install --check 2>&1)" && ok "hooks installed" || fail "hooks stale or missing (fix: organism hooks install)"
  if [[ -f "$ROOT/.env" ]]; then
    m="$(stat -c %a "$ROOT/.env")"; [[ "$m" == 600 ]] && ok ".env mode 600" || fail ".env mode $m (fix: chmod 600 .env)"
  else warn "no .env"; fi
  klen="$(tr -d '[:space:]' < "$ROOT/.organism/urgent_hmac.key" 2>/dev/null | wc -c)"
  (( klen >= 32 )) && ok "URGENT signing key present" || fail "URGENT signing key missing or shorter than 32 characters (.organism/urgent_hmac.key)"
  sp="$($PY "$KIT/core/spend/spend.py" show --json 2>/dev/null)"
  if [[ -z "$sp" ]]; then fail "organism spend show does not answer"
  else
    why="$(jq -r .timers_wait <<<"$sp")"; unk="$(jq -r '[.by_pipe | to_entries[] | select(.value.unknown > 0) | .key] | join(", ")' <<<"$sp")"
    [[ -z "$why" ]] && ok "monthly spend limit set" || warn "$why"
    [[ -z "$unk" ]] || warn "cost not known for sessions on: $unk (organism spend price <pipe> --in N --out N)"
  fi
  al="$($PY "$KIT/core/alerts/alert.py" list --json 2>/dev/null)"
  if [[ -z "$al" ]]; then fail "organism alert list does not answer"
  else
    mapfile -t news < <(jq -r '.[] | select(.level != "quiet") | .title' <<<"$al")
    ((${#news[@]})) || ok "no alert needs you"
    for n in "${news[@]}"; do warn "$n (organism alert list)"; done
    ch="$($PY "$KIT/core/alerts/alert.py" channel)"
    [[ -n "$ch" ]] && ok "alerts are sent to you ($ch)" \
      || warn "alerts are not sent anywhere: set up Telegram or ORGANISM_ALERT_CMD, then organism alert test"
  fi
  grep -q 'REPLACE ME' "$ROOT/CLAUDE.md" 2>/dev/null && warn "root binder not written yet (edit CLAUDE.md and the registry binder)" || ok "root binder set"
  unc="$(jq -r '[.members[] | select(.kind != "root" and .kind != "scout" and .status == "ACTIVE" and (.certification == null))] | map(.id) | join(",")' "$ROOT/.organism/registry.json")"
  [[ -z "$unc" ]] && ok "every member certified" || warn "uncertified members: $unc (organism speciate certify request ...)"
  out="$($PY "$KIT/core/pillars/wall.py" check 2>&1)" && ok "walls well-formed" || warn "$(tail -1 <<<"$out") (organism wall check)"
  for s in walls patches surprises archive; do
    f="$ROOT/$s/state.json"
    if [[ ! -f "$f" ]]; then warn "$s/state.json missing (organism refresh)"
    elif [[ $(( $(date +%s) - $(stat -c %Y "$f") )) -gt 3600 ]]; then warn "$s/state.json older than 1 h (cron not running? organism cron print)"
    else ok "$s/state.json fresh"; fi
  done
  wd="$ROOT/logs/host_watchdog.jsonl"
  if [[ -f "$wd" && $(( $(date +%s) - $(stat -c %Y "$wd") )) -lt 3600 ]]; then ok "host watchdog alive"
  else warn "host watchdog has not run in the last hour (organism cron install --yes)"; fi
  crit="$(jq -r '.open_by_urgency.critical // 0' "$ROOT/surprises/state.json" 2>/dev/null || echo 0)"
  [[ "$crit" == 0 ]] && ok "no open critical surprises" || warn "$crit open critical surprise(s): organism surprise list"
fi

echo "keys (names only)"
if [[ -z "$ROOT" ]]; then
  printf '  --    (inside an organism only)\n'
else
  shopt -s nullglob; any=0
  for ex in "$KIT"/integrations/*/env.example; do
    any=1; name="$(basename "$(dirname "$ex")")"; miss=()
    while IFS= read -r line; do
      [[ "$line" =~ ^[[:space:]]*([A-Z][A-Z0-9_]*)= ]] || continue
      envhas "${BASH_REMATCH[1]}" || miss+=("${BASH_REMATCH[1]}")
    done < "$ex"
    if ((${#miss[@]})); then printf '  --    %s: not set: %s\n' "$name" "${miss[*]}"; else ok "$name: all keys set"; fi
  done
  ((any)) || printf '  --    no integrations installed\n'
fi

echo "doctor: $FAILS fail, $WARNS warn"
(( FAILS == 0 ))
