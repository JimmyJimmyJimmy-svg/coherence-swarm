# P-OBS-02 Three-budget scoring

Status: PROVISIONAL (one organism). Applies to: members that compose multi-dimensional costs or scores.
When MANDATORY: see `../CANON_INDEX.md`.

## Problem

A single blended score hides which kind of cost is growing, so the fix goes to the wrong place.

## Mechanism

- Report costs per axis: throughput, complexity, leakage.
- Diagnose the bottleneck axis first; only then weigh axes by price to decide.
- When training or scoring with several targets, normalise each and weight uniformly by default; never weight by inverse variance.

## Why

F-CT-3; COHERENCE §2.

## Check

Reports and decision-log entries name the axis of each cost.

## Anti-patterns

- Summing axes before diagnosis.
- Calling a leakage problem "slowness".

## Cost

None beyond discipline.

## Related

With P-OBS-03.
