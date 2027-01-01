# shellcheck shell=bash
# lib/pipes/antigravity.sh — Google Antigravity CLI (`agy`, proprietary; install it yourself). Sourced by water.sh.
# build_cmd_antigravity <model> <prompt> <organism_root>  -> DISPATCH_CMD, DISPATCH_KEYS
#   model: forwarded as --model only for gemini-* names (list: `agy models`); else $AGY_MODEL; else agy's default.
#   Auth (AGY_AUTH): apikey (default) = GEMINI_API_KEY from .env with modelProvider=gemini passed per session via
#   --settings (never saved); account = the Google account you signed in with once interactively.
#   AGY_CLI_DISABLE_AUTO_UPDATE=1 keeps a pinned binary from replacing itself.
#   agy truncates each auto-loaded rules file at 24,000 bytes, so the prompt starts with an instruction to read the
#   charters in full with the file tool. Output: JSON per line (stream-json). One-shot: no session resume.
build_cmd_antigravity() {
  local model="$1" prompt="$2" root="$3" m=""
  local auth="${AGY_AUTH:-apikey}"
  case "$model" in gemini-*) m="$model" ;; esac
  [[ -z "$m" ]] && m="${AGY_MODEL:-}"
  DISPATCH_CMD=(env AGY_CLI_DISABLE_AUTO_UPDATE=1)
  case "$auth" in
    apikey)  DISPATCH_KEYS=(GEMINI_API_KEY); DISPATCH_CMD+=("${AGY_BIN:-agy}" --settings '{"modelProvider":"gemini"}') ;;
    account) DISPATCH_KEYS=(); DISPATCH_CMD=(env -u GEMINI_API_KEY -u GOOGLE_API_KEY AGY_CLI_DISABLE_AUTO_UPDATE=1 "${AGY_BIN:-agy}") ;;
    *) echo "[organism] error: AGY_AUTH='$auth' (use apikey or account)" >&2; return 1 ;;
  esac
  DISPATCH_CMD+=(--dangerously-skip-permissions --output-format stream-json --add-dir "$root")
  [[ -n "$m" ]] && DISPATCH_CMD+=(--model "$m"); DISPATCH_MODEL="$m"
  local pre="Before acting, read the charter files named in READING ORDER below in full with your file-read tool; your rules loader cuts files over 24 KB, so do not rely on the auto-loaded copy.

"
  DISPATCH_CMD+=(-p "${pre}${prompt}")
}
