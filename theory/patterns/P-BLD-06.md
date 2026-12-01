# P-BLD-06 Identity verification gate

Status: PROVISIONAL (one organism). Applies to: members acting on named outside targets (companies, people, sites, accounts).
When MANDATORY: see `../CANON_INDEX.md`.

## Problem

Similar names collide; work for the wrong target is expensive and embarrassing.

## Mechanism

- Before any generation, verify the target against at least two independent sources (the recorded engagement, the target's own live site or account, an existing deployment).
- On ambiguity, stop and ask; no override flag.
- Log the verification before downstream stages.

## Why

F-CT-12; P-INF-08.

## Check

A verification log entry precedes the first generation for each target.

## Anti-patterns

- Checking only the internal record.
- Running the gate after scaffolding has started.
- Skipping it for "trusted" referrals.

## Cost

Minutes per target.

## Related

Precedes P-BLD-01 pipelines on outside targets.
