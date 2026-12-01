# Organism-wide canon releases

Canon is what an organism has learned and decided to keep. A release is a context-sized file holding one coherent set
of rules with their evidence, tier, open tensions and retraction triggers (SW-6). The rules' short text is also
rendered into `../FORMULAS.md` (SA, SW) so it can be reinjected from one source (SW-7); BA ids live only here.

| Release | Ids | Scope | Tier |
|---|---|---|---|
| `SUBAGENT_CANON.md` | SA-1 .. SA-12 (incl. SA-2b) | splitting a task across helpers inside one session | PROVISIONAL |
| `SWARM_ARCHITECTURE_CANON.md` | SW-1 .. SW-12 | strata, ticks, slow change, boundary layer, sensing, promotion | PROVISIONAL |
| `BOUNDARY_ALIGNMENT_CANON.md` | BA-1 .. BA-12 | boundaries between agents, members and organisms | PROVISIONAL |

## Your organism's own canon

Each member keeps its own `CANON.md` (what it learned about its domain). The archive snapshots every version
(`organism archive`, normally hourly from cron). When your organism produces a rule that applies to many members, release it the
same way: one file, one scope, tier per SW-3, retraction triggers, a single writer, and the previous version archived.
Keep each release small enough to read in one sitting; consolidate instead of appending.

## Rule shape

```
<ID> <NAME>. <rule text, imperative, one paragraph>. [<what it rests on: prior, axiom, id, or record>]
     Retract if: <observable that would show it wrong>.
```
