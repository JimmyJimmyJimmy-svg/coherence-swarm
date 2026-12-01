# P-BLD-03 Preview as design contract

Status: PROVISIONAL (one organism). Applies to: members building multi-page user interfaces.
When MANDATORY: see `../CANON_INDEX.md`.

## Problem

Each page built from a written spec is a fresh interpretation; drift creeps in page by page.

## Mechanism

- Between spec and build, produce a few approved preview pages, one per page type, using the locked tokens.
- Approval (by the human or the checker) is recorded before the build.
- The build copies the previews exactly; afterwards a sample of pages is compared with their preview.

## Why

SA-4; P-INF-07.

## Check

Approval record exists before build; post-build comparison recorded.

## Anti-patterns

- Skipping approval.
- Previews that cannot render as-is.
- The builder "improving" a preview instead of sending changes back.

## Cost

A preview step and one approval.

## Related

Depends on P-BLD-02.
