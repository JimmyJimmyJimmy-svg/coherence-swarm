#!/usr/bin/env bash
# organism water <member-id> --task "..." | --task-file F  [--pipe P] [--model M] [--resume SID]
#                [--request ID|none] [--dry-run] [--wait] [--force] [--no-rules]
#
# Starts one agent session for a registered member: the one launch gate for every pipe.
#   pipe   --pipe > $ORGANISM_PIPE_OVERRIDE (failover switch) > the member's registry `pipe` (claude | codex | gemini |
#          antigravity | grok | open | open:<endpoint>). A member with "pipe_locked": true keeps its pipe under an override
#          unless ORGANISM_PIPE_FAILOVER_ACK=owner.
#   model  --model > the member's registry `model` > the pipe CLI's default. Each adapter forwards only names in its
#          own namespace (lib/pipes/*.sh).
#   prompt identity + reading order + channels + canon pre-flight + standing rules + task (core/water/prompt.py).
#   --dry-run   print the exact command (prompt included) and working directory; start nothing; load no keys.
#   --wait      stay in the foreground until the session exits and return its exit code (default: background).
#   --force     stop a live session of the same member first (TERM, then KILL after 10 s).
#   --resume    continue an existing session (claude and grok pipes only).
#   --request   the owner's request this session works on (organism request); default: the one the calling session has.
#               The session gets it as $ORGANISM_REQUEST, so the walls, loops and sessions it starts carry it too.
# Gates before a real start: one live session per member (exit 2), at most $ORGANISM_MAX_SESSIONS live sessions in
# the organism (default 4; exit 4), at least $ORGANISM_MIN_FREE_MB MB of free memory (default 500; exit 3), and room in
# the spend limits (organism spend; exit 5). A session whose spend record cannot be written is stopped at once (exit 6).
# Real runs log to logs/<member>-<stamp>.jsonl, register in .organism/run/active.json and append one line to
# logs/water_audit.jsonl (no prompt text, no key values). Only the keys the pipe needs are exported from .env.
set -euo pipefail
HERE="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd)"
# shellcheck source=../../lib/common.sh
source "$HERE/../../lib/common.sh"
PY="python3 -B"

usage() { sed -n '2,22p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; }
[[ $# -eq 0 || "$1" == -h || "$1" == --help ]] && { usage; [[ $# -eq 0 ]] && exit 2; exit 0; }

ARGS=("$@"); MEMBER="$1"; shift
TASK=""; TASK_FILE=""; PIPE_ARG=""; MODEL_ARG=""; RESUME=""; REQ_ARG=""; DRY=0; WAIT=0; FORCE=0; NORULES=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --task) TASK="$2"; shift 2 ;;
    --task-file) TASK_FILE="$2"; shift 2 ;;
    --pipe) PIPE_ARG="$2"; shift 2 ;;
    --model) MODEL_ARG="$2"; shift 2 ;;
    --resume) RESUME="$2"; shift 2 ;;
    --request) REQ_ARG="$2"; shift 2 ;;
    --dry-run) DRY=1; shift ;;
    --wait) WAIT=1; shift ;;
    --force) FORCE=1; shift ;;
    --no-rules) NORULES="--no-rules"; shift ;;
    -h|--help) usage; exit 0 ;;
    *) die "unknown argument: ${1} (see organism water --help)" 2 ;;
  esac
done
[[ -n "$TASK" || -n "$TASK_FILE" ]] || die "--task or --task-file is required" 2

if [[ -n "${ORGANISM_STARTER:-}" && "$DRY" -eq 0 ]]; then   # inside a sandbox: the start happens outside it
  exec $PY "$HERE/starter.py" ask "$ORGANISM_STARTER" "${ARGS[@]}"
fi

ROOT="$(org_root)"; export ORGANISM_ROOT="$ROOT"
REGPY="$KIT/core/registry/registry.py"
mjson="$($PY "$REGPY" get "$MEMBER")" || exit 1
mget() { jq -r "$1 // empty" <<<"$mjson"; }
MDIR="$ROOT/$(mget .dir)"; MSTATUS="$(mget .status)"; MPIPE="$(mget .pipe)"; MMODEL="$(mget .model)"
LOCKED="$(mget .pipe_locked)"
MKIND="$(mget .kind)"
if [[ "$DRY" -eq 0 ]]; then   # by $ORGANISM_MEMBER, and by the process tree, so that unsetting the variable does not hide it
  for who in "${ORGANISM_MEMBER:-}" "$($PY "$KIT/core/registry/sessions.py" caller 2>/dev/null)"; do
    if [[ -n "$who" && "$($PY "$REGPY" get "$who" kind 2>/dev/null)" == scout ]]; then
      die "a scout starts nobody: it looks into one question and ends"
    fi
  done
fi
[[ "$MSTATUS" == RETIRED ]] && die "member $MEMBER is RETIRED"
[[ -d "$MDIR" ]] || die "member directory missing: $MDIR"

REQUEST="$($PY "$KIT/core/pillars/request.py" pick "$REQ_ARG")" || exit 1

# Non-secret pipe settings may live in .env; read only these names (existing environment wins).
envsel() {  # print NAME\0VALUE\0 for each requested name present in the environment or .env (values never echoed)
  $PY - "$ROOT/.env" "$@" <<'PY'
import os, re, sys
f, names = sys.argv[1], sys.argv[2:]
envf = {}
try:
    for l in open(f):
        m = re.match(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)=(.*)$", l.rstrip("\n"))
        if m:
            v = m[2].strip()
            if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'": v = v[1:-1]
            if v: envf[m[1]] = v    # last non-empty wins; empty = unset (same rule as lib/common.sh)
except OSError:
    pass
for n in names:
    v = os.environ.get(n) or envf.get(n)
    if v:
        sys.stdout.write(f"{n}\0{v}\0")
PY
}
export_from_env() { local k v; while IFS= read -r -d '' k && IFS= read -r -d '' v; do export "$k=$v"; done < <(envsel "$@"); }
export_from_env CLAUDE_USE_SUBSCRIPTION CLAUDE_BIN CODEX_BIN GEMINI_BIN AGY_BIN AGY_AUTH AGY_MODEL GROK_BIN \
  GROK_AUTH GROK_SANDBOX OPENCODE_BIN OPEN_PIPE_ENDPOINT ORGANISM_MAX_SESSIONS ORGANISM_MIN_FREE_MB

PIPE="${PIPE_ARG:-${ORGANISM_PIPE_OVERRIDE:-$MPIPE}}"; PIPE="${PIPE:-claude}"
if [[ -z "$PIPE_ARG" && -n "${ORGANISM_PIPE_OVERRIDE:-}" && "$LOCKED" == true && "$PIPE" != "$MPIPE" \
      && "${ORGANISM_PIPE_FAILOVER_ACK:-}" != owner ]]; then
  log "$MEMBER is pipe_locked to $MPIPE; ignoring ORGANISM_PIPE_OVERRIDE=$ORGANISM_PIPE_OVERRIDE (set ORGANISM_PIPE_FAILOVER_ACK=owner to override)"
  PIPE="$MPIPE"
fi
BASE="${PIPE%%:*}"; ENDPOINT=""; [[ "$PIPE" == *:* ]] && ENDPOINT="${PIPE#*:}"
case "$BASE" in claude|codex|gemini|antigravity|grok|open) ;; *) die "unknown pipe '$PIPE'" 2 ;; esac
[[ -n "$ENDPOINT" && "$BASE" != open ]] && die "only the open pipe takes an endpoint suffix (got '$PIPE')" 2
[[ -n "$RESUME" && "$BASE" != claude && "$BASE" != grok ]] && die "--resume works on the claude and grok pipes only" 2
MODEL="${MODEL_ARG:-$MMODEL}"

TMPD="$(mktemp -d)"; trap 'rm -rf "$TMPD"' EXIT
if [[ -n "$TASK_FILE" ]]; then cp "$TASK_FILE" "$TMPD/task"; else printf '%s' "$TASK" > "$TMPD/task"; fi
if [[ -n "$RESUME" ]]; then PROMPT="$(cat "$TMPD/task")"
else PROMPT="$($PY "$HERE/prompt.py" "$MEMBER" "$TMPD/task" $NORULES ${REQUEST:+--request "$REQUEST"})"; fi

# shellcheck source=/dev/null
source "$KIT/lib/pipes/$BASE.sh"
WRITES="$ROOT"; [[ "$MKIND" == scout ]] && WRITES="$MDIR"     # where the pipes that have a sandbox let it write
DISPATCH_CMD=(); DISPATCH_KEYS=(); DISPATCH_SANDBOXED=0; DISPATCH_MODEL=""; DISPATCH_URL=""   # set by the pipe
case "$BASE" in
  claude|grok) "build_cmd_$BASE" "$MODEL" "$PROMPT" "$ROOT" "$RESUME" || exit 1 ;;
  open)        build_cmd_open "$MODEL" "$PROMPT" "$ROOT" "$ENDPOINT" || exit 1 ;;
  codex)       build_cmd_codex "$MODEL" "$PROMPT" "$WRITES" || exit 1 ;;
  *)           "build_cmd_$BASE" "$MODEL" "$PROMPT" "$ROOT" || exit 1 ;;
esac

SPEND="$KIT/core/spend/spend.py"
spend_gate() {  # may it start, and with what held back? Sets HOLD HOLD_FROM CAP BILLING AWAY TALK CAP_OF; the reason goes to stderr
  local out rc=0
  out="$($PY "$SPEND" gate "$MEMBER" "$PIPE" "$DISPATCH_MODEL" "$DISPATCH_URL" "$REQUEST" "$RESUME" "$DRY")" || rc=$?
  read -r HOLD HOLD_FROM CAP BILLING AWAY TALK CAP_OF <<<"$out" || true
  [[ "$BASE" != claude || "${CAP:--}" == - ]] || DISPATCH_CMD+=(--max-budget-usd "$CAP")
  return $rc
}

STAMP="$(utc_stamp)"; LOG="$ROOT/logs/$MEMBER-$STAMP.jsonl"
if [[ "$DRY" -eq 1 ]]; then
  echo "DRY-RUN member=$MEMBER pipe=$PIPE model=${MODEL:-<cli default>} cwd=$MDIR"
  [[ -n "$REQUEST" ]] && echo "request: $REQUEST"
  echo "keys exported on a real run (names only): ${DISPATCH_KEYS[*]:-none}"
  echo "log on a real run: $LOG"
  if why="$(spend_gate 2>&1 >/dev/null)"; then spend_gate; printf 'spend: would start, $%.2f held back (%s)\n' "$HOLD" "$BILLING"; else echo "spend: would be refused. ${why#*error: }"; fi
  printf '%q ' "${DISPATCH_CMD[@]}"; echo
  exit 0
fi

require_cmd "${DISPATCH_CMD[0]}"
if [[ "${DISPATCH_CMD[0]}" == env ]]; then   # the real binary is the first word after env's options and VAR=value
  skip=0
  for w in "${DISPATCH_CMD[@]:1}"; do
    if (( skip )); then skip=0; continue; fi
    case "$w" in -u) skip=1 ;; -*|*=*) ;; *) require_cmd "$w"; break ;; esac
  done
fi

if declare -F "prepare_$BASE" >/dev/null; then why="$("prepare_$BASE" "$ROOT" "$MDIR" "$WRITES")" || die "the $BASE pipe cannot start: $why"; fi

mkdir -p "$ROOT/logs" "$ROOT/.organism/run"
SESS="$KIT/core/registry/sessions.py"
audit() {  # audit <event> [pid] [rc]
  $PY - "$ROOT/logs/water_audit.jsonl" "$1" "$MEMBER" "$PIPE" "${MODEL:-}" "${2:-}" "${3:-}" "$LOG" "$REQUEST" <<'PY'
import json, sys, time
f, ev, mem, pipe, model, pid, rc, log, req = sys.argv[1:10]
e = {"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "event": ev, "member": mem, "pipe": pipe,
     "model": model or None, "log": log, "request": req or None}
if pid: e["pid"] = int(pid)
if rc: e["rc"] = int(rc)
open(f, "a").write(json.dumps(e) + "\n")
PY
}

exec 9>"$ROOT/.organism/run/water.lock"; flock -x 9
alive="$($PY "$SESS" alive "$MEMBER")"
if [[ -n "$alive" && "$FORCE" -ne 1 ]]; then
  audit refused_alive; die "member $MEMBER already has a live session (pid $alive); use --force to replace it, or 'organism urgent send $MEMBER' to reach it" 2
fi
rc=0; spend_gate || rc=$?     # before --force stops anything: a start that is refused must not end the session it replaces
if (( rc )); then audit refused_spend; exit "$rc"; fi
if [[ -n "$alive" ]]; then
  # The whole process group (setsid below makes the pid its leader): a pipe may run inside a wrapper, as Grok does in its
  # sandbox, and stopping the wrapper alone leaves the session working.
  stop() { kill "-$1" -- "-$2" 2>/dev/null || kill "-$1" "$2" 2>/dev/null || true; }
  for p in ${alive//,/ }; do stop TERM "$p"; done
  for _ in $(seq 20); do [[ -z "$($PY "$SESS" alive "$MEMBER")" ]] && break; sleep 0.5; done
  for p in ${alive//,/ }; do stop KILL "$p"; done
  audit forced_stop "${alive%%,*}"
fi
max="${ORGANISM_MAX_SESSIONS:-4}"; n="$($PY "$SESS" count)"
if (( n >= max )); then audit refused_capacity; die "$n live sessions (max $max, ORGANISM_MAX_SESSIONS); try again later" 4; fi
free_mb=$(awk '/MemAvailable/ {print int($2/1024)}' /proc/meminfo 2>/dev/null || echo 999999)
if (( free_mb < ${ORGANISM_MIN_FREE_MB:-500} )); then
  audit refused_memory; die "only ${free_mb} MB free memory (< ORGANISM_MIN_FREE_MB=${ORGANISM_MIN_FREE_MB:-500})" 3
fi
(( ! AWAY )) || export ORGANISM_UNATTENDED=1     # whatever this session starts is unattended too

export_from_env "${DISPATCH_KEYS[@]}"
export ORGANISM_MEMBER="$MEMBER" WATERING_DOMAIN="$MEMBER" ORGANISM_PIPE_USED="$PIPE"
if [[ -n "$REQUEST" ]]; then export ORGANISM_REQUEST="$REQUEST"; else unset ORGANISM_REQUEST; fi
if [[ -z "${ORGANISM_PID_NS:-}" && -z "${ORGANISM_STARTER:-}" && ! -s "$ROOT/.organism/run/pid_ns" ]]; then
  readlink /proc/self/ns/pid > "$ROOT/.organism/run/pid_ns" 2>/dev/null || true   # the organism's process space (sessions.py elsewhere)
fi
export PATH="$KIT/bin:$PATH" ORGANISM_PID_NS; ORGANISM_PID_NS="$(readlink /proc/self/ns/pid 2>/dev/null || true)"
cd "$MDIR"
STARTER=""
if (( DISPATCH_SANDBOXED )); then STARTER="$(mktemp -d "$ROOT/.organism/run/start.XXXXXX")"; DISPATCH_CMD=(env "ORGANISM_STARTER=$STARTER" "${DISPATCH_CMD[@]}"); fi
setsid nohup "${DISPATCH_CMD[@]}" >"$LOG" 2>&1 </dev/null 9>&- &
PID=$!
if [[ -n "$STARTER" ]]; then setsid nohup $PY "$HERE/starter.py" serve "$STARTER" "$PID" >/dev/null 2>&1 </dev/null 9>&- & fi
$PY "$SESS" register "$MEMBER" "$PID" "$PIPE" "$LOG" "$REQUEST"
audit launched "$PID"
METER="$($PY "$SPEND" open "$MEMBER" "$PID" "$PIPE" "$DISPATCH_MODEL" "$REQUEST" "$LOG" "$HOLD" "$HOLD_FROM" "$BILLING" "${CAP:--}" "${TALK:-0}" "${CAP_OF:--}")" || METER=""
if [[ -z "$METER" ]]; then   # no record, no meter: nothing would count it or stop it at a limit, so it does not run
  kill -TERM -- "-$PID" 2>/dev/null || kill -TERM "$PID" 2>/dev/null || true
  for _ in $(seq 20); do kill -0 "$PID" 2>/dev/null || break; sleep 0.5; done
  kill -KILL -- "-$PID" 2>/dev/null || kill -KILL "$PID" 2>/dev/null || true
  audit stopped_no_meter "$PID"
  die "the session's spend record could not be written (.organism/run/spend), so it was stopped: nothing would have counted it. See organism doctor" 6
fi
setsid nohup $PY "$KIT/core/spend/meter.py" "$METER" >/dev/null 2>&1 </dev/null 9>&- &
flock -u 9; exec 9>&-
echo "WATERING $MEMBER pipe=$PIPE pid=$PID"
echo "  log: $LOG"
if [[ "$WAIT" -eq 1 ]]; then
  rc=0; wait "$PID" || rc=$?
  audit exited "$PID" "$rc"
  [[ -z "$METER" ]] || $PY "$SPEND" close "$METER" || true
  echo "  exit: $rc"
  exit "$rc"
fi
