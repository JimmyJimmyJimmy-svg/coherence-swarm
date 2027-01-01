# Glossary

Each term is defined once here. Other files in the kit use it without redefining it. Rule ids (F-CT-k, F-DRIFT-k,
SA-k, SW-k) are defined in `FORMULAS.md`; BA-k in `canon/BOUNDARY_ALIGNMENT_CANON.md`; trigger ids T1-T5 in
`SPECIATION_TRIGGERS.md`; F1-F8 in `FALSIFIABLE_TESTS.md`; AB-USP-k and AB-BRO-k in `ANTI_BINDERS.md` and
`BROKERING.md`; pattern ids P-* in `CANON_INDEX.md`.

## Symbols

| Symbol | Read as | Meaning |
|---|---|---|
| CL(A) | coherence of A | How well pattern A keeps its defining features under the worst likely disturbances. |
| B_th | throughput budget | Cost of moving things: transport, I/O, calls, tokens, time. The gradient part of flow. |
| B_cx | complexity budget | Cost of internal coordination: dependencies, shared objects, channels, members. The cycle part of flow. |
| B_leak | leakage budget | Cost of loss across the boundary: escaped bugs, unvalidated input, lost context, drift. |
| B(A) | budget vector | (B_th, B_cx, B_leak) of A. |
| λ_th, λ_cx, λ_leak (Λ) | prices | How expensive one unit of each cost is now. Only their ratios matter. |
| ⟨Λ, B(A)⟩ | weighted cost | λ_th·B_th + λ_cx·B_cx + λ_leak·B_leak. |
| Sel(A) | net worth of A | CL(A) − ⟨Λ, B(A)⟩. A pattern keeps existing only if Sel(A) ≥ 0. |
| H_min | bottleneck budget | The cost axis that limits a pattern most right now. Fix it first. |
| N_eff | effective number of inputs | n / (1 + (n − 1)·ρ): what n correlated inputs are worth as independent ones (SW-3). |
| ρ (rho) | correlation | How alike two inputs are. Same model, same prompt: close to 1. |
| μ, r_d | integration rate, disturbance rate | How fast surprises are absorbed, and how fast they arrive (SW-4: μ ≥ r_d). |
| A1–A10 | priors | The theory's ten starting assumptions (`COHERENCE.md` §4). |
| B1–B7-R | axioms | Seven working axioms derived from the priors (`COHERENCE.md` §4). |
| F, B, S1, S2 | strata | Fast sessions; boundary layer; member charters and canon; root charter, shared rules, theory and kit (`canon/SWARM_ARCHITECTURE_CANON.md`). |
| L0–L3 | levels | Depth in the member tree: root 0, stewards 1, sub-roots 2 and 3. |

## Terms

**ACK.** The wall a parent writes after reading a new member's handshake and re-checking its ownership. Work starts
only after it.

**Active loop.** An open piece of work a long-running member is tracking, with what to do on success, failure and
timeout. At most 5 (`OPERATIONS_CANON.md` §3).

**AGENTS.md.** A symlink to a member's `CLAUDE.md`, so agent CLIs that read `AGENTS.md` load the same charter.

**Anti-binder.** The main alternative you rejected, or a habit that pulls against the binder, recorded with why and
what would revive it. Every wall has an `anti_binder` field: `{statement, why_rejected, resurrection_condition}`
(F-DRIFT-5, `ANTI_BINDERS.md`).

**Archive (pillar).** Append-only canon history: `archive/<member-id>/<stamp>_<sha8>/CANON.md` plus
`archive/index.jsonl`. Also: moving a pruned member to `.archived/` instead of deleting it.

**ASSUMPTION (tier).** A starting point of the theory, or a claim resting only on one. Not proven (`README.md`).

**Balance point.** The option on the frontier where the last unit of effort on each axis buys the same coherence per
unit of price. The source calls it the selected equalization point (SEP).

**Binder.** The strongest pattern in a system, the reason the rest holds together, stated in one sentence. Each
charter opens with its member's binder; a child's binder is its parent's, scoped.

**Boundary.** The interface between a pattern and its neighbours (the source calls it a domain wall). Mismatch there
is a cost; at member boundaries it is linear in mismatched shared objects (SA-5, BA-1).

**Boundary card.** A versioned description each side of a boundary publishes: shared objects, read and write surface,
return contract, tick, limits, failure behaviour, identity, binder (BA-3).

**Boundary layer.** Briefs, returns, walls, patches, surprises and state files: where fast session work becomes slow
written change.

**Brief.** The instructions given to a dispatched member or a helper. It frames the question, not the answer (F-CT-7).

**Brokering.** Asking the root to connect you with a member in another branch that already has a capability. The
**requester** asks, the root matches on **capability tags** (labels in each member's state), the **donor** answers with
a reference; the requester copies, never imports (`BROKERING.md`).

**Canon.** What a member or the organism has learned and decided to keep, with tiers and retraction triggers. Each
member's `CANON.md`; organism-wide releases in `canon/`.

**Canon-fill.** The list of patterns from `CANON_INDEX.md` a new member must adopt, given in its certification and
written into its charter.

**Canon index.** `CANON_INDEX.md`: the table of patterns new members inherit, and when each is mandatory.

**Certification.** The certifier's answer to a speciation request: CERTIFIED, REFINEMENT_REQUIRED or REJECTED, with the
canon-fill. `organism speciate certify` handles the request and answer walls.

**Certifier.** The member that reviews speciation requests against the canon index. The root by default; a dedicated
`steward-canon` if you create one. Never the requesting parent.

**Channel.** A directory of handoffs from one member to another: `walls/<from>-to-<to>/` (likewise in `patches/`).

**Charter.** A member's `CLAUDE.md`: binder, inheritance, ownership, anti-binder, channels, phases, canon-fill, and its
own numbered rules.

**Checker.** A separate session that tests work from the artifacts, not from the author's claims (SA-2b, SA-3).

**Child.** A member directly below another in the tree. Its **parent** is the member it was seeded from.

**Citation.** An entry in a wall's `citations` list: a rule id plus how it applied. A bare id is not a citation.

**Coherence.** See CL(A).

**CONVENTION (tier).** A chosen starting value with no derivation. Refit from your own data. Older text says
CONVENTIONAL.

**Dashboard.** `state.json` in each pillar directory, rebuilt by `organism refresh` (normally every 15 minutes by cron).

**Decision log.** A member's append-only record of decisions, each with its rationale and rejected alternative; the
state file keeps the last 10.

**Decorrelated input.** An input unlike the others: a different framing, or a different model or pipe. It raises N_eff
more than another same-model run.

**Dispatch.** Starting a member session, always through `organism water` (the one gate).

**Disturbance.** A local push on a pattern from a neighbour. The source calls it a poke.

**Drift.** Working assumptions sliding away from the rules or from reality. The F-DRIFT rules catch it.

**Editor.** A part that detects mismatch between sub-parts and repairs it: tests, gates, checkers, sensors, the certifier.

**Escalation.** Passing a decision up: to the parent, and to the human only for the cases in `OPERATIONS_CANON.md` §8.

**Evidence words.** How well an entry in a member's notes or canon is supported: `seen-once` (one session or case),
`repeated` (seen again, same kind of agent), `confirmed` (checked by an independent means: a test, a checker, another
model). They describe evidence for a note; tiers describe rules.

**Frontier.** The patterns whose net worth is exactly zero, on the edge of surviving.

**Gate.** An automatic check that blocks a step when a rule is broken (SW-11). `organism water` is the dispatch gate; it also holds every start to the spend limits.

**Gradient-form measure.** A measure built as "value at B minus value at A" for one per-node quantity. It sums to zero
around every loop, so it says nothing about loops (F-CT-15).

**Handshake.** A new member's first wall to its parent, after writing its initial state.

**HANDOFF.md.** The note a member writes when winding down, so the next session can continue.

**Heartbeat.** The state field a running member updates at each checkpoint (session id, pid, last pulse, pipe). A
stale heartbeat with a dead pid means a crash.

**Helper.** A short-lived sub-agent launched inside a session to do one unit and return. Not a member.

**Hibernation.** A member kept but not dispatched, because its sub-domain is dormant rather than gone.

**Human.** The person who runs the organism (some files say "owner"). Decides on spending, publishing, deploying,
sending outside the machine, and bound exceptions.

**Kit.** The cloned toolkit repository (`$KIT`): code, templates, rules, theory. Never written at run time.

**Lap.** One round of a loop, recorded with how much is still open and, best, what is (`organism loop lap`).

**Leakage.** See B_leak. Always above zero (A9); the goal is low enough, never zero.

**Lens.** The scope, method and resolution of an analysis. Levels 0-4 (`COHERENCE.md` §6).

**Level.** A member's depth: root 0, steward 1, sub-roots 2 and 3. Bounded at 3 (CONVENTION).

**Long-running member.** A member that runs its cycle autonomously until its resource meters fall, then winds down
(`OPERATIONS_CANON.md` §3). The source calls this "safemax".

**Loop.** A feedback cycle: it senses disturbances and carries information around (test → fix → test).

**MATHS (tier).** A standard mathematical fact with a known proof.

**Member.** A persistent part of the organism with a charter, state, channels and a registry entry: the root, a
steward or a sub-root. Its **member id** is its kebab-case name.

**Organism.** Your directory of members, channels and state, created by `organism init` (`$ORGANISM_ROOT`). Also the
whole system of members working together.

**Owns.** A member's write globs in the registry. Disjoint across members; the registry is authoritative.

**Patch (pillar).** A reviewable bundle for a structural change in another member's tree:
`patches/<src>-to-<dst>/<stamp>_<desc>/` with manifest, patch files, new files and verification evidence. Applied by
the owner with `organism patch apply`.

**Pattern.** Anything you can recognise again: a product, a module, a workflow, a member, a session. In
`CANON_INDEX.md`: a proven practice members inherit.

**Phase.** A long-running member's mode: NORMAL, CONSERVE, WIND_DOWN, STOP.

**Pillars.** The four shared directories: walls, patches, surprises, archive. The only state shared across members.

**Pipe.** The agent CLI a member runs on: `claude`, `codex`, `gemini`, `open` (open-weight models through OpenCode),
`antigravity` or `grok`. Set per member in the registry.

**PRELIMINARY (tier).** A rule from one session or one case.

**Promotion.** Turning a recurring helper task into a persistent member (SW-12).

**PROVISIONAL (tier).** A working rule used by the authors, backed by the theory and their records, not validated
elsewhere. Same as "working rule".

**Prune.** Dissolve a member: archive its tree and channels, mark it ARCHIVED in the registry (`SEEDING_PROTOCOL.md` §5).

**Reference.** A written artifact sessions read and that changes slowly: charters, canon, shared rules, theory, kit.

**Registry.** `.organism/registry.json`: the one list of members. Nothing else hard-codes member names.

**Request.** One thing the owner asked for, recorded as a wall from `owner` to `root`. Its id follows the walls,
patches, sessions and loops it causes (`organism request show`).

**Resource meters.** Money, tokens, time and machine: what a long-running member watches to choose its phase. Not cost
axes.

**Resume.** Continuing a finished session with a correction, through the gate, on pipes that support it.

**Root.** The level-0 member. Talks to the human, holds the organism's binder, seeds stewards, brokers knowledge.

**Scout.** A member that looks into one question for a triad, alone, hands in findings with evidence, and ends. It does not
count as a child of root and knows of no other scout.

**Seam.** Where two units' or members' work meets. Seam defects come from shared objects that do not match.

**Seed (seeding).** Creating a new member; same as speciation. The **seed wall** is the parent's first wall to it.

**Sel.** See Sel(A). The **selection gate**: keep a thing only if Sel ≥ 0 (F-CT-5).

**Sensor.** A scheduled check that measures some part of the organism (a dashboard refresh, a drift scan). Each needs a
liveness check run by another process (SW-10).

**Shared core.** The schema, shared module or signatures written before a split and frozen for the wave (SA-4).

**Six parts.** Scaffold, binder, loops, boundaries, editors, leakage (`COHERENCE.md` §5).

**Scaffold.** The stable structure a pattern sits on. Also: the setting in which a claim holds (F-CT-1).

**Slow change.** A change to a reference; it follows SW-8 (tier, single writer, archive, retraction trigger).

**Speciation.** Creating a new persistent member under a parent (`SEEDING_PROTOCOL.md`). Requires triggers or a
recorded reason, certification, and the bounds.

**Standing block.** The generated rule text every dispatch carries, rendered from `rules/source.json` (SW-7).

**State file.** A member's `.swarms/state.json`, written only by that member, atomically.

**Steward.** A level-1 member owning one cluster of related domains, between the root and the sub-roots. It bounds how
much any one member must read.

**Stratum.** A layer by how long its artifacts persist: F, B, S1, S2.

**Sub-root.** A level-2 or level-3 member owning one domain or sub-domain, under a steward or another sub-root.

**Surprise (pillar).** A report of a disturbance the canon did not anticipate: `surprises/<originator>/<stamp>_<desc>.json`,
urgency routine | elevated | critical. Not a failure: the main sign of where something new has appeared.

**Tick.** A repeating disturbance that serves as a clock: a test run, a cron refresh, a release.

**Tier.** How sure we are of a rule or claim: MATHS, ASSUMPTION, PRELIMINARY, PROVISIONAL, VALIDATED, CONVENTION
(`README.md`).

**Triad.** Three scouts on different makers' models answering one question apart from each other (SW-3). Their findings are
compared with names hidden, lap by lap, until nothing is open, a tension holds, or the limit is reached
(`docs/OPERATIONS.md`).

**Trigger.** A measured condition that justifies speciation (T1-T5), brokering (K1-K4) or a pivot.

**Urgent signal.** A signed file `walls/URGENT_<member-id>.json` that the project hook shows to the running member
before its next tool call (`organism urgent send`). For "stop now" only.

**VALIDATED (tier).** Three or more independent inputs, at least one decorrelated, measured in more than one setting.
Nothing in this folder has reached it.

**Wall (pillar).** A JSON handoff file `walls/<from>-to-<to>/<stamp>_<TYPE>.json` with
`{id, source, target, type, status, created_at, citations, payload, result, anti_binder}`.

**Wave.** One round of helpers launched together and merged together.

**Working rule.** Same as PROVISIONAL.

**Write set.** The paths a member or helper may write. Parallel write sets must be disjoint (SA-1).
