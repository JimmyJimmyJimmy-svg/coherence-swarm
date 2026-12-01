# Speciation triggers: measured reasons to seed a member

Purpose: replace "this member feels overloaded" with numbers. Each trigger has a metric, a starting threshold, a way to
measure it, and a falsifier: what would show the threshold is wrong.

**Fire rule:** seed when **any two** triggers fire in the same 7-day window, or when T1 fires alone.
Tier: the triggers are PROVISIONAL; every threshold is a CONVENTION (a starting value). Refit them from your own
measurements and record the change in the member's CANON.md.

## T1. Context ceiling (fires alone)

- **Metric:** `context_used = tokens used in the session / the session's context limit`.
- **Threshold:** `context_used > 0.60` in 3 consecutive sessions of the member.
- **Measure:** read the token counts from the dispatch logs in `logs/` (the claude pipe reports usage per session;
  for other pipes, use what the CLI reports, or the log size as a rough proxy and say so).
- **Why alone:** a member short of context cannot reliably sense anything else, including that it is short.
- **Falsifier:** the member stays above 0.60 for many sessions and still meets every objective with no shallow-velocity
  signs. Then raise the threshold (try 0.70).

## T2. Recurring same-class defect

- **Metric:** fixes in the last 10 sessions tagged with the same `class:<label>` in commit messages or the member's
  decision log.
- **Threshold:** 3 or more.
- **Classes:** coarse kinds, listed in the member's charter (for example `deploy-auth`, `generated-code-typecheck`,
  `regression-old-path-after-new-fix`, `wall-not-closed`). Add a class only when a recurrence is seen.
- **Measure:** `git log --since=30.days --grep='class:<label>'` plus decision-log entries.
- **Why 3:** once is noise, twice coincidence, three times structure.
- **Falsifier:** after seeding on T2, the class rate does not drop within 30 days. The class was scoped wrongly and the
  real bottleneck is elsewhere: re-merge.

## T3. Distinct sub-domains

- **Metric:** count of active sub-domains the member runs. A sub-domain is a subtree of work with its own data model,
  user flow, deploy target, code lineage (for example before and after a rewrite) or external integration.
- **Threshold:** 3 or more active sub-domains, **and** at least one pair that shares little: their overlap (Jaccard
  similarity of the files and data objects each touches) is 0.5 or less.
- **Measure:** a monthly census in the member's `.swarms/` listing each sub-domain with its files and data objects.
- **Why 3, not 5:** seeding should start before the parent saturates, not when it already has.
- **Falsifier:** 3+ sub-domains with low overlap for 60 days while every other trigger stays silent and quality holds.
  The boundary was cosmetic; treat them as one domain.

The source theory measured this with a misorientation angle. That form does not apply at member boundaries
(`COHERENCE.md` §5); the overlap of shared objects replaces it.

## T4. Shallow velocity

- **Metric:** `velocity = sessions with a fix verified in the same session / sessions that attempted a fix`.
  Verified means the stated gate passed (test, type check, smoke, or the human's acknowledgement).
- **Threshold:** below 0.60 over the last 10 attempting sessions.
- **Measure:** decision-log entries carry `attempt` and `verified: true|false`.
- **Falsifier:** the unverified sessions were open-ended research with no fix intended. Reclassify and recompute.

## T5. Cross-domain blast radius

- **Metric:** when the member fixes something in sub-domain A, the number of files in sub-domain B it had to re-read,
  re-test or touch to confirm no regression. Mean over the last 5 cross-domain fixes.
- **Threshold:** 2.0 or more.
- **Measure:** `git diff --name-only` per fix, classified by sub-domain.
- **Falsifier:** the re-verified files are all in one shared component. Then the shared component is the candidate:
  seed it as its own member, not its consumers.

## Summary

| Id | Name | Threshold (CONVENTION) | Fire mode |
|---|---|---|---|
| T1 | Context ceiling | > 0.60 in 3 consecutive sessions | alone |
| T2 | Recurring defect class | ≥ 3 tagged fixes in 10 sessions | with one more |
| T3 | Distinct sub-domains | ≥ 3, one pair overlapping ≤ 0.5 | with one more |
| T4 | Shallow velocity | < 0.60 over 10 attempting sessions | with one more |
| T5 | Blast radius | ≥ 2.0 files per cross-domain fix, last 5 | with one more |

## Protection against false positives

- **Rate limit:** at most one speciation per parent per 30 days.
- **Hold:** the human may put a hold on speciation for a member (up to 60 days) by a wall to that member, for
  example during a migration when everything is in flux.
- **Concrete request:** the certification request quotes the triggers with numbers, the proposed boundaries (paths and
  data objects) and predicted post-seeding values, so the result can be checked (`FALSIFIABLE_TESTS.md`).

## Protection against false negatives

- **Blind-spot audit:** monthly, each parent runs its own trigger check. Zero triggers in 90 days while its sub-domain
  count grew suggests a measurement gap; tell the root.
- **Cross-member comparison:** a member with unusually few triggers compared with members of similar size is worth a
  look.

If you cannot measure a trigger, you cannot defend a speciation. Measure first, then seed.
