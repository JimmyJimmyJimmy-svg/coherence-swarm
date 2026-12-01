# P-OBS-01 Non-degenerate observable

Status: PROVISIONAL (one organism). Applies to: members that define a metric, sensor, health check, scorer or task label.
When MANDATORY: see `../CANON_INDEX.md`.

## Problem

A measure that is always zero, or built so that it cannot see what it claims to see, sends work in a wrong direction for a long time.

## Mechanism

- Before using an observable, compute it on real data and show it is non-zero and varies with the outcome.
- Reject gradient-form observables for loop questions: anything built as "value at v minus value at u" for a per-node quantity sums to zero around every loop (`WHY_THREE_BUDGETS.md` §1.1). The same holds for task labels.
- Check that acting on it beats doing nothing, before building machinery around it (F-CT-13's preconditions).

## Why

F-CT-15, F-CT-13.

## Check

A decision-log entry per observable with the non-degeneracy result, the data used and the date.

## Anti-patterns

- Shipping a scorer component because it "should" matter.
- Checking non-degeneracy in low precision and mistaking rounding noise for signal.

## Cost

Minutes per observable.

## Related

Composes with P-OBS-02.
