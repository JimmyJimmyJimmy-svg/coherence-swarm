# P-INF-08 Human-sovereign gate

Status: PROVISIONAL (one organism). Applies to: members that can spend money, publish, deploy to production, or send anything outside the machine.
When MANDATORY: see `../CANON_INDEX.md`.

## Problem

An organism acting on the human's behalf without asking erodes the trust that lets it run at all.

## Mechanism

- The charter lists every action that needs the human's go.
- The member prepares (drafts, dry-runs, previews) and asks; it never takes the action itself without the go.
- Integrations default to read-only; writes need an explicit flag.

## Why

F-CT-6 (the human is the dominant pattern for these decisions: include by asking, never by guessing).

## Check

Charter lists the gated actions; no code path or command in the member's tree takes them without the flag or approval record.

## Anti-patterns

- "It was obviously what they wanted."
- Auto-send with an undo window.
- Approval collected once and reused for later, different actions.

## Cost

Latency of one human round trip per gated action.

## Related

Composes with P-INF-07.
