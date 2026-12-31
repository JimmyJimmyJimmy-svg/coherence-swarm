# P-INF-04 Long-running state and phases

Status: PROVISIONAL (one organism). Applies to: every persistent member.
When MANDATORY: see `../CANON_INDEX.md`.

## Problem

Autonomous members that die mid-task leave paid resources running and nobody knows what they were doing; members that never stop spend budget idle.

## Mechanism

- `.swarms/state.json` carries `phase`, `heartbeat`, `decision_log` (last 10, each with rationale and rejected alternative), `active_loops` (at most 5, each with success, failure and timeout handling).
- Each loop that goes round has a limit and a record of every lap (`organism loop`). A lap names what is still open, not
  only how much: a count alone cannot tell circling from standing still (F-CT-15).
- Phases NORMAL → CONSERVE → WIND_DOWN → STOP at resource-meter thresholds (`OPERATIONS_CANON.md` §3).
- State is written atomically (`.tmp`, then rename).
- Recovery: a session finding a stale heartbeat closes cost-bearing loops first, then resumes.

## Why

A6, A7 (persisting costs, budgets are finite); F-CT-12 (state must reflect reality).

## Check

State file has the four fields; charter names thresholds; a stale-heartbeat test recovers cleanly.

## Anti-patterns

- Open loops without timeout handling.
- Non-atomic state writes.
- A watchdog that relaunches members automatically before its alerts are proven accurate.

## Cost

About 3K tokens of state per member.

## Related

Required by P-INF-05 (every seeded member starts with this state).
