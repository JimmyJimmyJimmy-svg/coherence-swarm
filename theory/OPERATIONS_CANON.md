# Operations canon: how members run day to day

This is the operating handbook every member inherits. It says how rules reach members, how members are dispatched,
how long-running members spend and stop, how walls and urgent signals work, and how new members are certified.
Tier: PROVISIONAL unless marked. Exact command flags: run `organism <command> --help`.

## 1. Rules flow down, from one source

- Rules travel down the tree: root charter → steward charters → sub-root charters. A child adds rules; it never removes
  a parent's (`SEEDING_PROTOCOL.md` §3).
- Every charter carries a numbered section of domain rules, each ending with the id it rests on (for example
  `R-BILL-2 ... [F-CT-12]`). A rule with no reason is easy to drop under pressure.
- The rule ids themselves (F-CT, F-DRIFT, SA, SW) are **generated** from one source, `rules/source.json`, into
  `theory/FORMULAS.md`, the standing block every dispatch carries, and the hook banner. Never hand-copy them into a
  charter; reference them. `organism rules check` fails when any copy drifts (SW-7).
- A lesson becomes a rule through the slow-change path (SW-8): finding → surprise or wall → triage → tier label (SW-3)
  → one writer edits → old version archived → retraction trigger stated.

## 2. Dispatch: one gate

All member sessions start through one command:

```
organism water <member-id> --task "<task>" [--pipe P] [--model M] [--dry-run]
```

- **One gate.** Never launch an agent CLI on a member by hand. The gate checks that the member exists, refuses a second
  live session on the same member, builds the prompt (standing rules, reading order, the task), picks the pipe, logs
  the run under `logs/` and registers it under `.organism/run/`. A hand launch skips all of that.
- **Never two sessions on one member.** Two sessions racing on one state file write near-duplicates and lose work.
- **Pipe** = the member's registry `pipe` field (`claude`, `codex`, `gemini`, `open`, `antigravity`, `grok`), overridable per
  run. `--dry-run` prints the exact command without running it; use it whenever you change a pipe.
- **Reading order** in every dispatch: root charter → parent charter → member charter → member CANON.md → state →
  inbound walls (inbound walls before internal work, always).
- **Brief well** (F-CT-7, F-CT-6): frame the question, do not supply the answer; give level-2 context; point to what
  exists (F-CT-14).

## 3. Long-running members

A long-running member works autonomously until its budget runs low, then winds down cleanly. An idle member with budget
left adds nothing and costs something (Sel < 0).

### Cycle

```
START → [ POLL → ANALYSE → DECIDE → ACT → CHECKPOINT ] (repeat) → WIND_DOWN → STOP
```

- **POLL:** inbound walls first, then surprises addressed to it, then its own queue and resource meters.
- **ANALYSE:** for each candidate action, estimate what it adds against what it costs. Rank.
- **DECIDE:** take the best action it may take alone; escalate what belongs to its parent or the human (§8).
- **ACT:** execute; open or close loops in `active_loops`; log the decision with the rejected alternative.
- **CHECKPOINT:** write state atomically (`.tmp` then rename); update `heartbeat.last_pulse`.

### Resource meters

Money (provider spend), tokens (context and quota), time (wall clock, plan limits), machine (RAM, CPU, disk). These are
meters for winding down, not cost axes: each one is spent as throughput, complexity or leakage in the sense of
`COHERENCE.md` §2.

### Phases (thresholds are CONVENTION)

| Phase | When | Behaviour |
|---|---|---|
| NORMAL | every meter above 25% | full cycle; may open loops |
| CONSERVE | any meter below 25% | no new loops; close open ones |
| WIND_DOWN | any meter below 10% | stop new work, save results, write `HANDOFF.md` |
| STOP | any meter below 5% | final state write, commit, exit |

A child's thresholds may be tighter than its parent's, never looser. When a parent enters WIND_DOWN it tells its
children by wall and they follow.

### State fields

`heartbeat` (session id, pid, last pulse, pipe), `decision_log` (append-only, last 10 kept, each with rationale and
rejected alternative), `active_loops` (at most 5, each with what to do on success, failure and timeout; written by
`organism loop`, which also records every lap and a limit), `phase`.

### Crash recovery

If a member died without `HANDOFF.md`, its next session: detects the stale heartbeat and dead pid; reads
`decision_log` and `active_loops`; closes cost-bearing loops first (collect results, release paid resources); then
resumes the cycle. A watchdog may detect stale members and file a surprise. It should **only detect**: launching
recovery sessions automatically is enabled only after its alerts have proven accurate.

## 4. Walls

A wall is a JSON handoff file: `walls/<from>-to-<to>/<stamp>_<TYPE>.json`.

```json
{"id": "...", "source": "sub-billing", "target": "steward-ops", "type": "RESULT", "status": "PENDING",
 "created_at": "2026-01-09T16:20:00Z", "request": "req-2026-01-09T09-00-00Z", "in_reply_to": null, "subject": "one-line summary",
 "citations": ["F-CT-12: tests/run_all.sh 41 passed"],
 "payload": {}, "result": null,
 "anti_binder": {"statement": "the alternative not taken", "why_rejected": "why, citing ids or evidence",
                 "resurrection_condition": "what new evidence would flip it"}}
```

Lifecycle: `PENDING → ACCEPTED → IN_PROGRESS → COMPLETED | FAILED → RETRY (max 3) → ESCALATED`, each transition
timestamped.

- **Writing:** payloads are self-contained; the receiver acts without reading the sender's internal files. Every wall
  has `citations` and `anti_binder`. Identical `anti_binder.statement` on three consecutive walls of one type is ritual,
  not thought: re-ground.
- **Reading:** read inbound walls before internal work, all of them, not just the newest; older walls carry context.
- **Closing:** `COMPLETED` only after the work is verified, not merely committed. For anything an outside human sees:
  deployed, smoke-tested and checked by a separate session (SA-2b).
- **Upkeep:** dashboards refresh every 15 minutes; finished walls are pruned after 7 days; a channel with no traffic
  for 30 days is closed (CONVENTION). Unmaintained channels stop being sensors (SW-9).
- **Failed handoffs** retry up to three times with growing waits, then escalate to the parent, then to the human only
  if the parent cannot resolve it.

Use the other pillars for what walls are bad at: **patches** for structural changes in someone else's tree (a
reviewable bundle with verification evidence, applied by the owner with `organism patch apply`), **surprises** for
the unforeseen (`organism surprise file`, urgency routine | elevated | critical; triaged at session start, SW-4),
**archive** for canon history (every CANON.md snapshot on change; never propose a canon change without the previous
version archived).

## 5. Reaching a running member

Non-interactive sessions cannot receive messages. Three mechanisms, by latency:

| Situation | Mechanism |
|---|---|
| A member is doing the wrong thing or wasting money; it must change course now | **Urgent signal**: `organism urgent send`. Writes `walls/URGENT_<member-id>.json`, signed with the organism's key. The project hook surfaces it before the member's next tool call, then moves it to a consumed folder. Unsigned or tampered signals are refused. |
| A member needs context for its next phase | **Wall** to its inbound channel. |
| A member finished but its output needs amending | **Resume** its session through the gate (pipes that support resume), with the correction. |
| A member is stopped and must restart | **New dispatch** through the gate. |

Never kill a live session to deliver a message. A late urgent signal costs less than a killed session. Archive stale
urgent files; do not delete them.

## 6. Doing a member's own work versus delegating

Every member, including the root, has work only it should do and work it should hand off.

- **Its own:** decisions within its binder, its charter and canon, talking to its parent (the root: to the human),
  reviewing children's returns.
- **Hand off:** broad read-only surveys to a read-only helper; one-off research to a general helper whose output is a
  report it reviews; domain investigation to the member that owns the domain (by wall); work in another member's tree
  to its owner (patch or wall).
- **Non-competing writers:** observers never write; dispatch goes only through the gate; walls are written only to
  outgoing channels; helpers write only to their declared paths. No two mechanisms write the same path.

A member that keeps doing raw surveys or another member's domain work in its own session has collapsed delegation
inward; it is filling its context with work that belongs elsewhere (`ANTI_BINDERS.md` part B).

## 7. Speciation gate and canon inheritance

No persistent member starts work without this flow (`SEEDING_PROTOCOL.md` §2):

1. The parent creates the member with `organism speciate steward|subroot`. It waits: no operational work yet.
2. The parent files a certification request (`organism speciate certify request`): the justifying pattern, the
   evidence (triggers with numbers, scope, disjoint-write argument, preliminary method). The tool adds a check of the
   member's parts on disk.
3. The certifier reviews it against `CANON_INDEX.md`, classifying each pattern MANDATORY / RECOMMENDED / OPTIONAL /
   NOT-APPLICABLE, and checks slug collisions, local additivity and the bounds.
4. The certifier answers (`certify grant` or `certify reject`). A grant carries the canon-fill; a reject says either
   what to refine or why the member should not exist.
5. On grant, the parent writes the canon-fill into the member's charter (section 8) and acknowledges its handshake.
   On a final reject, the parent prunes the member.

The certifier is a role you choose: the root by default, or a dedicated `steward-canon` once the organism is large
enough to need one. The certifier must not be the requesting parent. Existing members re-check the index monthly and
record ADOPT / REJECT (with reason) / DEFER (with trigger) for each pattern not yet adopted. A member created without
canon-fill is organism leakage.

Whether the human must also approve each speciation is your organism's choice; record it in the root charter.

## 8. What goes to the human

Escalate to the human only: spending money or changing spend limits; publishing, deploying to production, sending
anything outside the machine (email, messages, posts); depth or child-count exceptions; changing the pipe of the root
or the certifier; theory questions the canon cannot answer; and handoffs that failed three times and that the parent
cannot resolve. Everything else is resolved between members through the pillars.

## 9. Helpers (sub-agents inside one session)

Splitting a task across helpers follows `canon/SUBAGENT_CANON.md`: a split is a marginal test, never a default; an
independent checker is always allowed and is required before done claims on anything an outside human sees. Return
walls of work that used helpers carry `fanout: {used, units, why}` so the claim can be compared with what ran (SA-12).
