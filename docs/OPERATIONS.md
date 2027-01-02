# Operations

How a running organism is kept healthy: sessions, channels, hooks, rules, sensors, schedule, backup and failover.
Every command here is exercised by `tests/runtime/`.

## Sessions (`organism water`)

`organism water <member> --task "..."` is the one way to start a member. It:

1. picks the pipe: `--pipe` > `ORGANISM_PIPE_OVERRIDE` > the member's `pipe` in the registry;
2. builds the prompt: who the member is, the reading order (root charter → parent charters → own charter → CANON.md →
   HANDOFF.md → state.json), the channel commands, the canon pre-flight, the standing rules, then the task;
3. refuses if the member already has a live session (exit 2; `--force` replaces it), if the organism already has
   `ORGANISM_MAX_SESSIONS` live sessions (default 4; exit 4), if free memory is below `ORGANISM_MIN_FREE_MB`
   (default 500; exit 3), or if a spend limit leaves no room (exit 5; see Spend). A session whose spend record cannot be written is stopped
   at once (exit 6);
4. exports from `.env` only the keys that pipe needs, starts the CLI in the member's directory, logs to
   `logs/<member>-<time>.jsonl`, and records the session in `.organism/run/active.json` and `logs/water_audit.jsonl`.

`--dry-run` prints the exact command and starts nothing. `--wait` stays in the foreground and returns the session's
exit code. `--request <id>` says which of the owner's requests the session works on (next section). `--model` picks a
model (each pipe forwards only its own model names). `--resume <session-id>` continues a Claude Code or Grok session.

| Pipe | CLI | Output |
|---|---|---|
| `claude` | `claude -p` | JSON per line |
| `codex` | `codex exec --json` | JSON per line |
| `gemini` | `gemini -p -o stream-json` | JSON per line |
| `antigravity` | `agy -p --output-format stream-json` | JSON per line |
| `grok` | `grok -p --output-format streaming-json` | JSON per line |
| `open`, `open:<endpoint>` | `opencode run --format json` | JSON per line |

**Grok runs in a sandbox.** It reads everywhere and writes only in the organism, its own folder and the temp folders, so
a mistake stays inside the organism. It is a guard against accidents, not a wall between members. On Linux it needs
`bubblewrap`; without it the gate refuses the start and says so. `GROK_SANDBOX=off` in `.env` runs Grok without it, as
the claude pipe does; a member that works on files outside the organism needs that, or a profile of your own
(`GROK_SANDBOX=<name>`). Codex runs its commands in a sandbox of its own. A member started by a Grok or Codex session
runs outside that sandbox: `organism water` hands the start to a small helper (`core/water/starter.py`) that goes through
the same gate. With `XAI_API_KEY`, Grok's sessions and
settings are kept in `.organism/grok/`, out of git and out of backups.

`organism status` shows each member's live sessions and pending walls. To reach a running session, send an URGENT
(below); to ask it to close cleanly, `organism urgent send <member> --message "..." --wind-down`.

## Requests: where is it now?

A request is one thing the owner asked for. Record it in the owner's words, then start work with its id:

```bash
organism request open "Launch the winter range in the UK"     # prints an id: req-2026-01-09T16-20-00Z
organism water steward-ops --task "..." --request req-2026-01-09T16-20-00Z
organism request list                                         # open requests and who each one waits on
organism request show req-2026-01-09T16-20-00Z                # every wall, session and loop it caused, in time order
organism wall ack req-2026-01-09T16-20-00Z --status COMPLETED --by root --result "Live in the UK"
```

The id travels by itself. A session started with `--request` has it as `$ORGANISM_REQUEST`, so the walls, patches,
loops, new members and further sessions it starts carry it. `--request none` starts something that is not for that request.
An answer (`organism wall write --reply-to <wall>`) records which wall it answers in `in_reply_to` and takes that wall's
request, even when the session that writes it was started for another one.

A request is stored as a wall from `owner` to `root`, so it has the wall lifecycle and needs no extra file. Only root
opens them. "Waits on" is read from the walls: an open wall waits on its target, a failed or escalated one on its
sender, and with neither it is root's turn. Walls written before this field existed are valid and belong to no request.

`organism request list --json` and `show --json` give the same as data, for a dashboard.

## Loops: closer, or going in circles?

Work that goes round (build and check, retry until it passes) gets a limit and a record of every lap:

```bash
organism loop open checkout-form --waits-for "no faults open" --deadline 6h --limit 5 --measure "faults open" \
    --item address-step --item voucher-step \
    --on-success "report to steward-ops" --on-failure "wall to steward-ops: which step gives way?" --on-timeout "same"
organism loop lap checkout-form --item voucher-step --note "address step fixed"      # after every round
organism loop close checkout-form --outcome success     # refused while the last lap still had something open
organism loop list                                      # every member's loops, the ones that need a decision first
```

`--left N` is how much is still open, 0 meaning done; `--item` names it (naming everything sets the count). `lap` exits
with 4 when the limit is reached: stop and follow `on_failure`.

| Verdict | Means |
|---|---|
| `closer` | a new lowest count within the last 2 laps (`ORGANISM_LOOP_STALL_LAPS`) |
| `stalled` | no new lowest count in those laps |
| `circling` | stalled, and something that had been fixed is open again |
| `early` / `unmeasured` | too few laps to tell / nothing is being counted |

A count alone cannot show circling: 2, 2, 2 looks the same whether nothing changes or two fixes keep undoing each other
(rule F-CT-15). So `circling` is reported only when a named item comes back. Use the same names every lap.

Each member records only its own loops, in `.swarms/loops.jsonl` (append-only). The tool rewrites `active_loops` in
`.swarms/state.json` from that file, so change loops with the tool, not by editing the state. Entries written by hand
before this tool existed are kept and listed as `unmeasured`.

## Spend: what it costs, and what stops it

```bash
organism spend limit --month 300 --day 20            # US dollars; also --member steward-growth 60, --session 5
organism spend show                                  # used this month and today, by member and by pipe (--json for data)
organism spend price codex --in 1.25 --cached 0.13 --out 10     # your price per million tokens (example numbers)
```

Every session started with `organism water` becomes one line in `.organism/spend/ledger.jsonl` when it ends. What a
program says about cost differs, so each line names its `source`:

| Pipe | What it reports | So the cost is |
|---|---|---|
| `claude` | tokens and cost, and whether it ran on your plan | `reported`; on a plan `plan`: kept, not added up. Before it runs, a session counts as billed by use unless `CLAUDE_USE_SUBSCRIPTION=1` |
| `grok` | tokens, and the cost when xAI sent all of it | `reported`; with `GROK_AUTH=account` `plan` |
| `codex`, `gemini` | tokens | `estimated` from your price, else `unknown`; codex signed in with ChatGPT: `plan` |
| `open` | tokens; cost 0 when it has no price | `local` on your own machine or network, else like codex |
| `antigravity` | not checked yet | `unknown` if its log cannot be read |

**Unknown is never free.** Such sessions are listed apart and are not in the total. Set a price and they count, the past
ones too. The kit ships no prices, because they go out of date. A session that was cut short counts at least what was
held for it, when earlier sessions give an idea of that.

**Limits.** At 75% of the month members open no new loops, and prompts say so. At 90% members and timers start work only
for an open request. At 100% only root starts, and only when you start it. A day's limit, or a member's (which covers
everything under it), stops whatever is billed. Work on a plan or on your own model goes on. Each start first holds back
its likely cost, so several at once cannot all count on the same last dollars.

**A limit holds only what it can count.** While any limit is set, a billed start on a pipe that does not say what a
session costs (only Claude Code does), has no price for the pipe or its model, and has no recent session of known cost is
refused with exit 5 and the command to set a price. Without that its tokens would count as nothing against the limit.

**When a limit is used up under running sessions**, a small meter beside each one (`core/spend/meter.py`) acts. It asks
the session to save and hand over, and stops it three minutes later. Raise the limit in that time and it goes on. The next
session of that member is told that the last one was stopped, and where its log is. Lowering a limit works the same way,
so `organism spend limit --month 0` stops everything that is billed. Root goes on when you started it.

The meter knows what a running session costs from the tokens it prints and what such tokens cost in earlier sessions, or
your price. Codex and Gemini print tokens only at the end, so they are counted by the minute, from what a minute cost
before; without any history or price nothing can be counted until they end. Claude Code and Grok get the request to save
through the hook. The others have no hook for it, so they only get the time. Claude Code also has its own cap and ends at
once when it gets there, so it is asked at nine tenths of that. `ORGANISM_SPEND_GRACE_S` changes the three minutes.

**Timers and wake-ups wait until there is a monthly limit**, so that no bill grows while you are away. What you start
yourself runs without one. If nothing of yours is billed by use, set `--month 0` (with `CLAUDE_USE_SUBSCRIPTION=1` when
Claude Code runs on your subscription): plans and local models run, and nothing that is billed does. Cron is recognised; for other timers
(systemd, a server) set `ORGANISM_UNATTENDED=1`. Set it to `0` for something cron starts but you steer.

Only you change limits and prices: the command refuses sessions the kit started, by `$ORGANISM_MEMBER` and by the
process tree, so a session that unsets the variable is still refused, and so is any command that runs where the
organism's processes are hidden (a sandbox; `.organism/run/pid_ns` records the organism's own process space, and your next
`organism water` or `organism doctor` outside any session records it again, say after a container restart). The file is signed with a key of its own
(`.organism/spend/settings.key`, git-ignored); edited or removed past the command, even with the whole
`.organism/spend` folder, it stops the timers and every billed start except yours, and files a surprise, until you set
the limits again. A plain backup leaves the key out, so after restoring one, set the limits again.

**These limits catch mistakes, not intent.** Members run as your user, with a shell. A session that sets out to can read
the key, edit the ledger or the holds, or start an agent program outside `organism water`, where nothing counts it. Set
a hard spending limit with each provider as well (Anthropic Console, OpenAI, Google, xAI): that is the one a session
cannot change.

What it does not do:

- It does not see sessions you open yourself, such as Claude Code in a terminal.
- Root, when you start it yourself on a pipe with no price, is not refused, and what it costs is not known: it counts as
  nothing against the month until you set a price.
- It cannot be exact: a session may go over by what it uses in those three minutes, and what runs is an estimate until
  the program reports its cost at the end.
- It counts months and days in UTC and money in US dollars, as the programs report it.

So set a hard limit with each provider as well. `organism spend settle` closes sessions whose end nobody recorded, for
example after a crash; every start does the same first. `settle --past` also reads logs from before spend was tracked.

## Triads: three makers, one question

For a real fork in the road, when nobody can tell yet which way is right. Three scouts on three makers' models look into one
question, each from its own side and without seeing the others. Then their findings are compared with names and pipes hidden.

```bash
organism triad open rent-tents --question "Should we rent out tents too?" \
  --side "What campers do today" --side "What it would cost" --side "What could go wrong" \
  --pipe claude --pipe codex --pipe grok --budget 12 --dry-run     # who, and what it may cost; without --dry-run it starts
organism triad show rent-tents                                     # what they agree on, what is open, what led nowhere
organism triad follow rent-tents 1 --way a                         # the way you choose; root gets it as a wall from you
organism triad close rent-tents                                    # the scouts retire, what they found stays
```

Root can open one for you, for a request of yours that is still open. Nothing else can.

**A lap.** Each scout hands in up to eight findings, each with evidence: a file that exists, or a web address. Another
session sorts them: agreed, open, or led nowhere. The tool sends it back if a finding is missing, if it is in two places or if
an agreement does not quote both scouts word for word. The next lap asks all three about the open points and nothing else, in
neutral words: they are not told who said what, or how many.

| It ends when | What you get |
|---|---|
| they converge: nothing is open | what they agree on |
| a tension holds: it survived a lap aimed at it, two scouts stand on two sides with their own evidence, each side leads to different work, and it is known what would settle it | the ways that stay open, for you to choose from |
| the limit: 3 laps (`--laps`) or `--budget` | what is agreed, and what is still unclear. `organism triad more` goes on from there |

**What an agreement is worth.** Makers count, not pipes. Two makers or more: "seen again", and root writes it into its canon as
PROVISIONAL. One maker: "seen once", PRELIMINARY, because models from one maker share their mistakes. Gemini and Antigravity
are one maker, and a model whose maker the kit does not know counts as nobody. It never says "confirmed": three models can be
wrong together.

**Who compares.** A maker that has no scout out: `--compare`, or the first one you are logged in to. Without a fourth the
scouts' own programs take turns, and the result says so.

**Working apart.** A scout's brief does not say who else is out. Claude Code and Grok refuse a look into another scout's folder
(`core/hooks/scout_hook.sh`), and Codex and Grok let a scout write only in its own. Afterwards the tool reads each scout's log:
one that looked anyway keeps its findings, but they support no agreement. Codex's log does not say what it did, so its own
record under `~/.codex/sessions` is read; if there is none, the result says it could not be checked. This catches mistakes, not
a model that hides what it does.

**Cost.** Four sessions a lap, or more when one has to be repeated (three tries each). `--budget` holds for the whole triad and
over all its laps; `organism spend limit --triad N` sets one for each triad that has none. A pipe that does not say what it
costs needs a price first: with a budget or a limit set, the triad does not open without one. What `organism triad step`
starts (cron, or the end of a session, moving the triad on) counts as unattended even when you opened the triad, so
like any timer it waits for a monthly limit. Scouts take turns when there is no room for all three, and each session has 90 minutes
(`ORGANISM_TRIAD_MAX_MIN`).

It goes on by itself after every session; cron looks every five minutes after the ones that had to wait. Everything is in
`triads/<id>/`: `triad.json`, and each scout's findings lap by lap. `organism loop show <id> --member <id>-compare` has its laps.

## Alerts: what you should know now

```bash
organism alert list          # what is true now, what needs you first (--json for data)
organism alert test          # does a message reach you?
organism alert quiet <key>   # you have decided to leave it: still listed, no longer asking
```

An alert is worked out from how things stand. So nobody has to close it: it goes away when it is no longer true.

| Level | When | Sent |
|---|---|---|
| needs you | the month is spent; the limits were changed past the command; a triad is back with something to choose | once |
| once | 75% or 90% of the month; a pipe refuses its key, has no credit left, is used up for now, or does not answer; a triad is back and agrees, or could not finish | once, without a sound on Telegram |
| quiet | a day's or a member's limit is reached; at this pace the month runs out early; a plan is 80% used; a loop costs money and gets no closer; a cost is not known; timers wait for a limit; a triad waits for room or money | no |

They go to your Telegram chat once that is set up (`integrations/telegram/SETUP.md`), or to a command of your own:
`ORGANISM_ALERT_CMD` in `.env`, run with the text as its argument. The meters look again after every session and every
stop, and cron every five minutes, so a swarm without cron still sends them. What happened is in `logs/alerts.jsonl`.

A pipe's alert ends with the next session that works on it. When a pipe fails the kit does not move its members by
itself; see Failover between pipes.

## The four channels

| Channel | Write | Read | Lifecycle |
|---|---|---|---|
| walls | `organism wall write --from A --to B --type T --cite ... --anti-binder ... --why-rejected ... --resurrection ...` | `organism wall list --to B --status PENDING` | PENDING → ACCEPTED → IN_PROGRESS → COMPLETED / FAILED → RETRY (max 3) → ESCALATED, via `organism wall ack <file> --status S` |
| patches | `organism patch create ...`, then add `*.patch` files and list them in the manifest | `organism patch list` | PENDING → REVIEWED → APPLIED / REJECTED, via `organism patch apply <bundle>` |
| surprises | `organism surprise file --originator X --direction "..." --urgency routine/elevated/critical --anti-binder "..."` | `organism surprise list` | REPORTED → ACKNOWLEDGED → INTEGRATED / DEFERRED, via `organism surprise triage <file> --status S` |
| archive | `organism archive` (hourly by cron) | `archive/<member>/`, `archive/index.jsonl` | append-only |

Every wall also records `request` and `in_reply_to` (above); both may be null.

Rules the tools enforce: every wall has `citations` and a full `anti_binder`; a patch is applied only after
`git apply --check` passes, and is rolled back if a verification gate fails; a surprise filed with `--key` updates
the open one with that key instead of piling up copies.

`organism refresh` rebuilds the dashboards: `walls/state.json` (pending per channel, oldest pending, reply fraction,
malformed walls), `patches/state.json`, `surprises/state.json` (open by urgency; 7-day arrivals against
integrations, rule SW-4), `archive/state.json`. `organism prune` moves finished walls older than 7 days into
`walls/.pruned/` (nothing is deleted).

## URGENT signals

```bash
organism urgent send sub-billing --message "stop invoicing until the tax fix lands" --from steward-ops
organism urgent send all --message "read the new canon section on refunds"
```

The file `walls/URGENT_<member>.json` is signed with `.organism/urgent_hmac.key`. The urgency hook shows it to that
member at its next tool call and moves it to `walls/consumed/`. A broadcast (`all`) reaches each member once.
Signals with a missing or wrong signature are moved to `walls/consumed/rejected/` and never shown.

## Hooks

`organism hooks install` writes two PreToolUse hooks into `.claude/settings.json` of the organism root and of every
member directory (project settings only; your `~/.claude` is untouched; other settings are kept):

- `core/hooks/urgency_hook.sh` (every tool call): delivers signed URGENT signals;
- `core/hooks/refocus_hook.sh` (Bash, Write, Edit): denies writing a new wall file without `anti_binder`, and prints
  the rule ids to cite on wall writes and session starts.

The folders of a triad's scouts get a third one, `core/hooks/scout_hook.sh` (see Triads).

These hooks run in Claude Code and Grok Build. Grok passes on only the first 256 characters of a refusal, so an URGENT
names the file to read before it repeats the text. The other pipes do not run Claude Code hooks; for them the same rules reach the
session through the prompt, and the tools (`organism wall write` and the rest) refuse malformed input.

## Rules: one source

`rules/source.json` is the only place the rule text lives (SW-7). `rules/render.py` generates `theory/FORMULAS.md`,
the standing block in every prompt (`rules/generated/standing.txt`), the hook banner, and the rule block in every
member's `CLAUDE.md`.

```bash
organism rules check     # exit 1 if any copy is stale (hourly by cron; a stale copy files a surprise)
organism rules render    # refresh the rule block in every member charter (after `git pull` of the toolkit)
```

Toolkit maintainers edit `rules/source.json`, then run `organism rules render --kit` and commit the result.

## Sensors

| Sensor | Command | What it watches |
|---|---|---|
| host watchdog | `organism sensors host` | free memory, free disk, size of `logs/`; critical surprise on breach |
| drift | `organism sensors drift` | per member: share of its walls with a full anti_binder and with rule-id citations; one surprise per member and condition; groups breaches by pipe when drift is organism-wide |
| wake | `organism wake` | members with walls PENDING longer than one round trip (100 min) and no live session; dry run unless `--apply` |
| wall check | `organism wall check` | malformed walls |
| doctor | `organism doctor` | everything above plus tools, logins, hooks, rules, stale dashboards, uncertified members |

Thresholds are environment variables named in each command's `--help`; their defaults are conventions to refit.
`ORGANISM_ALERT_CMD` in the crontab environment is also called with host alerts (see Alerts).
Every sensor's own liveness is checked by something else: `doctor` warns when the dashboards or the host watchdog log
are more than an hour old (rule SW-10).

## Schedule

```bash
organism cron print            # the block for this organism, absolute paths
organism cron install --yes    # merge it into your user crontab (only this organism's block is replaced)
organism cron remove --yes
```

Default: triads and alerts every 5 minutes; dashboards every 15 minutes; archive, rules check, wall check and wake hourly; host watchdog every
10 minutes; drift every 6 hours; prune daily. Wake only starts sessions when `ORGANISM_WAKE_APPLY=1` is set in the
crontab environment and a monthly spend limit is set; run it in dry-run mode for a few days first and read
`logs/wake.jsonl`.

## Backup and restore

```bash
organism backup --dest /mnt/backup                                # plain: keys left out
organism backup --dest /mnt/backup --passphrase-file ~/.org-pass  # encrypted with gpg, keys included
organism restore /mnt/backup/organism-my-org-<time>.tar.gz --into ~/my-org-restored
```

Logs, run files and `.git/` are left out (push your organism's git history to a remote of your own if you want it).
Each archive has a `.json` sidecar with its sha256; restore refuses a damaged archive, a non-empty target, and archive
entries that would land outside the target. After a plain restore, copy your keys back into `.env`. `--keep N` keeps
only the newest N archives of this organism in the destination.

## Failover between pipes

Every pipe is a different company's CLI (or, for `open`, your own model server). If one stops working, route all
sessions through another for a while:

```bash
export ORGANISM_PIPE_OVERRIDE=open:local     # or codex, gemini, antigravity, grok, claude
organism water sub-billing --task "..." --dry-run
```

Members marked `"pipe_locked": true` in the registry keep their pipe under an override unless you also set
`ORGANISM_PIPE_FAILOVER_ACK=owner`; use the lock for members whose judgement you have only checked on one pipe.
The `open` pipe with the `local` endpoint needs no outside provider at all (a llama.cpp, Ollama or vLLM server on
the machine); expect it to be slower and weaker, and treat its output on judgement-heavy members as PRELIMINARY.
Endpoints are in `lib/pipes/open_endpoints.json`; copy it to `.organism/open_endpoints.json` to change them for one
organism.

`organism agents-md` repairs the `AGENTS.md → CLAUDE.md` symlinks that let codex, OpenCode and Antigravity load
the same charters as Claude Code.
