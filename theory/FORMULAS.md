# Rule ids

<!-- rules v1 sha256:0de57d6a — generated from rules/source.json; do not hand-edit -->

These are the rule ids the organism's charters, prompts, hooks and walls cite. Terms are defined in `GLOSSARY.md`; the ideas behind them are in `COHERENCE.md`.

Each entry gives the name, what it rests on, its tier, when it fires, and what to do. Tiers: MATHS (a proven fact), PROVISIONAL (a working rule from the authors' experience running agent organisms), PRELIMINARY (one setting only), CONVENTION (a chosen starting number, to be refit from your own use). None of the rules has yet been tested outside the authors' own organisms; treat your organism's results as new evidence.

This file is generated from `rules/source.json` by `rules/render.py`. Edit the source, not this file.

---

## Core rules F-CT-1 to F-CT-16

Working rules derived from the theory (COHERENCE.md). PROVISIONAL unless stated otherwise.

### F-CT-1 PATTERN-LOCALITY
Rests on: A3 (a pattern exists relative to its surroundings). Tier: PROVISIONAL.
**Fires on:** any claim that something wins, is best, is optimal or works.
**Do:** Name the setting (the scaffold) in which the claim holds. 'The new importer is faster' means nothing until you say on which data, which database size, which machine. A claim with no setting is a category error: rewrite it with the setting or drop it.

### F-CT-2 MECHANISM-CROSS
Rests on: A5 (selection discriminates). Tier: PROVISIONAL.
**Fires on:** any claim that something holds in general ('always', 'in every module', 'for every user').
**Do:** Count the distinct settings you actually measured. One setting gives a PRELIMINARY claim only; say so. Several runs of the same model on the same input are close to one setting, not several (SW-3).

### F-CT-3 HODGE-ORTHOGONALITY
Rests on: B4 and the three-way split of costs (COHERENCE.md). Tier: PROVISIONAL (the gradient/cycle split of a network flow is MATHS; treating boundary leakage as a third, separate axis is an assumption).
**Fires on:** any diagnosis of a cost or a problem.
**Do:** Say which of the three costs it is: throughput (B_th: moving work and data), complexity (B_cx: internal coordination, dependencies), or leakage (B_leak: what is lost or exposed at a boundary). Do not merge them. 'The handoff lost the test command' is leakage, not throughput, even though it causes rework.

### F-CT-4 IRREDUCIBLE-OPENNESS
Rests on: A9 (there is always a disturbance not yet captured). Tier: PROVISIONAL.
**Fires on:** any done, complete, final, fully tested or deployed claim.
**Do:** State what was checked and what is known to remain open. The goal is to be worth more than the cost (Sel >= 0), never zero leakage. Write 'shipped; known gaps: X, Y' rather than 'done'.

### F-CT-5 SEL-GATE
Rests on: the selection test Sel(A) = CL(A) - <λ, B(A)> >= 0. Tier: PROVISIONAL.
**Fires on:** every keep-or-kill decision and every go/no-go gate.
**Do:** Write down what the thing adds and what it costs on each axis, weighted by the current exchange rates (the λ weights). Keep it only if it is worth its cost. When a gate is scored on several criteria, the default bar to proceed is a majority (3 of 5; CONVENTION). Killing a feature, a member or an approach that fails the test is a normal outcome.

### F-CT-6 BINDER-INCLUSION
Rests on: lens theory (COHERENCE.md). Tier: PROVISIONAL.
**Fires on:** every analysis and every brief.
**Do:** Make sure the scope includes the dominant pattern nearby (the binder). Default to a level-3 lens for decisions; a brief to another session gives at least level-2 context: what the work touches and the strongest thing it depends on. Where a decision belongs to the owner (spending, publishing, anything sent outside the machine), the owner is the dominant pattern: include them by asking, never by guessing their answer.

### F-CT-7 FUNCTORIALITY
Rests on: B2 (processing cannot create information). Tier: PROVISIONAL.
**Fires on:** every delegation to another member, helper or reviewer.
**Do:** Give the goal, the constraints, the evidence and what has been ruled out. Do not give your conclusion as the task: a brief that already contains the answer gets that answer back, and the delegate's judgment is lost. Give a reviewer the artifact, not your opinion of it.

### F-CT-8 POLYCRYSTALLINE-TAU
Rests on: boundaries between domains (COHERENCE.md). Tier: PROVISIONAL; the cost form is PRELIMINARY.
**Fires on:** every interface design: an API, a file format, a wall schema, a package boundary, a UI convention.
**Do:** Match the neighbour's conventions; misalignment costs at every crossing. The name comes from grain boundaries in metals, where boundary cost grows with the square of the misalignment angle. That formula does not carry over to software or agent organisms: there is no angle. Here the cost grows in proportion to the number of shared objects that do not match (field names, types, versions, conventions), weighted by how much depends on each (SA-5). Count the mismatches and remove them.

### F-CT-9 ADAPTATION-REQUIRED
Rests on: A10 (survivors reorganise). Tier: PROVISIONAL.
**Fires on:** any 'no change needed' or 'it works, leave it' conclusion.
**Do:** Check the conclusion against current disturbances (open walls and surprises, dependency updates, new usage). A setup that was right last month may now be suboptimal, and a static suboptimal setup does not last. 'No change' is allowed only with a reason that refers to current evidence.

### F-CT-10 LOCAL-ADDITIVITY
Rests on: B4 (independent parts' costs add). Tier: PROVISIONAL.
**Fires on:** every decision about modules, members, or how to split work.
**Do:** Split along disjoint parts. Parts that share nothing have costs that simply add, so each can be improved alone. This is why every member owns a disjoint set of paths.

### F-CT-11 RESERVED
**Do:** Reserved. This id covers the order of steps in a research procedure that is not part of the toolkit; it is kept so the numbering stays stable.

### F-CT-12 SENSORY-GROUND-TRUTH
Tier: PROVISIONAL.
**Fires on:** any claim that something is running, landed, merged, deployed, passing or present.
**Do:** Check it now with a tool (`ls`, `git log`, `ps`, the test runner, a request to the running service) before you state it or act on it. Memory, notes and earlier messages are not evidence of the current state.

### F-CT-13 SELECTION-PRESSURE-ALIGNMENT
Rests on: A5-A8, B1, B3, B4, B7-R. Tier: the statement has a proof sketch only; the operational form is PROVISIONAL.
**Fires on:** before you build machinery aimed at one cost axis (a cache, a coordination layer, a monitoring loop).
**Do:** Statement: if spending more on a cost axis does not change how well a task is done, that axis has weight zero for that task, and machinery aimed at it cannot help. In order, cheapest first: (1) check the signal you plan to act on is not trivially zero or constant (F-CT-15); (2) check on real data that it varies with the outcome you care about; (3) check with a quick, simple test that acting on it beats doing nothing. Build only if all three pass.

### F-CT-14 CANON-CONTINUITY
Rests on: A10, F-CT-12. Tier: PROVISIONAL.
**Fires on:** every design proposal, new module, fix or experiment.
**Do:** Read the member's CANON.md and search the organism and the toolkit for an existing solution before writing a new one. Rediscovering something already solved is leakage at the organism's own memory boundary, and it repeats unless someone reads first.

### F-CT-15 OBSERVABLE-NON-DEGENERACY
Rests on: a MATHS fact: a quantity defined as 'value at B minus value at A', for one value per point, sums to zero around every closed loop. Tier: the fact is MATHS; the rule is PROVISIONAL.
**Fires on:** before you rely on any metric, health signal, test oracle, score or task label.
**Do:** Check on real data that it is not zero, constant or trivially fixed: if it never moves it cannot tell you anything. If the measure is just the change of one quantity between two points ('value later minus value now'), it carries no information about loops or cycles: do not build loop-aware or coordination-aware machinery on it; start from a simple throughput approach. This applies to targets and labels as well as inputs. Write the measure out as a formula of what you record and ask whether it reduces to that form.

### F-CT-16 LITERATURE-SCAFFOLD-INCLUSION
Rests on: F-CT-9, F-CT-10. Tier: PROVISIONAL.
**Fires on:** before you design a method for a problem that is new to the organism.
**Do:** Look for an established method first: a standard, an RFC, a well-known algorithm, a published practice. Importing a working method is cheap; re-deriving one is expensive and usually worse. Cite the source you imported.

---

## Drift guards F-DRIFT-1 to F-DRIFT-5

Drift is when a session's working assumptions slide away from the rules or from reality. These guards catch it. Tier: PROVISIONAL.

### F-DRIFT-1 CONTRADICTION-STOP
Tier: PROVISIONAL.
**Fires on:** a wall contradicts what you remember, a check contradicts a claim, or a known failure pattern starts to repeat.
**Do:** Stop. Reread the relevant rule. Re-check the facts with a tool (F-CT-12). Then continue or abort. Do not pick whichever version is more convenient.

### F-DRIFT-2 VERIFY-BEFORE-RECOMMEND
Tier: PROVISIONAL.
**Fires on:** you are about to act on a remembered file, process, flag, branch or wall.
**Do:** Confirm it exists now (`ls`, `grep`, `git`, `ps`) before you act or recommend. 'I remember X' is not 'X exists'.

### F-DRIFT-3 CITATION-REQUIREMENT
Tier: PROVISIONAL.
**Fires on:** you write a wall or a brief for another session.
**Do:** List the rule ids that apply and how, in the `citations` field. Example: `F-CT-12: tests passed at commit abc123`. A wall without citations is malformed; the receiver may send it back.

### F-DRIFT-4 REINJECTION-ON-HIGH-P
Tier: PROVISIONAL.
**Fires on:** you change where the rules are loaded.
**Do:** Keep the must-hold rules present wherever a session reads them while working: the member charters, the dispatch prompt and the hooks. Rules held only in memory get overridden by recent messages. Removing any one of these sites is drift. Generate the copies from one source (SW-7) and enforce must-hold rules with gates (SW-11).

### F-DRIFT-5 ANTIBINDER-STATEMENT
Tier: PROVISIONAL.
**Fires on:** you write a wall.
**Do:** Fill the `anti_binder` field: `{statement, why_rejected, resurrection_condition}`. Name the main alternative you did not take, why you rejected it, and what evidence would make you revisit it. This keeps rejected options visible so the next session neither takes them by accident nor ignores them forever.

---

## Splitting work across helpers SA-1 to SA-12

A parent is any session that hands part of its work to short-lived helpers (sub-agents) and merges their results. A wave is one round of helpers launched together. Tier: PROVISIONAL, from the authors' records of several hundred helper launches and one small controlled test with one model family. Numbers are CONVENTIONS. Measured in that test: a helper costs about 25,000 tokens and about a minute even for a trivial task; on small work, splitting cost two to four times as much and was slower; going from 4 to 8 helpers on the same work cost 44% more with no time gain.

### SA-1 UNIT
Rests on: B4. Tier: PROVISIONAL.
**Fires on:** you plan a wave of helpers.
**Do:** Units that run in parallel have disjoint write sets (side effects included), or read disjoint scopes and merge in an order-independent way. No unit needs another unit's output inside the same wave. Each unit has its own acceptance check and everything it needs is in its brief.

### SA-2 GATE
Rests on: F-CT-5. Tier: PROVISIONAL; numbers are CONVENTIONS.
**Fires on:** you consider splitting work.
**Do:** Splitting is a decision you justify, never a default. Split build or research work only when (i) each unit is worth roughly 5 minutes of single-agent work and the whole split roughly 15, or (ii) one agent would otherwise have to hold more context than it can work with (bulk reading the parent need not keep, long builds; reasoned, not yet measured). Below both triggers one agent does the work. Override with a written reason. Splitting buys time and parent context, not lower cost.

### SA-2b CHECKING IS EXEMPT
Rests on: F-CT-12. Tier: PROVISIONAL.
**Fires on:** you are about to call outside-facing work done.
**Do:** An independent check by a separate session is exempt from the SA-2 size gate; in the authors' test it was the cheapest helper and its value did not depend on task size. It is required before any done or shipped claim on anything an outside person will see.

### SA-3 CLASS
Rests on: B2, B5, F-CT-7. Tier: PROVISIONAL.
**Fires on:** you brief a helper.
**Do:** Declare each helper a decomposition unit (gets the shared core) or a checker (gets the artifacts, paths and return format; the author's claims are withheld or labelled as claims). Whether a checker should see the author's claims at all is an open question.

### SA-4 SHARED CORE FIRST
Rests on: SW-2. Tier: PROVISIONAL.
**Fires on:** coupled work is about to be split.
**Do:** The parent writes the shared core itself (schemas, shared module, signatures) before splitting, passes it by path, and does not change it during the wave. Write a separate reference document only when no such core can be written first.

### SA-5 COUPLING FORM
Rests on: F-CT-8. Tier: PRELIMINARY form.
**Fires on:** you estimate the cost of a boundary between sessions.
**Do:** The cost is discrete and grows in proportion to the number of shared objects whose versions or meanings do not match, weighted by how much depends on each. Two helpers writing the same path is forbidden. The quadratic angle form does not apply.

### SA-6 WIDTH
Rests on: SA-2. Tier: PROVISIONAL.
**Fires on:** you choose how many helpers to launch.
**Do:** Width is the number of units that pass the SA-2 gate, limited by how much the parent can read back and by machine resources and credit. Never split finer because a limit allows it. There is no fixed width.

### SA-7 NO MID-FLIGHT RELAY
Tier: PROVISIONAL.
**Fires on:** a helper needs a correction during a wave.
**Do:** Helpers do not read each other's work during a wave. To correct something, the parent issues a new version of the shared core, re-issues the affected units and re-checks. After three re-issues, escalate.

### SA-8 RETURN AND SEAM CHECK
Rests on: F-CT-3, F-CT-12. Tier: PROVISIONAL.
**Fires on:** helpers return.
**Do:** A helper returns a short summary plus a manifest (files written, claims, shared objects used, assumptions, deviations, what was not verified, which shared-core version). Detail goes to disk. Returns have a size budget. The parent compares manifests on shared objects and declared against actual writes, re-checks blocking claims, never averages contradicting claims, and fixes by re-issue or records the disagreement.

### SA-9 VERIFY
Rests on: F-CT-2. Tier: PROVISIONAL.
**Fires on:** you rely on a check.
**Do:** Agreement between sessions of the same model is not proof. Checkers get the raw artifacts. For high-stakes checks use a decorrelated checker: at minimum a different framing; a different model where available.

### SA-10 DEPTH
Tier: PROVISIONAL.
**Fires on:** a helper wants helpers.
**Do:** One level. Helpers do not launch their own helpers.

### SA-11 SINGLE WRITER AND PROMOTION
Rests on: SW-9, SW-12. Tier: PROVISIONAL.
**Fires on:** a helper would write canon, walls or state.
**Do:** Canon, walls and state are written by the parent member only, never by its helpers. A recurring helper task becomes a persistent member when what it needs must persist across sessions (SW-12).

### SA-12 ENFORCEMENT
Rests on: SW-11. Tier: PROVISIONAL.
**Fires on:** you launch a wave.
**Do:** Before a wave, write a plan record: why you split and the size estimate per unit. Enforce with a hook and a log check; self-report alone is not enough. Record tokens and time per helper and estimate against actual so the SA-2 numbers can be refit. In return walls record `fanout: {used, units, why}`.

---

## Organism architecture SW-1 to SW-12

These rules treat an organism as layers that change at different speeds: fast sessions (F), the boundary layer of prompts, returns and walls (B), slow member-level references such as charters and CANON.md (S1), and the slowest shared references: the root charter, the theory and the toolkit (S2). Tier: PROVISIONAL, from one organisation; constants are CONVENTIONS or not yet fitted.

### SW-1 STRATA
Tier: PROVISIONAL.
**Fires on:** you design or diagnose the organism.
**Do:** Design and diagnose by layer (F, B, S1, S2), not by member rank. Root's session is as fast and forgetful as any other; only what it writes down is slow.

### SW-2 FREEZE
Rests on: averaging theory for fast-slow systems (imported). Tier: PROVISIONAL.
**Fires on:** a fast unit reads a slow reference.
**Do:** A fast unit must see its slow reference as fixed: (unit lifetime) x (reference change rate) much smaller than one. Inside a wave the reference is frozen and versioned (SA-4).

### SW-3 AVERAGE
Rests on: the survey-statistics design effect (imported). Tier: PROVISIONAL.
**Fires on:** you change a slow reference (canon, charter, rules).
**Do:** Independent inputs set a claim's tier; they do not decide whether it may be written. N_eff = n / (1 + (n-1)·ρ). Same-model inputs are highly correlated and add little. Record how many inputs a change rests on and whether any was decorrelated. One session: PRELIMINARY. Several same-model: PROVISIONAL at most. Three or more with one decorrelated: eligible for VALIDATED (if it also meets F-CT-2). Nothing is blocked for lack of inputs; it is labelled.

### SW-4 INTEGRATE
Rests on: A9, A10; queue stability (imported). Tier: PROVISIONAL.
**Fires on:** surprises accumulate.
**Do:** Surprises must be dealt with at least as fast as they arrive. Triage them on a fixed schedule. A growing backlog means the organism has stopped adapting (`surprises/state.json` reports arrival and integration rates).

### SW-5 TICK WINDOW
Tier: PROVISIONAL; constants not fitted.
**Fires on:** you set how often a slow reference is revised.
**Do:** Revise it no more often than the longest piece of work that reads it (and only after enough new evidence), and no less often than its tolerable drift allows. Count ticks in events, not only clock time.

### SW-6 READABLE
Rests on: A7. Tier: PROVISIONAL.
**Fires on:** a slow reference grows.
**Do:** A slow reference must fit one session's reading capacity. Consolidate: remove as well as add; split oversize references into context-sized parts with a generated index.

### SW-7 ONE SOURCE
Tier: PROVISIONAL.
**Fires on:** rules are copied into several places.
**Do:** Rules copied into working contexts are generated from one source; there must be one version. In this toolkit the source is `rules/source.json` and `organism rules check` enforces it.

### SW-8 SLOW-CHANGE GATE
Tier: PROVISIONAL.
**Fires on:** you change a slow reference.
**Do:** Path: finding -> surprise or wall -> triage -> tier label (SW-3) -> single writer -> new version with retraction triggers, old version kept (archive) -> check the reference still matches reality -> regenerate copies (SW-7). Additions consistent with canon go fast; contradictions are weighed over at least two revision cycles. Long-running sessions may run on an older version: know which.

### SW-9 BOUNDARY LAYER
Rests on: B2. Tier: PROVISIONAL.
**Fires on:** you design a channel.
**Do:** Append-only channels (walls, surprises, archive) may have many writers; canon edits have one. Loss across a boundary is bounded by the size of what crosses it, so keep returns compact and put detail on disk. Channels need upkeep (pruning, reply tracking) or they stop being sensors.

### SW-10 SENSE
Rests on: sampling theory (imported). Tier: PROVISIONAL.
**Fires on:** you set up a sensor.
**Do:** Sample each layer at least twice as often as its fastest harmful drift. Every sensor needs a liveness check run by something else. A layer nobody samples is found broken only by chance.

### SW-11 GATES, NOT TEXT
Tier: PROVISIONAL.
**Fires on:** a rule must hold.
**Do:** A must-hold rule is enforced by a gate (a check script, a hook, a CI step). In the authors' records every recurring failure they traced got past the written rule and was stopped only by a gate.

### SW-12 PROMOTE
Tier: PROVISIONAL; no universal threshold.
**Fires on:** a recurring helper task might become a member.
**Do:** Promotion is a deliberate switch with some resistance to switching back. The deciding factor is how much of the state it needs must persist across sessions. A new member needs its own loop, binder, walls and editors. In this toolkit: `organism speciate` creates it and `organism speciate certify` records the check against the pattern index.
