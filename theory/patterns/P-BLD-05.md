# P-BLD-05 Strict stage gating

Status: PROVISIONAL (one organism). Applies to: pipelines that advance automatically or charge per stage.
When MANDATORY: see `../CANON_INDEX.md`.

## Problem

A leftover "done" marker from an earlier run lets a pipeline advance through stages that never ran.

## Mechanism

- At dispatch, write a task-state record with `dispatched_at` and an inputs hash.
- A stage counts as complete only if the record exists and its DONE marker is newer than `dispatched_at` and lists the expected artifacts.
- No fallback that accepts any DONE marker.

## Why

F-CT-12, F-DRIFT-2, F-DRIFT-1.

## Check

A test with a stale DONE marker shows advancement blocked.

## Anti-patterns

- Falling back to "any DONE = success" when the record is missing.
- Other scripts touching DONE files.
- Advancing on a timer.

## Cost

Two checks per stage.

## Related

Required by P-BLD-01 pipelines.
