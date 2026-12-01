# P-BLD-04 Parallel specialist analysis

Status: PROVISIONAL (one organism). Applies to: members that analyse a problem before building.
When MANDATORY: see `../CANON_INDEX.md`.

## Problem

A single analysis pass anchors on its first framing and misses the market or fit view.

## Mechanism

- Run independent specialists in parallel with disjoint roles, for example: understanding (binder, bottleneck, six parts), demand and alternatives, fit with the people who will use it.
- No shared state while they run; merge once into one analysis that later stages read.
- The understanding view sets the binder; the others add context, they do not overrule it.

## Why

SW-3 (decorrelated inputs raise confidence); SA-1; SA-2 (each unit must clear the floor).

## Check

Analysis file shows the separate specialist outputs and the merge.

## Anti-patterns

- Running them in sequence so each anchors on the last.
- Collapsing them into one prompt.
- Splitting small problems (SA-2).

## Cost

Three helper runs per analysis.

## Related

Feeds P-BLD-01 pipelines.
