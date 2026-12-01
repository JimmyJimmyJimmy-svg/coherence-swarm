# P-INF-02 Three channels: walls, patches, surprises

Status: PROVISIONAL (one organism). Applies to: every member.
When MANDATORY: see `../CANON_INDEX.md`.

## Problem

If every signal is a wall, structural change requests queue behind routine handoffs and the unforeseen gets read as "an ACK plus a complaint" and normalised away.

## Mechanism

- **Walls** (throughput): routine handoffs between known endpoints.
- **Patches** (complexity): structural changes to another member's tree, as a reviewable bundle (manifest, patch files, new files, verification evidence) in `patches/<src>-to-<dst>/<stamp>_<desc>/`. The owner applies it with `organism patch apply`, which checks before applying. Lifecycle PENDING → REVIEWED → APPLIED | REJECTED.
- **Surprises** (leakage): a disturbance the canon did not anticipate, filed with `organism surprise file`, urgency routine | elevated | critical. Lifecycle REPORTED → ACKNOWLEDGED → INTEGRATED | DEFERRED. Critical and elevated ones are triaged at session start.

## Why

F-CT-3 (keep the three costs apart, here at the level of channels); A9 (the unforeseen needs a channel); SW-4 (triage keeps up with arrivals).

## Check

Charter states that changes in others' trees go by patch and the unforeseen by surprise; the member has filed at least one surprise or recorded why none arose.

## Anti-patterns

- Editing another member's file "because it was quicker".
- Absorbing a surprise silently.
- Filing every minor event as critical.

## Cost

Two more directories and their dashboards; triage time each session.

## Related

Extends P-INF-01. Surprises feed the slow-change path (SW-8).
