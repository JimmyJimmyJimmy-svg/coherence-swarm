# Boundary alignment canon v0.1 (PROVISIONAL): agent, member and organism boundaries

Scope: any boundary where two agents, two members, or two organisms exchange work: inside a wave of helpers, between
members of one organism, and between your organism and someone else's. The BA ids are defined here only (they are not
in the generated rule table).

Inputs: three derivations (theory, engineering, literature plus records), one from a different model family. Tier
PROVISIONAL: no prospective test yet; one organism (F-CT-2, N=1).

## Rules

| Id | Rule | Retract if |
|---|---|---|
| BA-1 OBJECT | Misalignment = sum over shared objects of (downstream use) × (mismatch at use, 0 or 1). Linear and directional. No angle form at these boundaries. [A3, B4; SA-5] | A test shows a quadratic or threshold form. |
| BA-2 SPLIT | Delivery is throughput; declared loops and caught repairs are complexity; undeclared coupling and unseen mismatch are leakage. Declaring and checking moves cost from leakage to complexity. Check the most-used objects first. | Declared and checked objects cause seam problems as often as undeclared ones. |
| BA-3 CARD | Each party publishes a versioned **boundary card**: shared objects (owner, version); read and write surface; return contract with a runnable acceptance check; tick and liveness; authority and privacy limits; failure behaviour; identity (model, pipe, version, canon hash); binder. Nothing self-assessed. | A field's presence does not change measured misalignment. |
| BA-4 TWO GATES | Placement is verified by an echo through the real channel; intent by a declared-action check. If either fails, the boundary is worth nothing. | Boundaries passing both are still routed around. |
| BA-5 HANDSHAKE BEFORE WORK | Exchange cards, diff them both ways, probe the most-used shared objects, before the first work crosses. | Handshake cost exceeds the seams it prevents. |
| BA-6 CODEC, NOT COURIER | Translation is a versioned mapping at each side's send and receive, never an added agent in the line. One writer per direction, frozen per wave. | A mediating agent beats the codec at equal throughput. |
| BA-7 VERSION ON EVERY MESSAGE | Each message names the card and reference versions it assumes; receivers flag stale ones. | Stamped messages show no fewer stale-reference defects. |
| BA-8 ENFORCE YOUR OWN HALF | Validate everything sent and received against the card (schema, enums, non-empty). Never depend on the other side's internals. | Receive-side gates add more complexity than the leakage they remove. |
| BA-9 METER THE BOUNDARY | Reply fraction, oldest unanswered, undeclared-object rate, probe mismatch, malformed rate. Each meter has a liveness check run by another process. | Meters still lag people in noticing incidents. |
| BA-10 FINGERPRINT FROM PROBES | The receiving side chooses the handshake's probes, drawn per handshake from a pool it holds and far larger than any exposure, and scores the answers itself; never self-computed by the sender. Keyed to model, version and card; re-run on every change (BA-11). Uses: identify model or pipe, detect drift, measure distance on shared objects. **Status:** the probe leg works as a version-drift sensor in the authors' trial. A prose-style fingerprint leg was tried and failed its own retraction test (re-runs of one agent were as far apart as different agents; mimics passed); it is UNVALIDATED and not in force. | Re-run stability or outcome prediction fails. |
| BA-11 CHANGE TRIGGERS RE-PROBE | Any change of model, version, canon or purpose bumps the card and re-probes before the next wave. Members that define alignment stay on one pipe; checkers are decorrelated. | Cross-pipe mismatch is measured at zero. |
| BA-12 ONE STANDARD, THREE PROFILES | Inside a wave / inside the organism / across organisms (two half-cards plus a jointly versioned agreement). Each side declares and checks its own Sel. Separation revokes, archives and prunes. | A profile's fields fail to predict misalignment there; then give it its own standard. |

## Never

Angle arithmetic at these boundaries; keyword or self-computed fingerprints used as evidence; requiring a shared model,
canon or vocabulary; an intermediary agent in the line by default; adopting a whole protocol without scoring it;
content inside cross-organism fingerprints; "distance from us" as the measure; zero-leakage claims.

## Carriers

Existing protocols (MCP, agent cards, JSON Schema) can carry the card as an extension where the other side speaks
them. They are not the standard: scored against BA-3, their fields are all self-declared and carry no drift, rhythm,
load, proof or separation.

## In this toolkit

Inside the organism, the wall schema, the registry entry and the member charter together are a minimal card (owner,
owns, binder, pipe, channels). Fuller cards (BA-3) and handshakes (BA-5) matter most at the organism's outer
boundaries: integrations, other organisms, and outside agents calling your tools.
