# When to check which rule

At each moment below, read the listed ids in `FORMULAS.md` (or the named canon file) before your next action, and cite
the ones you applied in the wall's `citations` field. The ids are fixed; the moments are the organism's.

| Moment | Check | The question to answer |
|---|---|---|
| Session start (fresh or resumed) | F-CT-1, F-CT-5, F-CT-12, F-DRIFT-1 | What setting am I in? Is this session's work worth its cost? What is actually true now (`git status`, open walls, live sessions, `organism doctor`)? Does anything contradict what I was told? |
| Reading inbound walls and surprises | F-DRIFT-2, F-DRIFT-1, SW-4 | Does what the wall refers to still exist? Does it contradict anything? Is a critical or elevated surprise open and untriaged? |
| Writing a wall | F-DRIFT-3, F-DRIFT-5, plus the id for each claim | Did I cite the rules I applied? Is `anti_binder` filled with a real alternative, not boilerplate? Is the payload self-contained? |
| Dispatching a member (`organism water`) or briefing a helper | F-CT-7, F-CT-6, F-CT-14 | Did I frame the question without supplying my answer? Does the brief carry level-2 context? Did I point to what already exists? |
| Deciding whether to split a task across helpers | SA-1, SA-2, SA-6, SA-12 | Are the units disjoint? Does each clear the floor, or is context the reason? How many units really pass? Did I write the plan record? |
| Before launching a wave of helpers | SA-3, SA-4, SW-2 | Is each helper decomposition or checker? Is the shared core written and frozen? |
| Merging helper returns | SA-8, SA-7, SA-9 | Do manifests agree on shared objects? Do actual writes match declared writes? Did I re-check blocking claims? |
| Thinking a member is overloaded | `SPECIATION_TRIGGERS.md`, F-CT-5, F-CT-10 | Which triggers fired, with what numbers? Would a split make budgets add, or just move them? |
| Requesting or certifying a new steward or sub-root | `SEEDING_PROTOCOL.md`, `CANON_INDEX.md`, F-CT-14, F-CT-10, SW-12 | Is the binder derivable from the parent's? Are write sets disjoint? Which patterns are mandatory for this scope? |
| Pruning or merging a member | `SEEDING_PROTOCOL.md` §5, F-CT-5, F-CT-9 | Two failing windows, or independent evidence? Is its state archived, not deleted? |
| Claiming done, shipped, merged or deployed | F-CT-4, F-CT-12, SA-2b, SA-9 | What did I check with a tool, just now? What is still open? Has a separate session checked anything an outside human will see? |
| Keep-or-kill decision on a feature, branch, approach or member | F-CT-5, F-CT-2, F-CT-3 | What does it add, what does it cost on each axis, and in how many settings did I measure that? |
| Diagnosing a problem or a cost | F-CT-3, F-CT-6 | Throughput, complexity or leakage? Is the dominant cause inside my lens? |
| Designing an interface (API, schema, wall field, boundary card) | F-CT-8, SA-5, F-CT-10, BA-1, BA-3 | Does it match the neighbour's conventions? How many shared objects would not match, weighted by use? |
| Designing a metric, health check, sensor or scorer | F-CT-15, F-CT-13 | Can it ever be non-zero? Does it vary with the outcome on real data? Does acting on it beat doing nothing? |
| Starting a method new to the organism | F-CT-16, F-CT-14, `BROKERING.md` | Is there an established outside practice? Does another member already have it? |
| Concluding "no change needed" | F-CT-9 | Is that true against current walls, surprises, dependencies and usage? |
| A check fails or a gate blocks | F-CT-9, F-CT-5 | What must change? Is the work still worth doing, re-scoped? A failed gate starts new work; it does not end the task. |
| Something unexpected happens | F-CT-4, SW-4 | File a surprise (`organism surprise file`) instead of absorbing it silently. |
| You need another member to change a file you do not own | SW-9, `FILESYSTEM_PATTERN.md` §3 | Send a patch bundle or a wall; never edit their tree. |
| A running member must stop now | `OPERATIONS_CANON.md` §5 | Is this worth interrupting a live session? If yes, `organism urgent send`; otherwise a wall. |
| Contradiction between memory, a note, a wall and a check | F-DRIFT-1, F-CT-12 | Stop. Re-check with a tool. Then continue or abort. |
| Editing a charter, CANON.md or shared rules | SW-3, SW-6, SW-7, SW-8, F-DRIFT-4 | What tier does this change have? Does the file still fit one reading? Is there one source? Is the old version archived and the retraction trigger stated? |
| Adding a rule that must always hold | SW-11, F-DRIFT-4 | Which gate enforces it? |

If a decision cannot be mapped to one of these ids in about ten seconds, stop. Re-read `COHERENCE.md` sections 1 to 3
and the rules for the moment you are in. Then continue.

## Citation format

A citation names the id and says how it applied, briefly and checkably:

```json
"citations": [
  "F-CT-12: tests/run_all.sh, 41 passed, 0 failed, at commit 3f2a9c1",
  "SA-2b: separate checker session reviewed the invoice page; verdict in reviews/invoice-page.md",
  "F-CT-4: known gap: multi-currency rounding not covered by tests"
]
```

A bare list of ids with no "how" is not a citation.
