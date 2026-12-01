# P-INF-07 Independent checker before done

Status: PROVISIONAL (one organism). Applies to: members whose output reaches a human outside the organism.
When MANDATORY: see `../CANON_INDEX.md`.

## Problem

The session that built something is the worst judge of it: it reads its own intent into the artifact.

## Mechanism

- Before a done, shipped or deployed claim, a separate session checks the artifact against an explicit checklist, from the artifacts, with the author's claims labelled as claims (SA-3).
- Defects are fixed in the same cycle or listed for the human with proposed resolutions.
- The return wall carries the checker's identity, what it checked, defects found, fixed and open.

## Why

SA-2b, SA-9, F-CT-12, F-CT-4.

## Check

Return walls for outside-facing work contain a checker section from a different session id.

## Anti-patterns

- The author reviewing its own work in the same session.
- A checker given the author's summary instead of the artifact.
- Disabling the check because it found too much (tighten the brief instead).

## Cost

About 25K tokens per check.

## Related

Composes with P-INF-08 and P-BLD-07.
