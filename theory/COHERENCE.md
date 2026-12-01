# Coherence: the ideas behind the rules

This page explains the ideas in order. Each section ends with what it means for the work your organism does (products,
code, research) and for the organism itself (root, stewards, sub-roots, helpers). Terms in **bold** are defined in
`GLOSSARY.md`. Tiers (MATHS, ASSUMPTION, PROVISIONAL, CONVENTION) are explained in `README.md`.

## 1. Patterns, disturbances, ticks

A **pattern** is anything you can recognise again: a regularity that stays the same enough to be called the same
thing. A product is a pattern. So is a user's daily workflow, a module of code, a member of the organism, and a single
agent session.

A **disturbance** (the source calls it a "poke") is a local push on a pattern from something next to it. A bug report,
a failing test, a dependency upgrade, a confused user, a session that runs out of context: all disturbances. They reach
a pattern only through something it touches. Nothing acts at a distance.

A **tick** is a disturbance that repeats, so it can serve as a clock: a test run, a release, a cron refresh, a wake
timer. There is no global clock. Each part counts its own ticks.

**Coherence**, written **CL**, is how well a pattern keeps its defining features under the worst disturbances it is
likely to meet. An importer with high coherence keeps records correct across bad files, concurrent edits and slow
networks. Low coherence means it breaks under stress.

*For the work:* always name the pattern and the setting. "The importer" is a pattern; "a 50,000-row file with mixed
date formats" is a disturbance it must survive.
*For the organism:* a member is a pattern. A wall it did not read is a disturbance that will reach it later, at higher cost.

## 2. The three costs

Every pattern pays to keep existing. The theory counts that cost on three separate axes, called **budgets**:

| Budget | Symbol | What it measures | In software | In an organism | Reduced by |
|---|---|---|---|---|---|
| Throughput | **B_th** | Moving things: transport, I/O, calls | API calls, queries, data copied, build time | Tokens, wall-clock time, files read, dispatches | Caching, removing redundant hops, parallel independent work |
| Complexity | **B_cx** | Internal coordination: things that must agree | Abstractions, cross-module imports, flags, shared types | Number of members, channels, shared objects several members depend on | Fewer dependencies, no cycles in the wiring, deleting things |
| Leakage | **B_leak** | Loss across the boundary with the outside | Unvalidated input, unhandled errors, confusing UI | Information lost in a handoff, context lost between sessions, drift from canon | Validation, error handling, clear interfaces, writing things down |

**Keep the three apart.** Leakage is not "wasted throughput". A sealed pipeline can move a lot with no leakage; a form
that accepts anything moves little and leaks badly. Fixing one does not fix another, although changing one changes how
much the others are worth.

Where the axes come from (details in `WHY_THREE_BUDGETS.md`):

- **MATHS.** Any flow on a network splits into a part that runs downhill from sources to sinks (gradient) and a part
  that circulates around loops (cycle). This is the Hodge decomposition of a graph.
- **ASSUMPTION.** Leakage across the system's edge is added by the theory as a separate boundary term.
- **ASSUMPTION.** That these three are the *only* costs of persistence.

**Find the bottleneck first.** One budget limits a pattern more than the others at any time: the bottleneck budget
(**H_min**). Optimising another budget wastes effort. A slow page whose real problem is a confusing form (leakage) is
not fixed by caching (throughput).

## 3. The survival test

Each budget has a **price**, λ (lambda): how expensive one unit of that cost is right now. When credit is short,
throughput is expensive. When work is about to reach many users, leakage is expensive.

```
Sel(A) = CL(A) − λ_th·B_th(A) − λ_cx·B_cx(A) − λ_leak·B_leak(A)
```

**Sel(A)** is the net worth of pattern A. The theory claims **a pattern keeps existing only if Sel(A) ≥ 0**. For
software and agent organisms this is an ASSUMPTION used as a decision test. Patterns at exactly zero sit on the
**frontier**. Only the ratios between prices matter (axiom B7-R).

**The balance point.** On the frontier, prefer the option where the last unit spent on each budget buys the same
coherence per unit of price. No cost-neutral shift between budgets would then help. In practice: spend your next unit
of effort where it buys the most coherence per unit of price.

This is a test, not a calculation. You will rarely have numbers. Answer it in words: "What does this change add? What
does it cost on each axis? At current prices, is it worth it?"

*For the work:* a setting nobody uses adds complexity for every future change and buys nothing. Kill it.
*For the organism:* a new sub-root adds focus and frees its parent's context; it costs a charter, channels, state and
read-back. Below a certain load it fails the test (`SPECIATION_TRIGGERS.md`). The same holds for splitting a task
across helpers (SA-2).

## 4. Starting assumptions

Ten priors (A1-A10) and seven axioms derived from them (B1-B7-R). Not proven. Each comes with what would show it false.

| Id | Assumption | It would be false if |
|---|---|---|
| A1 | Patterns are the basic things we reason about. | Nothing could ever be recognised again. |
| A2 | Some patterns persist. | Everything were pure noise. |
| A3 | A pattern exists relative to its surroundings; coherence is measured against neighbours. | A perfectly isolated pattern had measurable coherence. |
| A4 | Disturbances are local. Ticks are disturbances. | Something acted instantly at a distance. |
| A5 | Some patterns survive more than others, and coherence predicts which. | Everything survived equally. |
| A6 | Persisting has a cost. | Something kept its identity with no constraint at all. |
| A7 | That cost has a finite limit. | Something endured unlimited disturbance. |
| A8 | The cost has more than one dimension. | One number captured every cost. |
| A9 | There are always disturbances you have not anticipated. | Something endured every disturbance indefinitely. |
| A10 | Survivors must keep adapting. | A static, suboptimal pattern lasted forever. |

**A9 matters most in daily work.** Nothing is complete. Ship imperfect work, improve it under real pressure, never
claim you are done, and give the unforeseen a channel: the surprises pillar exists because of A9.

| Id | Axiom | Meaning for software and organisms |
|---|---|---|
| B1 | Costs are well behaved (convex, bounded below, growing without limit far from good options). | Optimisation problems have answers. |
| B2 | Processing cannot create information. | Every handoff, summary or transformation can only lose detail. Pass raw evidence where it matters. |
| B3 | Adding an unused part does not reduce cost. | Feature creep, and member creep: an idle sub-root buys nothing. |
| B4 | Independent parts have costs that add. | Split along disjoint boundaries and you can reason about each part alone. |
| B5 | Renaming that changes nothing real changes no cost. | Use standard formats and labels so relabelling is free. |
| B6 | Near a good option, cost rises with the square of the distance from it. | Small deviations are cheap; large ones get expensive fast. |
| B7-R | Only ratios of prices matter. | Absolute scales wash out. |

**Do not smuggle.** Do not assume, without evidence: that users want X, that an audience exists, that a technology
works, that nobody has solved this already, or that adoption follows from shipping. If you find one of these
unsupported in your reasoning, go and get the evidence.

## 5. The six parts of a working system

The theory claims every working system of reasonable size has six parts. For software and organisms that is an
ASSUMPTION; we use the list as a PROVISIONAL checklist. Name all six when you analyse a product, a module or a member.
A missing part is often where the trouble is.

| Part | What it is | In a product | In an organism |
|---|---|---|---|
| **Scaffold** | The stable structure everything sits on. If it shifts, costs keep growing. | Repository layout, toolchain, database, deploy path. | The kit, the organism directory, charters, the registry, the four pillars. |
| **Binder** | The strongest pattern, the reason the rest holds together. State it in one sentence or there is none. | The one thing that makes users come back. | Each member's charter opens with its binder; a sub-root's binder is its parent's, scoped. |
| **Loops** | Feedback cycles that sense disturbances and carry information around. Each adds some complexity. | Monitoring → fix → release → monitoring. | Dispatch → work → return wall → parent review → canon update. |
| **Boundaries** | Interfaces with neighbours. Mismatch there is a cost. | File formats, vocabulary, import and export. | Disjoint write sets (`owns`), wall schema, boundary cards (BA-3). |
| **Editors** | Parts that detect mismatch between sub-parts and repair it. | Type checks, tests, CI. | Independent checkers (SA-2b), gates (SW-11), the certifier, sensors (SW-10). |
| **Leakage** | Always above zero (A9). The goal is low enough that Sel ≥ 0. | Bugs, churn, misunderstanding. | Lost context, unread walls, drift from canon. |

**Editors must keep up.** If mismatch is produced faster than it is repaired, sub-parts drift apart. That is why
checkers are separate sessions and must-hold rules are gates, not text (SW-11).

**Boundaries: align with your neighbour.** A part whose inputs and outputs match its neighbours' conventions has a
cheap boundary. At agent and member boundaries the measured cost is **linear in the number of shared objects that do
not match, weighted by how much depends on each** (SA-5, BA-1). The source theory also has a quadratic angle form,
τ = λ_leak·sin²(Δθ); that form is scoped to scaffolds with an angle order parameter (crystal-like structures) and does
**not** apply to agent, member or swarm boundaries. Do not use angle arithmetic there.

**Keep parts independent.** Cross-dependencies carry an extra complexity cost. Use it as a PROVISIONAL working rule:
modules talk through a contract; members talk through walls.

## 6. Lenses

Any analysis looks through a **lens**: a chosen scope, method and resolution. A lens has its own costs: time to run
(throughput), its own complexity, and what it misses at its edge (leakage). State your lens before you analyse.

**Include the dominant neighbour.** If you accept B6, the cost of leaving a neighbour out grows with the square of its
strength, while including it costs in proportion. Past a crossover, including it is cheaper. The dominant neighbour is
the one most likely past it. Tier: rests on an assumption; the advice is PROVISIONAL.

| Level | Scope | Reliability |
|---|---|---|
| 0 | Excludes all neighbours | Little or no predictive power |
| 1 | Local only, no dominant neighbour | Fragile |
| 2 | Includes the dominant neighbour | Good for a medium horizon |
| 3 | All neighbours exerting real pressure | Captures competing pressures |
| 4 | Calibrated to the balance point | Best available |

**Default to level 3 for decisions. Give any delegated member or helper at least level-2 context** (F-CT-6). Where a
decision belongs to the human who runs the organism (spending, publishing, anything that leaves the machine), that
human is the dominant pattern: include them by asking, never by guessing their answer.

## 7. Two speeds: sessions and references

An organism has things that change at very different rates.

- **Fast (F):** working sessions, of every member and every rank. A context window loses what is not written down.
  The root's session is fast too; only its files are slow.
- **Slow (S1, S2):** written references. S1 = member charters and canon; S2 = root charter, shared rules, theory, kit.
- **Boundary layer (B):** briefs, returns, walls, patches, surprises, state files. Fast evidence becomes slow change here.

In the authors' records most failures sat at the boundary between speeds: a session working from a stale reference, a
lesson never written into a reference, or a reference too large to read. Rules SW-1 to SW-12 handle this
(`canon/SWARM_ARCHITECTURE_CANON.md`).

## 8. An organism is a pattern too

Apply everything above to the organism itself.

- **Scaffold:** the kit plus your organism directory: charters, registry, `.organism/`, the four pillars.
- **Binder:** the root charter's binder. Every member's binder is derivable from it by scoping.
- **Loops:** root → steward → sub-root → work → return wall → review → canon update → next dispatch.
- **Boundaries:** between members (walls, disjoint `owns`), and between the organism and its human (spending,
  publishing, sending) and the outside world (integrations).
- **Editors:** checkers, gates, sensors, the speciation certifier, and the human as final editor.
- **Leakage:** context limits between sessions, walls nobody reads, canon nobody consolidates.

A single member's bottleneck is usually complexity: managing too many sub-domains degrades quality. The hierarchy
(root → stewards → sub-roots, `SEEDING_PROTOCOL.md`) exists to keep each member's complexity bounded, and its own
complexity (channels, read-back) is the price paid for that.

**Compression.** The most coherent organism is the one with the least structure that still does what it must. When in
doubt, do not speciate, do not add a channel, do not add a rule; delete.

## 9. Red lines

Never:

- Add a fourth cost axis on the spot. Decompose first. If a cost truly does not fit, file a surprise describing it.
- Treat leakage as wasted throughput.
- Optimise a budget that is not the bottleneck.
- Assume demand without evidence.
- Skip naming the six parts when you analyse a system.
- Ship, or seed a member, whose binder you cannot state in one sentence.
- Hand over an intermediate result when the final artifact could be produced mechanically from it.
- Claim zero leakage.
- Use angle arithmetic (sin²Δθ) at agent or member boundaries: it is not their form (SA-5).

Always:

- State your lens first.
- Find the bottleneck budget before optimising.
- Make predictions that could turn out false, and check them.
- Kill or prune what fails the test.
- Give every capability a human surface and a surface agents can call, because agent use is a disturbance to expect
  (A9, A10). Whether agents already use it is a demand claim: check it.
