# Sub-agent canon v0.2 (PROVISIONAL): splitting work across helpers

Scope: one member's session splitting a task across short-lived helpers (sub-agents) and merging their returns.
Persistent members are a different thing (`../SEEDING_PROTOCOL.md`); SA-11 and SW-12 say when a helper becomes one.
Rule ids are also rendered in `../FORMULAS.md`; this file holds the evidence, open tensions and retraction triggers.

## Evidence base and tier

- Inputs: three independent derivations (theory, empirical record, outside frameworks) plus an audit of the draft;
  four inputs, one model family.
- Retrospective: 128 helper waves (490 helpers) from the authors' own logs, analysis pre-registered, no new spend.
- A small controlled test on one machine: the same tasks run single-agent and split at widths 4 and 8, with quality
  graded blind on the first round. Small n (one rep per cell on graded quality).
- F-CT-2: one model, one harness, one machine, small n. Everything here is PROVISIONAL. No input from another model on
  the test reading, so the floor values are starting values: tier CONVENTION.

## What the test established, and what it did not

Established (measured): "always split at a boundary" is false. Each helper has a fixed cost (about 25K tokens and about
a minute) even for a trivial unit. Parent coordination roughly doubled the parent's tokens. On small work, splitting
cost 2-4x more and was slower (112 s single-agent against 210 s at width 4). Width 4 → 8 on the same work: +44% cost,
no time gain. Splitting never reduced cost in any cell. Enforcement (plan record + launch hook + log sensor) accounted
for every launch.

Not established: (a) that splits above the floor pay off: every test task was small, so the floor is extrapolated from
overhead, not observed as a crossover; (b) whether a shared reference written as code beats one written as prose;
(c) whether a checker should be blind to the author's claims or given them; (d) anything about context exhaustion,
which is where splitting is expected to earn its keep on large builds.

## Rules

```
SA-1  UNIT. Units have disjoint write sets (side-effects included), or disjoint read scopes with a merge that does not
      depend on order. No producer-consumer edge inside one wave. Each unit has a standalone acceptance check. [B4]
SA-2  GATE. Splitting is a marginal test, never a default (F-CT-5). Split build or research work only when
      (i) each unit clears the unit floor and the whole split clears the total floor (starting values: unit ~5 minutes
      of single-agent work, total ~15 minutes; one config value, refit from real use); OR (ii) CONTEXT TRIGGER: one
      agent would have to hold more than its working share of context (bulk reading the parent need not keep; long
      builds). (ii) is derived from SW-6 and SA-6 and is UNMEASURED. Below both, one agent does the work. Overrides are
      allowed with a recorded reason. Splitting buys wall-clock time and parent context, not lower cost.
SA-2b CHECKING IS EXEMPT. An independent checker (~25K tokens) clears any floor. Required before done or shipped
      claims on anything an outside human will see. [cheapest arm in the test; F-CT-12]
SA-3  CLASS. Each helper is declared decomposition (gets the shared core) or checker (gets the artifacts; the author's
      claims are passed labelled as claims). Blind versus given stays open.
SA-4  SHARED CORE FIRST. For coupled builds the parent writes the shared core itself (schema, shared module,
      signatures) before the split and passes it by path; it is frozen for the wave (SW-2). A separate reference
      document is needed only when no such core can be written first. [retrospective: seam problems tracked mutable
      shared objects 3.3x]
SA-5  COUPLING FORM. Coupling at a seam is discrete and linear in mismatched shared objects. The quadratic angle form
      does not apply.
SA-6  WIDTH. Width = the number of units that clear the floor, bounded by what the parent can read back and by machine
      and credit limits. Never split finer because a cap allows it. No width constant.
SA-7  NO MID-FLIGHT RELAY. Helpers do not read each other's work during a wave. To correct something, the parent
      issues a new version of the shared core and re-issues the affected units, then re-checks. After three
      re-issues, escalate.
SA-8  RETURN AND SEAM CHECK. A helper returns a short summary plus a manifest: files written, claims made, shared
      objects used, assumptions, deviations, what was not verified, and which shared-core version it used. Detail goes
      to disk by path; returns have a size budget (parent read-back is the first thing to break as width grows). The
      parent compares manifests on shared objects, compares actual with declared writes, re-checks blocking claims,
      never averages two contradicting claims, and fixes by re-issue or records the disagreement. [F-CT-3, F-CT-12]
SA-9  VERIFY. Agreement between sessions of the same model is not proof. Checkers get the raw artifacts. For
      high-stakes checks use a decorrelated checker: at least a different framing; a different model where available.
SA-10 DEPTH. One. Helpers do not launch helpers.
SA-11 SINGLE WRITER AND PROMOTION. Charters, canon, walls and state are written by the parent member, never by its
      helpers. A recurring helper task becomes a persistent member when what it needs must persist across sessions
      (SW-12).
SA-12 ENFORCEMENT. Plan record (why_split, estimate per unit) + launch hook + log sensor; self-report is not enough.
      Every real split records per-helper tokens and seconds, run totals, and estimate versus actual.
```

## Calibrating from real use

Refit the floor when enough real splits exist. Record estimate versus actual per unit: the floor is applied to a
self-estimate whose accuracy is unknown. Look for the first above-floor splits; they are the missing half of the
evidence.

## Open tensions (kept open on purpose)

Lateral discoveries lost between parallel helpers; blind versus given checker; reference versus prose where the parent
cannot pre-write a core; how to lay out a new organism's first members (fixed grid versus work streams from a
template), deferred to real use.

## Retraction triggers

- Real below-floor splits match single-agent cost and time → lower the floor.
- Above-floor splits do not save time → raise the floor or drop (i).
- Context-trigger splits show more seam defects than single-agent runs of the same size → revise (ii).
- A width ceiling appears for independent units → restore a width constant.

## Anti-binder

Rejected: "always split at boundaries" (measured false below the floor); calling 5/15 minutes VALIDATED; more
simulated rounds instead of real use; reading "splitting never cut cost" as "never split" (the tasks could not show the
time or context benefit). Resurrection: per the retraction triggers.
