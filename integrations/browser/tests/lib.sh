# shellcheck shell=bash
# tests/lib.sh — shared helpers for the browser tests. Hermetic: the bundled fixture site on 127.0.0.1, temp dirs,
# a private slot pool. No outside network.
# Browser-dependent tests need playwright-core (organism browser setup, or BROWSER_PLAYWRIGHT=<path to a
# playwright-core package>) and Chromium. Without them they print SKIP and pass, unless BROWSER_TESTS_REQUIRED=1
# (then missing Chromium is a FAIL). Set BROWSER_TESTS_REQUIRED=1 on any box that is meant to run browser checks.
set -uo pipefail
B_MOD="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BR="$B_MOD/browser"
T_TMP="$(mktemp -d /tmp/seedling-browser-test.XXXXXX)"
export BROWSER_SLOT_DIR="$T_TMP/slots" BROWSER_REVIEW_LEDGER="$T_TMP/ledger" BROWSER_MIN_FREE_MB=1 BROWSER_SLOT_WAIT=120
unset ORGANISM_ROOT BROWSER_SLOT_HELD
SRV_PID=""
cleanup() { [[ -n "$SRV_PID" ]] && kill "$SRV_PID" 2>/dev/null; rm -rf "$T_TMP"; }
trap cleanup EXIT
T_PASS=0; T_FAIL=0; T_NAME="$(basename "$0")"
pass() { T_PASS=$((T_PASS+1)); printf '  ok   %s\n' "$*"; }
failt() { T_FAIL=$((T_FAIL+1)); printf '  FAIL %s\n' "$*"; }
check_rc() { local d="$1" want="$2"; shift 2; "$@" >"$T_TMP/last.out" 2>&1; local rc=$?
  if [[ $rc == "$want" ]]; then pass "$d"; else failt "$d (rc=$rc want $want)"; sed 's/^/       /' "$T_TMP/last.out" | tail -8; fi; }
has() { local d="$1" f="$2" s="$3"; if grep -qE -- "$s" "$f" 2>/dev/null; then pass "$d"; else failt "$d (no /$s/ in $f)"; fi; }
hasnt() { local d="$1" f="$2" s="$3"; if grep -qE -- "$s" "$f" 2>/dev/null; then failt "$d (found /$s/ in $f)"; else pass "$d"; fi; }
done_t() { printf '%s: %d passed, %d failed\n' "$T_NAME" "$T_PASS" "$T_FAIL"; (( T_FAIL == 0 )); exit $?; }
need_node() { command -v node >/dev/null 2>&1 || { echo "SKIP $T_NAME: node not installed"; exit 0; }; }
# need_browser: exit 0 (SKIP) when Chromium cannot start, unless BROWSER_TESTS_REQUIRED=1
need_browser() {
  need_node
  "$BR" doctor >"$T_TMP/doctor.out" 2>&1; local rc=$?
  if [[ $rc != 0 ]]; then
    if [[ "${BROWSER_TESTS_REQUIRED:-}" == 1 ]]; then echo "FAIL $T_NAME: Chromium not available"; cat "$T_TMP/doctor.out"; exit 1; fi
    echo "SKIP $T_NAME: Chromium not available (organism browser setup; BROWSER_TESTS_REQUIRED=1 makes this a failure)"; exit 0
  fi
}
# start_fixture: start the fixture site on a free port, export BASE
start_fixture() {
  node "$B_MOD/fixtures/serve.mjs" 0 >"$T_TMP/srv.log" 2>&1 & SRV_PID=$!
  for _ in $(seq 1 50); do grep -q 'http://' "$T_TMP/srv.log" 2>/dev/null && break; sleep 0.1; done
  BASE="$(sed -n 's/^fixture site: //p' "$T_TMP/srv.log")"; export BASE
  [[ -n "$BASE" ]] || { echo "fixture site did not start"; cat "$T_TMP/srv.log"; exit 1; }
}
