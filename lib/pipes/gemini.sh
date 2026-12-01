# shellcheck shell=bash
# lib/pipes/gemini.sh — Gemini CLI (`gemini -p`). Sourced by core/water/water.sh.
# build_cmd_gemini <model> <prompt> <organism_root>  -> DISPATCH_CMD, DISPATCH_KEYS
#   model: forwarded as -m <m> only for gemini-* names; otherwise the CLI's default.
#   Headless: --skip-trust avoids the trusted-workspace prompt; --approval-mode yolo runs tools without asking
#   (parity with the other pipes); --include-directories adds the organism root. Auth: GEMINI_API_KEY (from .env).
#   Output: one JSON event per line (-o stream-json). One-shot: no session resume.
build_cmd_gemini() {
  local model="$1" prompt="$2" root="$3"
  DISPATCH_KEYS=(GEMINI_API_KEY)
  DISPATCH_CMD=("${GEMINI_BIN:-gemini}" --skip-trust --approval-mode yolo --include-directories "$root")
  case "$model" in gemini-*) DISPATCH_CMD+=(-m "$model") ;; esac
  DISPATCH_CMD+=(-o stream-json -p "$prompt")
}
