# Anti-binders: failure modes to watch

An **anti-binder** is a coherent direction that pulls against the binder: a plausible alternative, or a habit, that
would undo what the binder holds together. Naming it is cheap; missing it is expensive. Every wall records the main
alternative it rejected (`anti_binder`, F-DRIFT-5). This page lists the anti-binders of the seeding protocol (part A)
and of members' day-to-day work (part B), each with a mitigation and an observable.
Tier: PROVISIONAL (observed in one organism, or structurally predictable from the protocol).

## Part A. Anti-binders of speciation

| Id | Name | What happens | Mitigation | Observable |
|---|---|---|---|---|
| AB-USP-0 | Member sprawl | Parents seed eagerly; the tree has more coordination than work. | Two-trigger rule (or T1 alone); one speciation per parent per 30 days; certification with quoted numbers. | Speciations per parent per 90 days; reversal rate (F6). |
| AB-USP-1 | Channel proliferation | Channels opened in advance for every pair; real signals drown. | Open on first need; close after 30 days unused. | Share of channels with no traffic; sibling wall density (F5). |
| AB-USP-2 | Ownership fuzz | A file gets written by parent and child; neither calls it a violation; drift compounds. | Registry `owns` is authoritative; a check joins commits or writes to `owns`; new files must match a glob. | Ownership violations (F2). |
| AB-USP-3 | Premature pruning | A member is dissolved after one bad week, before its work lands. | Two failing windows; archive not delete; prune requests reviewed like seeding requests. | Prunes within 90 days of creation (F6). |
| AB-USP-4 | Recursion fetish | Every member seeds children because the protocol works one level up. | Hard depth bound; a level-3 member needs the certifier's explicit grant; deeper needs the human. | Members at level 3; any deeper. |
| AB-USP-5 | Inheritance drift | A child keeps a copy of its parent's rules; the copy goes stale. | Reference the parent charter by path and read it every session; tell children by wall when it changes. | Parent charter version recorded in the child's state differs from current. |
| AB-USP-6 | Ownership fragmentation | Ownership carved into dozens of single-file grants. | Prefer directory globs; compact when `owns` passes 30 entries. | Length of `owns` per member. |
| AB-USP-7 | Speciation theatre | A member seeds to look productive; children mirror its work. | Triggers are mandatory; 60-day check that the trigger class dropped (F1); children with no measurable contribution after 90 days are reviewed. | F1; per-member Sel proxy. |
| AB-USP-8 | Cross-branch tunnelling | Two members under different parents open a direct channel "just this once". | Routing rule; the refresh tool flags channels whose endpoints have different parents and are not parent-to-parent. | Flagged channels per refresh. |
| AB-USP-9 | Binder drift | A child's binder slides with its work until it no longer derives from the parent's. | Quarterly binder check; any parent binder change flags all children for a check. A contradiction is a new-parent decision. | Children whose binder fails the derivation check. |
| AB-USP-10 | Protocol over-engineering | Each incident adds a rule; the protocol becomes unreadable in one sitting. | Consolidate before adding; retire rules that earned nothing in 90 days; keep the protocol to its current files. | Time to brief a new member on the protocol; rules never fired. |

## Part B. Anti-binders of members at work

| Name | What happens | Mitigation |
|---|---|---|
| Shallow velocity | Fast commits that do not fix the real problem; "fixed" claimed before verification. | Verify in the same session (F-CT-12); T4 tracks it. |
| Done without delivery | Work committed but never deployed, applied or handed over. | `COMPLETED` only after verification (OPERATIONS_CANON §4). |
| Wall inflation | Walls written, never closed. | Lifecycle discipline; pruning; reply tracking (SW-9). |
| Resource blindness | Sessions launched without checking machine or quota. | The gate checks before launch; long-running phases. |
| Scope creep | Features added instead of the asked fix. | The task and the binder are the scope. |
| Duplicate session | A second session started on a member that is still running; both write the same state. | The gate refuses; check `.organism/run/` before any manual action. |
| Gate bypass | An agent CLI launched by hand on a member, skipping checks, logs and registry. | One gate only (OPERATIONS_CANON §2). |
| Speciation deferral | A member clearly over its bounds keeps going until the human notices. | Run the trigger check at session start when load feels high. |
| Domain over-intervention | A parent edits a child's state or does a child's domain work itself. | Wall or patch to the owner; never write its tree. |
| Delegation collapsed inward | A member does raw surveys and research in its own context instead of helpers or owners. | OPERATIONS_CANON §6. |
| Pre-locked delegation | A brief carries the answer, reducing the delegate to a scribe. | F-CT-7: frame the question. |
| Rule in memory, not applied | A rule is written down after an incident and violated again soon after. | Must-hold rules become gates (SW-11); check the gate exists. |
| Stale verdict | A member reports another as idle, dead or done from memory. | F-CT-12: `ps`, `ls`, `git log`, the run registry, before the claim. |
| Ritual anti-binder | The same `anti_binder.statement` copied wall after wall. | Three identical in a row of one type: re-ground. |

## Writing a good `anti_binder`

```json
"anti_binder": {
  "statement": "Split the importer fix across three helpers.",
  "why_rejected": "SA-2: each unit is under the floor (about 2 minutes of single-agent work); splitting buys no time and doubles cost.",
  "resurrection_condition": "If the fix grows to touch the parser, the validator and the UI separately, each above the floor."
}
```

The statement is a real alternative someone could have chosen, not a strawman. The reason cites an id or evidence. The
resurrection condition is specific enough that a later reader can tell whether it has happened.

Anti-binders are cheap learning: catalogue once, watch with an observable, review quarterly, retire those that never fire.
