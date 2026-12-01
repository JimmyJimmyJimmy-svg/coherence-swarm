# Canon index: patterns a new member must inherit

This index lists patterns an organism has found worth carrying into every member they apply to. The certifier reads it
for every speciation request (`OPERATIONS_CANON.md` §7) and classifies each pattern MANDATORY, RECOMMENDED, OPTIONAL or
NOT-APPLICABLE for the proposed member; the result is the **canon-fill** written into the new member's charter.
Existing members re-check it monthly. `organism speciate certify` reads the table below by path.

Status: every pattern here is PROVISIONAL (it held in one organism; F-CT-2). Your organism adds its own patterns
(§3). Details, checks and anti-patterns: `patterns/<id>.md`.

## 1. The table

Format (stable; tools parse it): one row per pattern between the markers, four columns. `When MANDATORY` is
`always`, a condition, or `never` (then the pattern is RECOMMENDED when its condition holds). `Check` is what the
certifier or the member verifies, one line.

<!-- canon-index:begin -->
| Pattern id | Name | When MANDATORY | Check |
|---|---|---|---|
| P-INF-01 | Wall-mediated coordination | always | Charter lists inbound and outgoing wall channels; walls carry citations and anti_binder. |
| P-INF-02 | Three channels: walls, patches, surprises | always | Charter says how the member sends structural changes (patches) and the unforeseen (surprises). |
| P-INF-03 | Canon with archived history | always | Member has CANON.md; archive has a snapshot of it after its first change. |
| P-INF-04 | Long-running state and phases | always | `.swarms/state.json` has phase, heartbeat, decision_log, active_loops; charter names phase thresholds. |
| P-INF-05 | Seeding protocol | always | Request quotes triggers with numbers (or planned / promotion); depth, child count, slug and disjoint owns pass. |
| P-INF-06 | Disjoint ownership over a shared foundation | when the member shares code or data with siblings | Shared part has one owner; others change it only by patch or wall; owns globs do not overlap. |
| P-INF-07 | Independent checker before done | when the member's output reaches a human outside the organism | Charter requires a separate checker session (SA-2b) and its verdict in the return wall. |
| P-INF-08 | Human-sovereign gate | when the member can spend, publish, deploy or send outside the machine | Charter lists the actions that need the human's go, and the member has no path that skips it. |
| P-OBS-01 | Non-degenerate observable | when the member defines a metric, sensor, health check, scorer or task label | Each observable is shown non-zero on real data and is not of gradient form (F-CT-15), recorded before use. |
| P-OBS-02 | Three-budget scoring | when the member composes multi-dimensional costs or scores | Costs reported per axis (throughput, complexity, leakage), never summed before diagnosis. |
| P-OBS-03 | Selection gate before action | always | Decision log entries state what an action adds and costs per axis, and the rejected alternative. |
| P-OBS-04 | Pre-registered pivot triggers | when the member runs long-horizon bets or several strategic options | Each bet has a written trigger and the sensor that will detect it, before work starts. |
| P-RES-01 | Look outside before deriving | when the member scopes a method new to the organism | Charter or first wall names the outside practice consulted, or records that none was found (F-CT-16). |
| P-RES-02 | Honest scope boundary | when the member makes empirical claims | Each claim names its setting, sample and what it does not cover (F-CT-1, F-CT-2). |
| P-BLD-01 | Role-template library | when the member runs a multi-stage pipeline | Each stage fires from a versioned template with role, input contract and output contract. |
| P-BLD-02 | Locked design contract | never | Branded multi-page output reads one locked token file; pages do not redefine tokens. |
| P-BLD-03 | Preview as design contract | never | Multi-page UI work builds from approved preview pages; post-build sample compared with previews. |
| P-BLD-04 | Parallel specialist analysis | never | Problem analysis before a build runs as independent specialists with disjoint roles, merged once. |
| P-BLD-05 | Strict stage gating | when a multi-stage pipeline advances automatically or charges per stage | A stage completes only if its dispatch record exists and its DONE marker is newer than the dispatch. |
| P-BLD-06 | Identity verification gate | when the member acts on named outside targets (companies, people, sites, accounts) | Target identity verified against at least two independent sources and logged before generation starts. |
| P-BLD-07 | Banned-phrase check on generated public text | never | Generated text for outside readers passes a maintained list of filler and machine-sounding phrases. |
<!-- canon-index:end -->

## 2. How the certifier classifies

- `always` → MANDATORY for every new member.
- A condition → MANDATORY if the request's scope meets it, otherwise NOT-APPLICABLE.
- `never` → RECOMMENDED if the pattern file's "Applies to" matches the scope, otherwise OPTIONAL or NOT-APPLICABLE.
- The certifier may raise a RECOMMENDED pattern to MANDATORY for one request, with a reason in the certification wall.
  It may not lower a MANDATORY one; only a change to this index can.

The canon-fill in the new charter lists each MANDATORY and RECOMMENDED pattern with how the member will meet it.

## 3. Adding a pattern

1. The member where the pattern proved itself sends a `CANON_PATTERN_PROPOSAL` wall to the certifier: the pattern, the
   evidence (what failed before, what changed after, how measured), its scope, its cost, and its anti-patterns.
2. The certifier labels its tier (SW-3: one session → PRELIMINARY; several same-model inputs → PROVISIONAL; three or
   more including a decorrelated one, in more than one setting → eligible for VALIDATED).
3. If accepted: add a row above and a `patterns/<id>.md` file, archive the previous index, and send a sync wall to the
   members it applies to.
4. Retire a pattern that stopped paying: mark the row's check `DEPRECATED: <reason>` for one cycle, then remove it and
   keep the pattern file with the reason.

Every pattern needs its origin and evidence. A pattern without them is rejected.

## 4. Monthly sync for existing members

Each member scans this index and records, for each pattern it has not adopted, ADOPT, REJECT (with a reason citing an
id) or DEFER (with a trigger), in its CANON.md. A member that never syncs is drifting (`ANTI_BINDERS.md` AB-USP-5).
