# Why three budgets, and why the seeding rules look the way they do

Part 1 explains where the three cost axes come from and how sure that is. Part 2 traces each rule of the seeding
protocol back to the priors and axioms (`COHERENCE.md` §4), with an honest tier for each step. A rule with no
derivation and no measurement does not belong in the protocol; where only a convention exists, we say so.

## Part 1. The three budgets

### 1.1 Flows on a network split in two (MATHS)

Draw the system as a graph: nodes are the things that hold state (modules, members, files, people), edges are the
contacts between them (calls, walls, shared objects). Anything that moves along edges (data, requests, tokens,
attention) is a flow: a number on each edge.

The Hodge decomposition of a graph says every such flow is the sum of two parts, and the parts are orthogonal:

- a **gradient part**: the flow you would get from a potential on the nodes, `f(u→v) = φ(v) − φ(u)`. It runs from
  sources to sinks. Moving things from where they are to where they are needed is this part. This is **throughput,
  B_th**.
- a **cycle part**: flow that circulates around loops and has no net source or sink. Keeping things that must agree in
  agreement (coordination, back-and-forth, shared state kept consistent) is this part. This is **complexity, B_cx**.

(With filled faces the cycle part splits further into curl and harmonic parts; neither is the third axis below.)

Two consequences used by the rules, both MATHS:

- Because the parts are orthogonal, reducing one does not reduce the other. Caching (less gradient flow) does not
  untangle a dependency cycle, and deleting a cycle does not speed up transport. This is why F-CT-3 says: name the axis.
- A gradient-form quantity sums to zero around every loop. So any measure or label built as "value at v minus value at
  u" for a per-node quantity carries no information about loops, whatever reduction you apply (sign, mean, max). This
  is F-CT-15: before you build machinery to sense loops, check that what you measure can be non-zero there.

### 1.2 The boundary is a third axis (ASSUMPTION)

A real system is open (A9): something always crosses its edge that the inside did not plan. The theory adds that loss
across the boundary, **leakage, B_leak**, as a separate boundary term: bad input that gets in, errors that get out,
context that does not survive a handoff, a user who leaves confused. This is not part of the standard decomposition. It
is the theory's choice, and it is what makes "leakage is not wasted throughput" a rule rather than a theorem: a sealed
pipeline has high B_th and no B_leak; a fragile form has almost no B_th and high B_leak.

### 1.3 Exactly three (ASSUMPTION)

The theory claims there are no more and no fewer. Its argument: fewer than three cannot keep an open system stable,
because every open system has an edge (A9) and internal transport and coordination are distinct (the maths above);
more than three would make costs unbounded in ways that contradict finite budgets (A7) and well-behaved costs (B1).
That argument rests on the assumptions. Treat the three-way split as a bookkeeping discipline that stops different
costs being confused. If a cost truly will not decompose, file a surprise; it is evidence about the assumption.

### 1.4 Prices

Each axis has a price λ. Only the ratios matter (B7-R). Near a good configuration, cost grows with the square of the
distance from it (B6), which is what makes small deviations cheap and large ones expensive, and what makes the
"include the dominant neighbour" lens advice work (`COHERENCE.md` §6).

## Part 2. Why each seeding rule has its shape

### 2.1 Why members split at all

A3 and A4: every pattern has a finite neighbourhood, so a member can only track so many sub-domains. Each sub-domain
it manages adds loops it must keep consistent (B_cx). B1 says cost grows without bound as that complexity grows, so a
member that never splits eventually has Sel < 0. A10 says survivors adapt, so the same bound applies at every level,
not only at the root. Tier: the argument is ASSUMPTION-based; the rule "split under measured load" is PROVISIONAL.

### 2.2 Why depth at most 3, at most 5 children and at most 6 stewards

**CONVENTION.** The authors started from these numbers and found them workable; no derivation supports them. The
source text offered one, borrowed from a physics argument that is not part of this release, and it does not carry
over. What the theory does support is the direction: each extra level adds a relay hop (B_th grows with depth), more
state to keep in step (B_cx grows faster), and more chances for meaning to be lost on the way (B_leak compounds per
hop, by B2). Each extra child adds coordination pairs: 5 children have 10 pairs, 6 have 15. Root may take a
sixth steward, and pays for those five extra pairs, so that two unlike domains need not share one steward. So bounds
exist; where they sit is yours to measure. Refit from parent read-back load (SW-6, SA-6), and record the change.

### 2.3 Why trigger T3 fires at three sub-domains, not five

Seeding should happen before the parent is saturated. Waiting until it already runs five distinct sub-domains means it
is already degrading. CONVENTION for the number; the asymmetry (act before saturation) is PROVISIONAL.

### 2.4 Why the child's binder is the parent's, scoped

The lens argument (`COHERENCE.md` §6): a lens that leaves out the dominant neighbour fails its own test. For a child,
the dominant neighbour is the parent. A binder that ignores or contradicts the parent's carves out a scope that excludes
it. So: inherit and narrow, never contradict. A contradiction means a new parent, which is a decision, not a
speciation. PROVISIONAL.

### 2.5 Why the child's anti-binder is its own

A9: every pattern has unforeseen directions specific to its setting. A child in a different sub-domain faces different
failures from its parent. Inherited awareness is necessary but not enough; B3 says adding watches that do not apply buys
nothing. PROVISIONAL.

### 2.6 Why walls and disjoint ownership, not shared files

B4: independent parts have additive costs, so each member can be reasoned about alone, but only if their supports
(the paths and objects they write) are disjoint. Two members writing the same file couple them: every change by one is
a disturbance the other must absorb. At member boundaries the measured coupling is linear in mismatched shared objects,
weighted by use (SA-5, BA-1; one organism's records showed seam problems tracking objects that siblings both write).
Walls make the interface explicit: an agreed schema, a single direction, a record. PROVISIONAL.

### 2.7 Why channels are routed through parents

Counting (MATHS): free pairing among n members gives n(n−1)/2 possible channels. Routing through parents limits each
member's channels to its parent, its children and needed siblings, so most of the surface is local to each parent. The
price is a two-hop route across branches, which doubles as a signal: frequent cross-branch traffic means the boundary
was drawn in the wrong place. The design choice is PROVISIONAL.

### 2.8 Why T1 (context ceiling) fires alone

A7: budgets are finite, and context is the one budget a session cannot trade for another. A member that is out of
context cannot sense its other triggers. The other triggers are noisy proxies of the same condition, so they need to
agree. PROVISIONAL; the 0.60 threshold is CONVENTION.

### 2.9 Why pruning for Sel < 0 needs two windows

Measuring a member's worth over one window is itself a lens with its own leakage (noise). Requiring two consecutive
failing windows halves the chance of pruning on noise; the price is one more window of a possibly doomed member, which
is cheaper than pruning and re-seeding. Other prune reasons (sub-domain gone, convergence, starvation) carry
independent evidence and skip the wait. PROVISIONAL.

### 2.10 Why archive, never delete

A10: a sub-domain pruned today may return. Re-learning its baseline from nothing is a cost archiving avoids for a few
kilobytes. Archive is the organism's memory of its earlier states. PROVISIONAL.

### 2.11 Why a child never writes its parent's state or charter

A state file is its owner's description of itself. If several members write it, the truth is spread across writers and
every reader must reconcile them (B_cx). Single writer for slow artifacts; many writers only for append-only channels,
whose writes commute (SW-9). PROVISIONAL.

### 2.12 Why every member runs the same long-running cycle

A uniform state shape at every level means one watchdog, one recovery procedure and one dashboard work everywhere.
Breaking the uniformity would fragment the organism's self-monitoring (editors, `COHERENCE.md` §5). PROVISIONAL.

## What this does not claim

- That these are the only possible triggers or rules. A9 guarantees others will appear; the surprises channel exists
  for them.
- That the bounds are optimal for your organism. They were set for one organism, one model family and one context size.
- That speciation is always worth it. It is worth it when the coordination it removes exceeds the boundary it adds.
  Below that, one member doing the work is better.
