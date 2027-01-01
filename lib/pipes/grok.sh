# shellcheck shell=bash
# lib/pipes/grok.sh — xAI Grok Build (`grok`, Apache-2.0). Sourced by core/water/water.sh.
# build_cmd_grok <model> <prompt> <organism_root> [resume_session_id]  -> DISPATCH_CMD, DISPATCH_KEYS, DISPATCH_SANDBOXED
#   model: passed as -m only for grok-* names; otherwise the CLI's default.
#   Auth (GROK_AUTH): apikey (default) = XAI_API_KEY from .env, with a Grok home of its own in .organism/grok (never in
#   git), because a saved login in ~/.grok would otherwise win over the key; account = the login from `grok login`.
#   --trust: without it Grok treats the organism as an unknown folder and loads neither the charters nor the hooks.
#   --sandbox (GROK_SANDBOX): `organism` (default) reads everywhere and writes only in the organism, the Grok home and
#   temp; prepare_grok writes that profile. It needs bubblewrap on Linux. `off` = no sandbox, like the claude pipe; any
#   other name is a profile you defined. Members it starts go through core/water/starter.py, outside the sandbox. The
#   sandbox keeps a session from damaging the rest of the machine by mistake; it does not separate members. It limits
#   writes, not reads: a session reads whatever your user can, .env and the signing keys included. A scout writes only in
#   its own folder and walls/ (where the URGENT hook moves what it delivers), not in logs/, which holds the logs its cost
#   is read from; with walls/ and the key it could still sign an URGENT signal.
#   --add-dir is not passed: Grok refuses it. --no-memory keeps one member's notes out of another's sessions.
#   Output: one JSON object per line (streaming-json); the last line has the session id, for --resume.
build_cmd_grok() {
  local model="$1" prompt="$2" root="$3" resume="${4:-}" box="${GROK_SANDBOX:-organism}"
  DISPATCH_KEYS=(); DISPATCH_CMD=(env)
  case "${GROK_AUTH:-apikey}" in
    apikey)  DISPATCH_KEYS=(XAI_API_KEY); DISPATCH_CMD+=("GROK_HOME=$root/.organism/grok") ;;
    account) DISPATCH_CMD+=(-u XAI_API_KEY -u GROK_CODE_XAI_API_KEY) ;;
    *) echo "[organism] error: GROK_AUTH='$GROK_AUTH' (use apikey or account)" >&2; return 1 ;;
  esac
  [[ "$box" == off ]] || DISPATCH_SANDBOXED=1
  DISPATCH_CMD+=(GROK_DISABLE_AUTOUPDATER=1 "${GROK_BIN:-grok}" --trust --always-approve
    --sandbox "$box" --no-memory --output-format streaming-json)
  case "$model" in grok-*) DISPATCH_CMD+=(-m "$model") ;; esac
  [[ -n "$resume" ]] && DISPATCH_CMD+=(-r "$resume")
  DISPATCH_CMD+=(-p "$prompt")
}
# prepare_grok <organism_root> <member_dir> [where it may write; default the organism]: before a real start; prints the reason if the pipe cannot start.
prepare_grok() {
  local home="$1/.organism/grok" box="$2/.grok" may
  may="$(jq -cn --arg p "$(readlink -f "${3:-$1}")" --arg r "$(readlink -f "$1")" \
    'if $p == $r then [$p] else [$p, $r + "/walls"] end')"     # a scout; the URGENT hook moves signals in walls/
  check_grok "$1" || return 1
  if [[ "${GROK_AUTH:-apikey}" == apikey ]]; then   # holds sessions, perhaps a login: private, and never in git
    mkdir -p "$home" && chmod 700 "$home" && printf '*\n' > "$home/.gitignore" || return 1
  fi
  [[ "${GROK_SANDBOX:-organism}" == organism ]] || return 0
  mkdir -p "$box" && printf '*\n' > "$box/.gitignore" && printf \
    '# Written by organism water before every start; changes are lost.\n[profiles.organism]\nextends = "workspace"\nread_write = %s\n' \
    "$may" | atomic_write "$box/sandbox.toml"
}
# check_grok <organism_root>: what would keep a real start from working (also for organism doctor; changes nothing).
check_grok() {
  [[ "${GROK_SANDBOX:-organism}" == off ]] && return 0
  if [[ "$(uname -s)" == Linux ]] && ! bwrap --ro-bind / / true >/dev/null 2>&1; then
    command -v bwrap >/dev/null 2>&1 && echo "bubblewrap (bwrap) is installed but cannot start here (are user namespaces allowed?)" \
      || echo "Grok's sandbox needs bubblewrap: install the package 'bubblewrap', or set GROK_SANDBOX=off to run without a sandbox"
    return 1
  fi
  if [[ "$(readlink -f "$1")" == *[][*?]* ]]; then
    echo "Grok's sandbox cannot allow a folder with [ ] * or ? in its path: $1"; return 1
  fi
}
