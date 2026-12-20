# Takuza platform contracts

Draft 0.2. Status: proposal. This document is normative. It defines the interfaces that every Takuza implementation must keep: the engine library, the game package, the client protocol, the match record, and the versioning rules. [SPEC.md](../komaji/SPEC.md) defines the language. [architecture.md](../../docs/architecture.md) explains the system around these contracts.

## Contents

1. [The engine library](#1-the-engine-library)
2. [Game packages and the registry](#2-game-packages-and-the-registry)
3. [Client protocol](#3-client-protocol)
4. [Storage and recovery](#4-storage-and-recovery)
5. [Versioning](#5-versioning)

## 1. The engine library

The engine is one deterministic library with no I/O, no clock, and no ambient randomness. It is written in Rust and built for native servers and for WebAssembly in the studio and the client tools. [tech-stack.md](../../docs/decisions/tech-stack.md) gives the reasons and the libraries.

```
init(ir, options, seed)             -> State
decision(state)                     -> Decision | Finished(result)
legal(state, player, path?, start?) -> MoveTree page
apply(state, move)                  -> (State, Event[]) | Fault
project(state, viewer)              -> Projection
projectEvents(events, viewer)       -> ProjectedEvent[]
```

- `init` checks the options, with one value per seat for each per-player option, and every `lobby` condition. It evaluates the seat sets of `shown to`, the variable initializers, and `setup`, then advances to the first decision point.
- `decision` names the decision kind, the deciding players, the ask name if any, and the decision sequence number.
- `legal` returns the move tree of SPEC.md section 13, one page at a time. `path` selects a branch to expand, and `start` the position in that branch where the page begins, 0 by default. Each page runs within one step budget equal to the step limit. When the budget runs out, the page returns the children that it has found and reports that more follow, with the `start` of the next page ([SEMANTICS.md section 8.3](../komaji/SEMANTICS.md#83-the-move-tree)).
- `apply` validates and resolves one move, as SPEC.md section 12.4 describes, and advances to the next decision point. On a rule fault it returns the fault and no new state.
- `project` and `projectEvents` apply SPEC.md section 14. They need the per-match handle key, which the match host passes in and never stores in the state.

`State` serializes to a canonical byte form. Its hash after each move is part of the match record, so two engines can compare their runs move by move.

## 2. Game packages and the registry

A game package is an archive with this layout:

```
manifest.json      game id, version, IR schema version, engine version range, player counts, languages
game.ir.json       the checked IR
assets/            images, sounds, fonts referenced by views
parts/             custom part bundles, one ES module each, built by the platform
parts.d.ts         TypeScript types generated from the part declarations
checks.json        checker output: warnings, move-budget bounds, coverage from the fuzzer
```

- The platform builds part bundles itself from the creator's TypeScript, with a fixed bundler version. A package cannot contain a prebuilt bundle.
- The registry names a package by the SHA-256 of its contents. The pair (game id, version) points to exactly one hash, and never changes after publishing.
- Publishing requires a clean checker run: no errors. It also requires a fuzzer run with no rule faults ([architecture.md section 7](../../docs/architecture.md#7-creator-tools)).

## 3. Client protocol

Clients talk to their match host over one WebSocket through the gateway. Messages are JSON in this draft. A binary encoding can replace JSON later without a change in meaning.

Client to server:

| Message | Fields | Meaning |
| --- | --- | --- |
| `hello` | `match`, `token`, `last_event` | Join or rejoin. `last_event` is the last event number the client has in its own stream. |
| `move` | `seq`, `move` | Submit a move for decision `seq`. `move` is a move record of [ir-schema.md section 14.2](../komaji/ir-schema.md#142-move-records). A `submit` carries `counter`, and in a `per` node `orders` with the whole sheet. |
| `expand` | `seq`, `path`, `start` | Ask for a deeper page of the move tree, or for the next page of a branch. For a `per` decision, the first step of `path` is the index of an element ([SPEC 13.1](../komaji/SPEC.md#131-the-move-tree)). `start` is 0, or the `next` of the last page of that branch. |
| `ping` | | Keep the connection alive and measure latency. |

Server to client:

| Message | Fields | Meaning |
| --- | --- | --- |
| `snapshot` | `event`, `projection`, `decision` | The full projection for a fresh or late client. |
| `events` | `from`, `events`, `decision` | Projected events of the client's stream since event number `from`, and the new decision. |
| `tree` | `seq`, `path`, `children`, `more`, `next` | A page of the move tree, sent only to the deciding player. For a `per` decision, the children of the root are the elements, projected for the player. `more` is true when the page stopped before the last candidate, at its size or at its step budget, and `next` is then where the next page starts ([SEMANTICS.md section 8.3](../komaji/SEMANTICS.md#83-the-move-tree)). |
| `move_result` | `seq`, `counter`, `accepted`, `reason` | The answer to a `move`. `counter` is present for a `submit`. |
| `clock` | `player`, `remaining_ms` | The clock of the current decision. |
| `finished` | `result`, `seed` | The end of the match. |

Rules for the protocol:

- Each viewer has its own event stream: one per seat, and one that all spectators share. A stream numbers its events from 1 without gaps, and an event that a viewer does not receive takes no number in that viewer's stream. So the numbers do not show that other viewers received events ([SPEC 14.4](../komaji/SPEC.md#144-events-and-log-in-projections), [SEMANTICS.md section 11.5](../komaji/SEMANTICS.md#115-records-and-projected-events)).
- A client that sees a gap in its stream sends `hello` with its last number. The host answers with `events` from that number when it still holds them, and with `snapshot` otherwise. `snapshot` carries the number of the last event that the projection includes.
- `move` is idempotent. The host answers a repeated `move` for an old `seq` with the original `move_result`. While a simultaneous decision is open, each `submit` carries the player's counter ([SPEC 12.2](../komaji/SPEC.md#122-decision-points)). The host answers a `submit` whose counter equals the last accepted one with the original `move_result`. While an `ask each` is open, the host answers a repeated `answer` from a player who has answered with the original `move_result` too. It answers a `submit` whose counter is below the last accepted one with `accepted: false` and the reason `superseded`. The engine ignores both. A client gives each new submission in one node the next counter, starting at 1, also after it reconnects, because its projection holds the last accepted counter.
- `reason` names a rejection by kind, as `apply` gives it ([SEMANTICS.md section 9.2](../komaji/SEMANTICS.md#92-the-procedure)): `finished`, `stale`, `wrong_move`, `illegal`, `replace_limit`, or `superseded`. A move that names a piece by an id that the player does not see as an id gets `illegal`, as any illegal move does ([SPEC 14.3](../komaji/SPEC.md#143-piece-identity-in-projections)).
- The host never sends one player's `tree` or `decision` details to another player.

## 4. Storage and recovery

The match store keeps for each match:

- the header: package hash, engine version, options (the player count, the value of every declared option, and one value per seat for each per-player option, [ir-schema.md section 14.5](../komaji/ir-schema.md#145-match-options)), seats, seed hash,
- the history: each accepted move, its decision number, the player, the server time, and a mark when a timeout chose it. A submission that a later submission replaced stays in the history,
- the state hash after each move,
- a snapshot of the state every 50 moves,
- after the end: the seed, the result, and the final state hash. The result names the winners, a draw, or the rank of each seat. A `score` clause ranks every seat first and adds the shared score ([SPEC 11](../komaji/SPEC.md#11-end-conditions)).

Each move is written before the host sends its events. If a host stops, a new host loads the latest snapshot, replays the moves after it, checks the state hashes, and continues. The record keeps, with each snapshot, the number of the last event of each viewer stream. The new host continues each stream from there, so a client that reconnects with `hello` gets the same numbers that the old host would have sent. The numbers follow from the history, so a host can also recount them by replaying the history from the start. The seed and the handle key are stored encrypted, and only match hosts can read them during the match.

## 5. Versioning

Three versions matter.

| Version | Who sets it | Rule |
| --- | --- | --- |
| Game version | The creator, in the `game` header | Semantic versioning. Each published version is immutable. A running match keeps its version until it ends. New matches use the latest version unless the lobby picks another. |
| IR schema version | The platform | Each package records the schema version it was compiled with. The registry keeps old schema versions readable. |
| Engine version | The platform | A match records the engine version it started with and finishes on it. A change to semantics, such as a new trigger order, needs a new major engine version. Match hosts keep the old major versions as long as matches or replays use them. |

A replay names its package hash and engine version, so it plays back exactly, even after the creator publishes new versions.
