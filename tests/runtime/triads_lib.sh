# shared by the tests of organism triad: one organism, a request, and the helpers. The stand-in agent plays the scouts (play.py).
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
new_org alpha; organism speciate steward ops --binder "Keep it running." >/dev/null
export HOME="$T_TMP/h" CODEX_HOME="$T_TMP/codex" ORGANISM_SPEND_POLL_S=0.2 ORGANISM_MAX_SESSIONS=12
export ANTHROPIC_API_KEY=test-only GEMINI_API_KEY=test-only XAI_API_KEY=test-only; mkdir -p "$HOME" "$CODEX_HOME"; echo '{"OPENAI_API_KEY":"x"}' > "$CODEX_HOME/auth.json"
# Laps after the first are started unattended (by a meter or cron), so like any timer they need a monthly limit, and
# under a limit the pipes that do not say their cost need a price.
organism spend limit --month 1000 >/dev/null
for p in codex grok gemini antigravity; do organism spend price $p --in 1 --out 1 >/dev/null; done
R="$(organism request open "Should we rent out tents?")"
Q=(--request "$R" --question "Should we rent out tents too?" --side "What campers do" --side "What it costs" --side "What can go wrong")
CCG=(--pipe claude --pipe codex --pipe grok)
play() { mkdir -p "$T_TMP/$1"; cat > "$T_TMP/$1/play.json"; export STUB_PLAY="$T_TMP/$1/play.json"; }
T() { jq -e "$2" "triads/$1/triad.json"; }
is() { T "$1" "$2" >/dev/null 2>&1; }
wait_for() { local i; for i in $(seq 150); do is "$1" "${2:-.status == \"back\"}" && return 0; sleep 0.1; done; return 1; }
v() { organism triad show "$1" --json | jq -r "$2"; }
ends() { wait_for "$1"; }
SAME='"a":[{"findings":[["A laundry cleans a tent cheaply","file"]]}],"b":[{"findings":[["Cleaning a tent is cheap in town","file"]]}]'
AGREE='{"agreed":[["Cleaning is cheap",{"A laundry cleans":"cleans a tent cheaply","Cleaning a tent":"a tent is cheap"}]]}'

