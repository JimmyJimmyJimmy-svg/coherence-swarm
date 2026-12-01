# Brokering: borrowing what another branch already has

Binder: **a member may ask the root to put it in touch with a member in another branch that already has the
capability it needs; the root is a switchboard, not a gate; borrowed work travels as a read-only reference.**

Walls between parent and child carry tasks (vertical). Brokering carries knowledge across branches (lateral) without a
direct channel between them and without rebuilding from scratch what a neighbour already solved. It neither seeds nor
prunes members and does not count against depth or child bounds. Tier: PROVISIONAL; numbers are CONVENTION.

Grounding: B4 (knowledge passed between disjoint members adds to both without coupling them); B2 (a borrowed pattern
keeps its value only if its preconditions hold on the receiving side); F-CT-14 and F-CT-16 (look before you build).

## 1. When to ask

Ask only when one of these fires, with evidence in the request:

| Trigger | Evidence |
|---|---|
| K1 About to build something sizeable that may exist | Search terms tried in your own tree and the organism, with zero hits; estimated size (rough guide: more than ~200 lines). |
| K2 Expertise your binder excludes | The part of your charter that excludes it. |
| K3 Recurring defect class | Two or more fixes of the class in 10 sessions. |
| K4 Looking for a named capability | The capability tag you searched for. |

Never ask for work that is your own binder. "Someone else may have it" is not a reason to skip your own domain.

## 2. The request

A wall from the requester to the root, type `KNOWLEDGE_REQUEST`:

```json
{"id": "kreq-sub-web-2026-01-09T16-20-00Z", "source": "sub-web", "target": "root", "type": "KNOWLEDGE_REQUEST",
 "status": "PENDING", "created_at": "2026-01-09T16:20:00Z", "citations": ["F-CT-14: searched own tree, 0 hits"],
 "payload": {
   "trigger": "K1",
   "trigger_evidence": {"search_terms": ["virtual-list", "lazy-thumbnail"], "hits": 0, "estimated_size": "450 lines"},
   "query": "Render a scrolling grid of more than 1,000 items with constant scroll latency and lazy-loaded previews.",
   "capability_tags_sought": ["virtual-list", "lazy-thumbnail"],
   "preconditions_ok": ["TypeScript", "React 18+"], "preconditions_not_ok": ["server-only rendering"],
   "urgency": "P2",
   "fallback": "Build a minimal non-virtual version, refactor if needed."},
 "result": null,
 "anti_binder": {"statement": "Build it from scratch now.", "why_rejected": "K1 fired; a neighbour may own it.",
                 "resurrection_condition": "NO_MATCH, or no answer by the deadline."}}
```

Write the query so a member who does not know your product can understand it: "a grid of arbitrary items", not "the
gallery page".

## 3. What the root does

1. Read the sought tags.
2. Look them up in each member's `capability_tags` (in its state file).
3. Keep only members that have shown the capability recently (a completed wall mentioning it in the last 30 days).
4. Prefer members whose binder covers the capability; drop those whose stack breaks the requester's preconditions.
5. Tie-break: fewer hops in the tree, then most recent demonstration, then lowest current wall load.
6. No match: answer `NO_MATCH` with the requester's own fallback.
7. Match: forward the request to the donor by wall and mark the request `MATCHING`.

The root never writes the answer itself. If it did, the switchboard would become the bottleneck and the donor's actual
experience would be lost. A pointer to where something is documented is fine; synthesis is not.

## 4. What the donor does

The donor answers the requester directly with a `KNOWLEDGE_RESPONSE` wall: `EXISTING_ARTIFACT`, `PATTERN_REFERENCE`,
`LIBRARY_POINTER` or `DECLINE`, with paths, commit, preconditions and usage notes. Point, do not rebuild. A decline
with a reason is a normal answer (the capability is thin, the donor is overloaded, the preconditions cannot be met).
A response is a snapshot; the donor owes no ongoing support.

## 5. What the requester does

Copy or adapt the artifact into its own tree. Never import across branches by path: that couples the two members.
Record the borrow in its state (`borrowed_patterns`: source member, commit, date, adapted yes/no). Mark the request
`INTEGRATED` or, if not used by the deadline, `ABANDONED` with what was done instead. Within 7 days write a short review
to the root: what was borrowed, time saved, adaptation needed, match quality (0-1), and anything the matcher got wrong.

Lifecycle: `PENDING → MATCHING → RESPONDED | NO_MATCH | DECLINED → INTEGRATED | ABANDONED → REVIEWED`.

## 6. Red lines

- No circular requests (A asks via B who asks A): the root breaks the cycle and answers `NO_MATCH`.
- A donor that marks itself `wall_load_high` is skipped; at most 3 donor responses per donor per week.
- One request per capability gap per session; no rephrasing to search again.
- Brokering is not task handoff: if you need work done, send a normal wall to the owner.
- Borrowed artifacts are copied, never imported across branches.

## 7. Anti-binders and checks

| Id | Failure | Check |
|---|---|---|
| AB-BRO-1 | Knowledge shopping: asking instead of doing one's own work. | More than 5 requests in 30 days with under 50% integrated. |
| AB-BRO-2 | Donor burden: a strong member drowns in requests. | Donor's own work slips in heavy weeks. |
| AB-BRO-3 | The root starts answering. | More than 10% of requests where the root wrote substantive content. |
| AB-BRO-4 | Stale capability tags. | Tags with no demonstration in 30 days; prune quarterly. |
| AB-BRO-5 | Ceremony: the protocol exists but nobody uses it, or uses it for show. | Fewer than 3 integrated borrows in 90 days: deprecate it or find what blocks it. |

Brokering needs no extra code: it is a convention on top of walls and member state.
