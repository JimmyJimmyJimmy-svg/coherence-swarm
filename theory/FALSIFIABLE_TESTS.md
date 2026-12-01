# Falsifiable tests: is the seeding protocol earning its place?

A protocol that cannot be shown wrong cannot be trusted. These claims say what the seeding protocol should do on your
organism, how to measure it, and what result would show it is not working. Tier: each claim is a PROVISIONAL
prediction; every threshold is a CONVENTION. Run the first checks at the days listed in the schedule.

## Claims

| Priority | Id | Claim | Falsified if |
|---|---|---|---|
| P0 | F1 | A member that speciated because of a defect class cuts that class's rate by half or more within 60 days. | Post-seeding 30-day rate ≥ 50% of the pre-seeding rate for the triggering class. |
| P0 | F2 | No member writes outside its `owns` globs. | Any write by a member's session outside its globs, not covered by an accepted patch or grant. |
| P0 | F3 | Depth never exceeds the bound without the human's recorded approval. | Any member deeper than the bound without an approval wall. |
| P1 | F4 | Context overload (T1 sessions) falls by 30% or more within 90 days of adopting the protocol. | Post-90-day overload rate ≥ 70% of the baseline. |
| P1 | F5 | Sibling pairs exchange at most 5 walls per week on average. | A pair above 5 per week for 2 consecutive weeks (they are not really disjoint). |
| P1 | F6 | Fewer than 20% of new members are pruned within 90 days. | 20% or more pruned that fast (seeding too early). |
| P2 | F7 | The organism's Sel proxy rises over the first 180 days. | It falls for 2 consecutive 30-day windows. |
| P2 | F8 | At most one emergency re-merge of siblings per quarter. | Two or more in any quarter. |

## How to measure

- **F1:** record the triggering class and its 30-day rate in the parent's `speciation_history` at seeding. At day 60,
  recount with `git log --grep='class:<label>'` and the child's decision log.
- **F2:** compare each member's commits or writes with its registry `owns` globs. A daily job is enough.
- **F3:** depth is in the registry (`level`); `find . -path '*/sub-roots/*/sub-roots/*/sub-roots/*' -type d` catches
  hand-made trees the registry does not know about.
- **F4:** count sessions over 0.60 context from dispatch logs, weekly.
- **F5:** wall counts per channel from `walls/state.json`, weekly.
- **F6, F8:** `speciation_history` events SEEDED, PRUNED, EMERGENCY_MERGE across parents, quarterly.
- **F7:** your own Sel proxy (for example: verified deliveries per week minus weighted counts of escaped defects,
  open surprises and stale walls). Say which proxy you use; it is a lens with its own leakage.

## Verdict

- **Green:** all P0 hold and at least 2 of 3 P1 hold. Keep going.
- **Amber:** one P1 or one P2 fails. Note it in the root's canon; no immediate change.
- **Red:** any P0 fails, or 2+ P1 fail, or 2 P2 fail together. Pause new speciations; review the protocol within 7 days.

What to change when a claim fails:

- F1: the boundary was drawn wrong, or the child is not addressing the cause. Redraw ownership or re-merge.
- F2: resolve the ownership question first in the violating member's next session; update `owns` if the grant was legitimate.
- F3: re-parent at a shallower level, merge with the parent, or get the human's approval.
- F4: check members that seeded but still overload (children inherited the whole parent context) and members that should have seeded.
- F5: merge the pair, move a file's ownership from one to the other, or (rarely) seed the shared part as its own member.
- F6: tighten triggers (for example T3 at 4 sub-domains, or require T1 with another trigger).

## Schedule

| Day after adoption | Check |
|---|---|
| 30 | F2 |
| 45 | F3 |
| 60 | F1 for each speciation |
| 90 | F4, F5, F6 |
| 180 | F7, F8 |
| every quarter | all claims |

## Recording predictions

Write each prediction before the result is known, in the root's CANON.md or a predictions file:

```json
{"id": "pred-001", "created_at": "2026-01-05T10:00:00Z", "claim": "sub-billing cuts class:invoice-rounding to at most 1 per 30 days",
 "timescale": "60d", "falsifier": "class rate stays at 3+ over the 30 days after seeding", "status": "open"}
```

The protocol itself is subject to the survival test: if no member ever needs to seed for 180 days, or the claims keep
failing, archive it and use something simpler.
