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
- Agent sessions run unattended with your agent CLI's permissions: the claude pipe passes
  `--dangerously-skip-permissions` and the grok pipe `--always-approve` on every start, because nobody is there to
  answer a prompt. Run the organism as its own OS user on a box you are willing to let agents change.

## What the spend limits do, and what they do not

`organism spend limit` refuses starts and stops sessions when a limit is used up (docs/OPERATIONS.md). It catches
mistakes, not intent. Every member runs as the same OS user as you, so a session that sets out to can read the key the
limits are signed with, edit the ledger, or start an agent CLI outside `organism water`, where nothing counts it. Set a
hard spending limit with each provider you use; that is the limit a session cannot change.

## What the sandboxes do, and what they do not

The grok pipe (with bubblewrap) and the codex pipe run a session in a sandbox that limits where it writes: the organism,
or for a triad's scout its own folder (and, on Grok, `walls/`, where the URGENT hook moves what it delivers). They do not
limit reads: a sandboxed session can read `.env` and the keys in `.organism/`, and a Grok scout could therefore write a
signed URGENT signal. Sandboxes keep a session from damaging the machine by mistake; they do not separate members.

## Scope

In scope: everything in this repository. Out of scope: the agent CLIs and third-party services you connect (their own
policies apply) and findings that need an already compromised machine.
