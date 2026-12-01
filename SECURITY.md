# Security policy

## Reporting a vulnerability

Please do not open a public issue for a security problem. Report it privately:

- GitHub: use "Report a vulnerability" on this repository's Security tab (private vulnerability reporting).
- Email: v@metatron.to (we reply within 3 business days).

Include what you found, how to reproduce it, the version or commit, and the impact you expect. We agree a fix and
disclosure date with you (normally within 90 days) and credit you unless you prefer otherwise.

## What this toolkit does with your keys

- Keys live only in your organism's `.env` (created with mode 600 and git-ignored). The kit never writes keys anywhere
  else, never prints them, and never sends them anywhere except the service they belong to.
- Smoke tests are read-only by default. Anything that writes, sends or deploys needs an explicit flag
  (`--write`, `--send`, `--deploy`). Payment smokes refuse live keys unless you pass `--allow-live`.
- Agent sessions run with your agent CLI's permissions. Running them unattended (`--dangerously-skip-permissions` or
  equivalent) is your decision: run the organism as its own OS user on a box you are willing to let agents change.

## Scope

In scope: everything in this repository. Out of scope: the agent CLIs and third-party services you connect (their own
policies apply) and findings that need an already compromised machine.
