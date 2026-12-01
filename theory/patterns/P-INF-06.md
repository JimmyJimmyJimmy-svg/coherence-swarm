# P-INF-06 Disjoint ownership over a shared foundation

Status: PROVISIONAL (one organism). Applies to: members that share code, schema or data with siblings.
When MANDATORY: see `../CANON_INDEX.md`.

## Problem

Siblings that all edit a shared module drift apart on it; seam defects track shared objects that several members write.

## Mechanism

- The shared part (schema, shared module, design tokens, contract types) has exactly one owner member.
- Others read it and request changes by patch or wall; the owner applies, versions and announces.
- Within a wave of helpers the same idea holds: the parent writes the shared core first and freezes it (SA-4).

## Why

B4; SA-5 and BA-1 (coupling is linear in mismatched shared objects weighted by use).

## Check

Every shared path appears in exactly one member's `owns`; no sibling commit touches it outside an applied patch.

## Anti-patterns

- Shared folders owned by "everyone".
- Copy-paste forks of the shared module in each sibling.
- A third member created just to referee a shared file (only if the shared part is truly separate work).

## Cost

Patch round trips for shared changes.

## Related

Extends P-INF-05; see `FILESYSTEM_PATTERN.md` §3.
