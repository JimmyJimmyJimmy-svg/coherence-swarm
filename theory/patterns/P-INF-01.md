# P-INF-01 Wall-mediated coordination

Status: PROVISIONAL (one organism). Applies to: every member.
When MANDATORY: see `../CANON_INDEX.md`.

## Problem

Members that coordinate by editing each other's files, or by asking the human to relay, lose context, race on state and make the human a bottleneck.

## Mechanism

- All routine coordination between members is a wall: `walls/<from>-to-<to>/<stamp>_<TYPE>.json` with the schema in `OPERATIONS_CANON.md` §4.
- Payloads are self-contained: the receiver acts without reading the sender's internal files.
- Lifecycle PENDING → ACCEPTED → IN_PROGRESS → COMPLETED | FAILED → RETRY (max 3) → ESCALATED, each step timestamped.
- Members read inbound walls before internal work, every session.
- Every wall carries `citations` and `anti_binder`.

## Why

A4 (disturbances are local: a member learns only through what it touches); F-DRIFT-3, F-DRIFT-5; SW-9.

## Check

Charter lists inbound and outgoing channels; a sample of the member's walls validates against the schema and has non-boilerplate `anti_binder`.

## Anti-patterns

- Asking the human to carry a message between members.
- Walls whose payload says "see my notes".
- Marking COMPLETED before the work is verified.
- Opening channels in advance for every pair (AB-USP-1).

## Cost

One JSON file per handoff; a dashboard refresh every 15 minutes.

## Related

Base for P-INF-02. Composes with P-INF-07 (the checker's verdict travels in the return wall).
