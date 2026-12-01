# Swarm architecture canon v0.1 (PROVISIONAL): strata, ticks, boundaries, health

Scope: the whole organism. How fast and slow things relate, how slow references may change, how the boundary layer and
the sensors must work. Rule ids are rendered in `../FORMULAS.md`; this file holds the reasoning, the measurements the
rules came from, open tensions and retraction triggers.

Inputs: four independent derivations (theory, the authors' own records, outside literature, and one from a different
model family). Tier PROVISIONAL: four inputs, two model families, one organism. Constants are conventions or unfitted.

## 1. What a stratum is

A stratum is a cost regime, not a rank. On an LLM organism it shows as **how long artifacts persist**:

- **F (fast):** every working context, of every rank. A context loses what is not written down (turnover near 1 per
  session). The root's sessions are fast; so are helpers'. They tick at similar rates.
- **S (slow):** persisted references. **S1** = member charters and canon; **S2** = root charter, shared rules, theory,
  the kit's scripts and the generated rule table.
- **B (boundary layer):** briefs, returns, walls, patches, surprises, state files: where fast evidence becomes slow
  change. Treat it as its own layer only where two rate gaps are measured.

Corrections this forces: strata are not member ranks; the root *session* is fast, only its files are slow; sub-roots
and helpers differ only 2-3x in tick and are one stratum; stewards are a fan-in device (they bound how much each
parent reads), not a time tier.

## 2. The measured ladder (one organism, wall clock)

Tool call ~10 s → helper ~3 min → session 3-18 min → wall round trip ~40 min, root wake ~1 h → canon change median
~5 h (90th percentile ~4 days, bursty) → root charter: a few edit-days per half-year. Ratios between distinct layers were
10-40x; below ~3x, layers were not distinct. No theorem supports any ratio: no numeric ratio is canon.

## 3. Rules

```
SW-1  STRATA. Design and diagnose by artifact stratum (F, B, S1, S2), not by member rank.
SW-2  FREEZE. A fast unit must see its slow reference as fixed: (fast lifetime) x (slow change rate) << 1. Inside a
      wave the reference is frozen and versioned (SA-4). [measured product ~0.004: holds]
SW-3  AVERAGE. Independent inputs set a claim's TIER; they do not decide whether it may be written.
      N_eff = n / (1 + (n-1) rho); same-model inputs cap N_eff near 1/rho. Every slow change records its input count
      and whether any input was decorrelated (other framing or other model). One session -> PRELIMINARY; several
      same-model inputs -> PROVISIONAL at most; >= 3 with at least one decorrelated -> eligible for VALIDATED (with the
      F-CT-2 evidence it also needs). Nothing is blocked for lacking inputs; it is labelled.
SW-4  INTEGRATE. Disturbances must be absorbed at least as fast as they arrive: mu >= r_d, by fixed-cadence triage of
      the surprises channel. [authors' record: mu ~0.04 r_d with a large, ageing backlog: FAILED]
SW-5  TICK WINDOW. A slow artifact's tick T satisfies max(length of the waves that read it, n_min deliveries) <= T <=
      (tolerable drift)/(drift rate). Count ticks in events (deliveries, versions), not only clock time.
SW-6  READABLE. A slow artifact must fit one context's reading capacity. Consolidation removes as well as adds.
      Oversize canon is released into context-sized files with a generated digest. [authors' record: a central canon
      grew append-only past any context: FAILED]
SW-7  ONE SOURCE. Rules reinjected into working contexts are generated from one source; the number of versions in
      circulation must be 1. [authors' record: a hand-copied rule table had drifted into a dozen versions: FAILED]
SW-8  SLOW-CHANGE GATE. Finding -> surprise or wall -> triage -> SW-3 tier label -> single writer -> version, retraction
      triggers, archive snapshot -> mechanical canon-versus-reality check -> SW-7 regeneration. Changes consistent with
      canon take the fast path; contradictions are spread over at least two slow ticks. Limit change rate for
      persistent readers (resumed sessions run on stale versions; measure staleness in versions).
SW-9  BOUNDARY LAYER. Append-only channels commute and may have many writers (walls, surprises, archive); canon edits
      do not and have one writer. Loss across a boundary is bounded by the size of what is returned (B2). Coupling is
      linear in mismatched versions and shared objects, not the quadratic angle form. Channels need upkeep (pruning,
      reply tracking) or they stop being sensors. [authors' record: thousands of pending walls; low reply fractions
      on member-to-steward channels]
SW-10 SENSE. Sensor period <= half the shortest harmful drift period. Every sensor has a liveness check run by a
      different process. An unsampled layer is discovered by chance. [authors' record: fast-layer faults were caught
      the same day; every long-latency incident (days to months) sat in the slow layer or the sensing pipeline; fast
      incidents were caught by the human, not by sensors]
SW-11 GATES, NOT TEXT. A rule that must hold is enforced by a gate in the harness. In every traced recurrence in the
      authors' record, rule text in memory failed and only a gate held.
SW-12 PROMOTE. A recurring fast unit becomes a persistent member by a switch with hysteresis. Order parameter: the share
      of the state it needs that must persist across sessions, with the six parts present (own loop, binder,
      channels, editors). No universal threshold.
```

## 4. Scaling: what breaks first

The slow stratum and the hub's read-back break before fast seams do: first the parent's read-back of returns, then the
size of the parent's canon. Early signals: reply fraction per channel, open-wall count, hub canon size against context,
mu/r_d, number of versions of reinjected rules. For a new organism the prediction is the same: the root's read-back,
then its charter and canon size.

## 5. Open tensions

Budget-ratio and rate definitions of a stratum can disagree; whether the boundary layer is complexity-dominated;
whether bursty canon change is a defect or healthy (deciding variable: N_eff per burst); split a hub canon or keep it
with a digest; rho, drift rates and the promotion order parameter are unmeasured; no published evidence on multi-day
resumed LLM sessions; incident census was self-reported.

## 6. Predictions (pre-registered)

Layers closer than ~3x merge; hand-copied rules diverge and generated ones do not; widening raises wall reply latency
before canon quality falls; same-model promotions are retracted more often; canon larger than one context raises
canon-to-session incidents; fixed-cadence triage brings mu/r_d above 1 and cuts the canon-to-reality gap from months to
the audit period; event-count separation predicts seams better than clock time.

## 7. Retraction triggers

A role's sessions shown to hold state across ticks at 10x the helper tick (role-based strata come back); the N_eff ≥ 3
label does not lower later retraction rates; single-source reinjection does not reduce version count.

## Anti-binder

Rejected: role-based strata with fitted tick ratios; any numeric ratio as canon (the familiar 3-10x cascade rule is an
engineering default, set aside); the quadratic angle form at swarm boundaries; appending this text to an already
oversize canon (SW-6).
