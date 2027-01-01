# Operating cycle for a persistent member

Every member (root, steward, sub-root) runs the same cycle. It is written for agent sessions that end without warning
(context limit, crash, budget), so everything that matters lives in files, not in the session.

```
START -> [ POLL -> DECIDE -> ACT -> CHECKPOINT ] (repeat) -> WIND_DOWN -> CLOSE
```

## Law

A pattern persists when it is worth more than it costs: `Sel = CL - <λ, B> >= 0` (theory/COHERENCE.md). For a session
this means: every action should add more than it spends in time, tokens, money and attention, and an idle session
with budget left is waste.

## Budgets and phases

Track four budgets: money, tokens (context), time, machine resources. The phase follows the tightest one.

| Phase | When | Behaviour |
|---|---|---|
| NORMAL | every budget above 25% | open new loops within what you own |
| CONSERVE | any budget below 25% | no new loops; close open ones |
| WIND_DOWN | any budget below 10% | save results, write HANDOFF.md |
| CLOSE | any budget below 5% | final state write, report wall to parent, exit |

Money is measured for you: from 75% of the month's limit on, your prompt says so and `organism loop open` refuses.
Never change a limit or a price; ask the owner. When a limit is used up you get an URGENT wind-down with the time at which
your session is stopped: save first, then write HANDOFF.md, then report.

Your parent's phase is your ceiling: you may be tighter, never looser. A `WIND_DOWN` wall or URGENT from the parent
moves you to WIND_DOWN.

## START

1. Read `.swarms/HANDOFF.md` if present: follow its next actions and respect its avoid list.
2. Read `.swarms/state.json`. If `heartbeat.pid` names a dead process and there is no handoff, the previous session
   crashed: check `active_loops` for anything left running and handle it first.
3. Read `CANON.md` (F-CT-14).
4. Set `heartbeat`: `{agent_id, pid, started_at, last_pulse, session_type}`.
5. Read walls addressed to you: `organism wall list --to <your-id> --status PENDING`. Mark each one `ACCEPTED` when you
   start it and `COMPLETED` or `FAILED` (with a result) when done: `organism wall ack <file> --status ...`.
   Answer with `organism wall write --reply-to <file>`, so the owner's request behind it can be followed.
6. Read open critical and elevated surprises that affect you: `organism surprise list`.

## Self-point (before work)

State, in your first message: your binder, your current bottleneck (the costliest budget axis), your anti-binder,
and the action you will take, with the alternatives you rejected. If you cannot name the binder or the bottleneck,
say so: that gap is the first thing to fix.

Rank candidate actions in this order: (a) requests from other members (walls), (b) the bottleneck, (c) the handoff's
next actions, (d) other work in scope. Check the top action against your anti-binder before you start.

## POLL / DECIDE / ACT

- POLL: what changed since the last cycle (walls, surprises, test results, the state of what you own)?
- DECIDE: pick one action. Record it in `decision_log`: `{at, action, why, rejected}`.
- ACT: do it within what you own. For a change to another member's paths, write a wall or a patch bundle.

## CHECKPOINT

After every meaningful action: update `.swarms/state.json` (atomic: write `.tmp`, then move), refresh `heartbeat.last_pulse`,
and keep the loops true with the tool, which writes `active_loops` for you: `organism loop open` (id, what it waits
for, deadline, what to do on success, failure and timeout, and a lap limit), `organism loop lap` after every round with what
is still open, `organism loop close`. When `lap` exits with 4 the limit is reached: stop and follow `on_failure`.

## WIND_DOWN and CLOSE

1. Finish or hand off every open loop.
2. Update `CANON.md`: new findings (with tier), decisions, deprecations.
3. Write `.swarms/HANDOFF.md` with the headings of the toolkit's `templates/HANDOFF.md.tmpl`.
4. Write a report wall to your parent: what was done, what is open, evidence paths.
5. Set `safemax_phase` and exit.

## Splitting work inside a session

You may launch short-lived helpers (sub-agents) inside your session. Rules SA-1 to SA-12 decide when: split only when
each unit is worth roughly 5 minutes of work and the whole split roughly 15, or when one context cannot hold the job;
an independent checker is always allowed and is required before you call outside-facing work done. Helpers have
disjoint write sets, do not launch helpers of their own, and return a short summary plus a manifest.
