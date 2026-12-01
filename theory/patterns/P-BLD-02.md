# P-BLD-02 Locked design contract

Status: PROVISIONAL (one organism). Applies to: members producing branded output across many pages or artifacts.
When MANDATORY: see `../CANON_INDEX.md`.

## Problem

Pages designed independently disagree on colour, type and spacing; fixing them one by one never converges.

## Mechanism

- One step produces a token file (palette, type scale, spacing, components) and it is locked.
- Every page or artifact reads that file; none redefines tokens.
- Changes go back to the token step and produce a new version.

## Why

SA-4 (shared core first, frozen); P-INF-06.

## Check

No page defines its own colours or sizes outside the token file.

## Anti-patterns

- Per-page overrides "just here".
- Regenerating tokens per page.

## Cost

One synthesis step.

## Related

Precedes P-BLD-03.
