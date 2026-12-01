# P-INF-03 Canon with archived history

Status: PROVISIONAL (one organism). Applies to: every member.
When MANDATORY: see `../CANON_INDEX.md`.

## Problem

Lessons kept only in session context vanish at the session's end; canon edited in place loses the record of what changed and why.

## Mechanism

- Each member keeps `CANON.md`: what it has learned about its domain, each entry with tier (SW-3) and retraction trigger.
- The archive pillar snapshots every changed CANON.md to `archive/<member-id>/<stamp>_<sha8>/` and appends to `archive/index.jsonl` (content hash, lines added and removed).
- Canon is consolidated, not only appended: it must stay readable in one sitting (SW-6).
- One writer per CANON.md: the member itself.

## Why

A10 (adaptation must leave a record to be studied); SW-6, SW-8, SW-9.

## Check

Member has CANON.md; `archive/index.jsonl` has a snapshot after its first change; the file fits one reading.

## Anti-patterns

- Changing canon without the previous version archived.
- Append-only canon that is never consolidated.
- Several members editing one canon.

## Cost

Hourly snapshot job that is cheap when nothing changed (content-hash check).

## Related

Feeds P-INF-05 (archived canon is the baseline when a pruned member is re-seeded).
