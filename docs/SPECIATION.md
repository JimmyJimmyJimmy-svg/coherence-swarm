# Speciation: when and how an organism grows

Speciation adds a member: a persistent agent role with its own directory, charter, canon, state and wall channels.
The theory behind it is in `theory/SEEDING_PROTOCOL.md` and `theory/SPECIATION_TRIGGERS.md`; this page is the
operating manual for the `organism speciate` command.

## When to grow

A new member costs coordination every day it exists: walls to read, a charter to keep aligned, a session to start.
Grow only when that cost is smaller than what it buys (F-CT-5). Typical signs, from `theory/SPECIATION_TRIGGERS.md`:

- one member can no longer hold its work in one session's context;
- a recurring task needs state that must persist across sessions (SW-12);
- two kinds of work inside one member keep blocking each other, and they can be given disjoint paths (F-CT-10).

One sign is weak evidence; two or more make a case. Write the case in a wall to the would-be parent first.
A short-lived helper inside a session (rules SA-1 to SA-12) is the cheaper answer when the need is temporary.

## Shapes

```
root                          level 0   the organism root directory
└── steward-<name>            level 1   stewards/<name>/
    └── <sub-root>            level 2   stewards/<name>/sub-roots/<sub-root>/
        └── <sub-root>        level 3   .../sub-roots/<sub-root>/sub-roots/<sub-root>/
```

A steward looks after a cluster of sub-roots so root can stay with the owner. A sub-root does one bounded piece of
work. Root may also have sub-roots directly (`--parent root`).

## Commands

```bash
organism speciate steward ops --binder "Keep billing and support working."
organism speciate subroot sub-billing --parent steward-ops --binder "Invoices go out correct and on time."
```

Options: `--pipe claude|codex|gemini|antigravity|grok|open|open:<endpoint>`, `--owns 'path/glob/**'` (repeatable; default
the member's own directory), `--anti-binder "the failure mode most likely here"`, `--task "first task"` (goes into
the seed wall).

Each new member gets:

| File | Purpose |
|---|---|
| `CLAUDE.md` (+ `AGENTS.md` symlink) | charter: binder, owned paths, anti-binder, duties, channels, generated rule block |
| `CANON.md` | what the member knows; snapshotted into `archive/<id>/` on change |
| `.swarms/state.json` | phase, heartbeat, decision log, open loops |
| `.swarms/HANDOFF.md` | note from one session to the next |
| `.claude/settings.json` | the hooks |
| `walls/<parent>-to-<id>/<time>_SEED.json` | the seed wall: binder, owns, first task, success criteria |
| `walls/<id>-to-<parent>/` | the reply channel |

and one entry in `.organism/registry.json`.

## Bounds (checked by the tool)

| Bound | Default | Refusal example |
|---|---|---|
| depth | level ≤ 3 | a sub-root under a level-3 sub-root |
| stewards | ≤ 6 active children under root when one is a steward | a 7th steward; a 6th child of root that is a sub-root |
| children | ≤ 5 active children per other parent | a 6th sub-root under one steward |
| ownership | each glob inside the parent's owns; disjoint from every member that is not an ancestor | `--owns 'stewards/ops/sub-roots/sub-billing/**'` for a sibling |
| id | lowercase kebab-case, 2–24 characters, not reserved, unique | `Bad_Name`, `walls` |

Six stewards is a ceiling, not a target. Grow one steward for each domain whose work mostly stays inside it: one
organism is right with two, another with five. If two stewards keep handing each other work, they are one domain.

The numbers are conventions, not laws. To exceed one, give a reason; it is recorded in the member's registry entry:

```bash
ORGANISM_MAX_DEPTH=4 ORGANISM_BOUNDS_REASON="audit trail needs its own level" \
  organism speciate subroot sub-deeper --parent sub-deep --binder "..."
```

Scouts are not part of this. `organism triad open` adds three of them and one member that compares, in `triads/<id>/`. They
are members of kind `scout` under root: they do not count as its children, need no certification, start nobody, and retire when
the triad is closed (see Triads in `docs/OPERATIONS.md`).

## Certification

A new member is `uncertified` until someone checks it against the pattern index `theory/CANON_INDEX.md`
(`organism doctor` lists uncertified members). The certifier is the member `steward-canon` if you created one,
otherwise root.

```bash
organism speciate certify request sub-billing --pattern P-INF-05 \
  --evidence "invoices need state that persists across sessions"
organism speciate certify grant walls/steward-ops-to-root/<time>_SPECIATION_CERTIFICATION_REQUEST.json \
  --note "evidence is enough"
```

`request` checks that the pattern id exists in the index and records which of the member's elements are present
(binder, charter, canon, both wall channels, anti-binder, loop state). `grant` refuses while an element is missing,
writes the answer wall, and stores its path in the registry entry's `certification`. `reject` writes the answer
without certifying. Use `ORGANISM_CANON_INDEX=<file>` to certify against your own index.

## Retiring a member

Set its `"status"` to `"RETIRED"` in `.organism/registry.json`, move any open walls to another member, and keep its
directory (its canon and archive are history). A retired member cannot be started and does not count toward bounds.
