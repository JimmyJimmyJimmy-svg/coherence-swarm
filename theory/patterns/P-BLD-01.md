# P-BLD-01 Role-template library

Status: PROVISIONAL (one organism). Applies to: members running a multi-stage pipeline.
When MANDATORY: see `../CANON_INDEX.md`.

## Problem

Ad-hoc prompts per stage drift run to run; the next stage cannot rely on what it receives.

## Mechanism

- Each stage fires from a versioned template: role (what it does and does not do), input contract, output contract (schema), stage do's and don'ts, hand-off.
- Templates carry the reasons (rule ids) the role must apply.
- Templates are static during a run; changes are new versions.

## Why

B5 (standard formats make relabelling free); SA-1; F-CT-7.

## Check

Every stage dispatch references a template version; outputs validate against the stage's output contract.

## Anti-patterns

- One universal prompt for every stage.
- Editing a template mid-run.
- No output contract.

## Cost

Writing the templates once; versioning them.

## Related

Depends on P-BLD-05.
