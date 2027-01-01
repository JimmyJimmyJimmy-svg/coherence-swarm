# Seeding protocol: how an organism grows and prunes members

Binder: **every member is a small root of its own domain; when coordinating its sub-domains costs more than a boundary
between them would, it seeds a non-competing child member and talks to it through walls, within fixed bounds.**

Speciation (seeding) means creating a new persistent member: a steward under the root, or a sub-root under a steward
or another sub-root. A helper that runs once and returns is not a member; see `canon/SUBAGENT_CANON.md`.

Tier: PROVISIONAL (used by the authors on one organism). Numeric bounds are CONVENTION. Derivations:
`WHY_THREE_BUDGETS.md` §2. Failure modes: `ANTI_BINDERS.md`. Tests of the protocol: `FALSIFIABLE_TESTS.md`.

## 0. The member ladder

| Level | Kind | Lives at | Typical binder |
|---|---|---|---|
| 0 | root | the organism directory | the organism's purpose; talks to the human |
| 1 | steward | `stewards/<name>/` | one cluster of related domains |
| 2 | sub-root | `stewards/<name>/sub-roots/<sub>/` | one domain inside the cluster |
| 3 | sub-root | `.../sub-roots/<sub>/sub-roots/<subsub>/` | one sub-domain; leaf work only |

All members are listed in one file, `.organism/registry.json` (id, kind, dir, parent, level, pipe, binder, owns,
status). The registry is authoritative: no other file hard-codes the list of members.

## 1. When to seed

Seed only when measured triggers fire (`SPECIATION_TRIGGERS.md`): **any two** triggers in the same 7-day window, or
the context-ceiling trigger (T1) alone. Two other admissible reasons, each recorded in the request:

- **Planned growth.** A new organism has no load history. The human may ask the root to seed its first stewards by
  design. Record "planned" as the reason; the 60-day checks in `FALSIFIABLE_TESTS.md` then judge it.
- **Promotion (SW-12).** A helper task recurs and most of the state it needs must persist across sessions. Promote it
  to a sub-root only when its own loop, binder, walls and editors exist.

When in doubt, do not seed. Compression beats decomposition until the load forces it.

## 2. How to seed

### 2.1 Choose the sub-domain

Pick the sub-domain that is most coherent on its own **and** shares the fewest objects with the rest of the parent's
work (files, tables, state keys, flows). Coupling between members grows with mismatched shared objects (SA-5, BA-1),
so peel off the part with the cleanest boundary. Do not peel off a sub-domain that is still forming.

### 2.2 Create the member

```
organism speciate steward --help
organism speciate subroot --help
```

The command refuses if depth, child count, slug or ownership rules fail, and otherwise writes:

- the member's `CLAUDE.md` charter (with an `AGENTS.md` symlink for other agent CLIs), `CANON.md`,
  `.swarms/state.json`, `.swarms/HANDOFF.md`;
- the registry entry;
- the seed wall in `walls/<parent>-to-<child>/` and the reply channel `walls/<child>-to-<parent>/`.

A new member does no operational work until it is certified (§2.3) and acknowledged (§2.5).

### 2.3 Certify it

```
organism speciate certify --help
```

The parent requests certification for the new member, naming the pattern that justifies it (normally `P-INF-05`, this
protocol) and the evidence: triggers fired with their numbers (or planned growth, or promotion), the scope, why its
`owns` is disjoint, and the preliminary method. The request goes as a wall to the **certifier** (`steward-canon` if you
created one, otherwise the root), with the six-part check the tool runs on disk (binder, charter, canon, channels,
anti-binder, loop state).

The certifier checks the request against `CANON_INDEX.md` (which patterns are MANDATORY for this scope), slug and
ownership collisions, the bounds in §6, and local additivity (F-CT-10). It grants or rejects. A grant carries the
**canon-fill** in its note: the patterns the new member's charter must adopt. A rejection says what must change; the
parent either fixes it and asks again, or prunes the member (§5).

### 2.4 The charter's required sections

Short enough to read end-to-end in one sitting:

1. **Binder**: one sentence, the parent's binder scoped.
2. **Inherits**: the parent's charter by path. All its rules apply unless this charter adds to them.
3. **Owns**: exact write globs. No overlap with the parent's other children or with any sibling.
4. **Reads only**: paths it reads but never writes.
5. **Anti-binder**: the failure mode specific to this sub-domain, not a generic one.
6. **Channels**: inbound and outgoing wall directories.
7. **Long-running phases**: inherited from the parent (`OPERATIONS_CANON.md` §3); may be tighter, never looser.
8. **Canon-inheritance certification**: the certification wall and the patterns adopted.

### 2.5 Seed wall, first session, handshake

The seed wall (`walls/<parent>-to-<child>/`, type `SEED`) carries: parent binder, proposed child binder, ownership,
a day-0 task (usually "read these files and write your first state"), success criteria.

The first dispatch of the child says: read the parent's charter, your charter and the seed wall; write your initial
`.swarms/state.json`; reply with a handshake wall; do no operational work until the parent acknowledges.

The parent reads the handshake, re-checks that ownership is still disjoint, and writes an `ACK` wall. Only then does
the child start work.

## 3. What a child inherits and what it adds

| Aspect | Inherits | Adds |
|---|---|---|
| Priors, axioms, rule ids | All | Nothing; they are organism-wide |
| Parent's rules | All | May add domain rules; may not remove parent rules |
| Binder | The parent's, scoped | A one-sentence restatement |
| Anti-binder | Awareness of the parent's | Its own sub-domain anti-binder(s) |
| Long-running phases | The parent's thresholds | Tighter thresholds only |
| Escalation | The parent's | Sub-domain triggers |

The rule: **parent rules are a floor, not a ceiling.** A child reads its parent's charter by path at every session
start; it never keeps a copy (copies drift, `ANTI_BINDERS.md` AB-USP-5).

## 4. How members talk

- **Parent and child:** `walls/<parent>-to-<child>/` and `walls/<child>-to-<parent>/`.
- **Siblings:** `walls/<a>-to-<b>/`, created on first real need, never in advance. The parent is copied by a short
  summary wall when the exchange matters to it. The parent routes when a decision spans siblings; it does not relay
  what siblings can say directly.
- **Members under different parents:** route through both parents (child → parent → other parent → other child).
  No direct channel. If this traffic becomes frequent, the two members probably belong under the same parent.
- **Structural changes in someone else's tree:** a patch bundle in `patches/<src>-to-<dst>/`, never a direct edit.
- **The unforeseen:** a surprise in `surprises/<originator>/`.
- **Knowledge another branch already has:** a brokering request (`BROKERING.md`). This is lateral query traffic and
  does not create a channel between the branches.

Members never write another member's tree, state file or charter, and never read another member's private decision log
directly; they ask through a wall.

## 5. When to prune

Prune (dissolve) a member when any one holds:

1. **Sub-domain gone:** the thing it owned no longer exists.
2. **Sel < 0 for two consecutive 30-day windows** of its own selection test (one bad window is noise).
3. **Re-merge indicated:** siblings' sub-domains have converged; their wall traffic is dense and their shared objects
   are many (`FALSIFIABLE_TESTS.md` F5).
4. **Budget starvation:** the parent must cut to keep its own Sel ≥ 0. Prune the member that adds least first.

Pruning archives, it does not delete: the member's tree and channels move under an `.archived/<name>_<YYYYMMDD>/`
directory and its registry status changes, so a later re-seeding can read the old baseline. A dormant sub-domain is
put in hibernation (no dispatches), not pruned. Never prune on intuition alone: present the metric.

## 6. Red lines

1. **Max depth 3** (levels 0-3). Deeper requires the human's written approval and a recorded reason
   (`ORGANISM_MAX_DEPTH`). CONVENTION.
2. **At most 5 children per parent; root may hold 6 when the sixth is a steward.** To seed one more, decompose first
   (`ORGANISM_MAX_CHILDREN` with a recorded reason). CONVENTION.
3. **No overlapping ownership.** Two members whose `owns` globs overlap is an error: both pause, the parent arbitrates.
4. **No writing a parent's state or charter.** Ask through a wall.
5. **Channels follow the tree.** Parent and child, siblings on need, everything else through parents. No channel that
   skips a level (a member to its grandchild) or crosses branches directly.
6. **No pre-emptive channels.** Create on first need; close a channel unused for 30 days (CONVENTION).
7. **No silent speciation.** A member with no registry entry, certification and seed wall is treated as compromised.
8. **No binder contradiction.** A child whose binder contradicts its parent's is a new parent: a decision for the
   human, not a speciation.
9. **No more than one speciation per parent per 30 days** (CONVENTION), so the effect of the last one can be measured.

## 7. Checklist for the parent

```
[ ] Triggers fired (numbers recorded), or planned growth / promotion recorded
[ ] Sub-domain chosen: coherent alone, fewest shared objects with the rest
[ ] Ownership globs written; no overlap with self's other children or siblings
[ ] Member created with organism speciate (charter, canon, state, registry, channels, seed wall)
[ ] Certification requested and granted (canon-fill received)
[ ] Charter has all 8 sections, canon-fill applied
[ ] First dispatch: read, write state, handshake only
[ ] Handshake read, ownership re-checked, ACK written
[ ] Speciation logged in the parent's state with the trigger numbers (baseline for F1)
```
