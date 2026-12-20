# Takuza platform architecture

Draft 0.2. Status: proposal. This document describes the technical outline of Takuza, the platform that runs games written in Komaji. [SPEC.md](SPEC.md) defines the language. This document defines the services around it: how a game is built, published, played, watched, and replayed.

Business topics are out of scope: content review policy, payments, creator revenue, and game discovery.

## Contents

1. [Design rules](#1-design-rules)
2. [Components](#2-components)
3. [The engine library](#3-the-engine-library)
4. [Game packages and the registry](#4-game-packages-and-the-registry)
5. [Match lifecycle](#5-match-lifecycle)
6. [Client protocol](#6-client-protocol)
7. [Storage and recovery](#7-storage-and-recovery)
8. [Clocks, disconnects, and bots](#8-clocks-disconnects-and-bots)
9. [Spectators and replays](#9-spectators-and-replays)
10. [The client](#10-the-client)
11. [Creator tools](#11-creator-tools)
12. [Security](#12-security)
13. [Versioning](#13-versioning)
14. [Scaling](#14-scaling)

## 1. Design rules

These rules come from the language guarantees in SPEC.md section 1. Every component below follows them.

1. **The server decides.** Only the match host runs the rules. A client sends move requests and draws projections. A modified client can send bad moves, and the engine rejects them. It cannot see hidden data, because the data never reaches it.
2. **One engine everywhere.** The match host, the creator simulator, the bot runner, and the replay verifier run the same engine library at the same version. So a replay on a laptop produces the same states as the match did on the server.
3. **The history is the truth.** A match is stored as its game version, its options, its seed, and its move history. Snapshots only make loading faster.
4. **Creators ship data, not server code.** A game package holds IR, assets, and view-side TypeScript. Nothing in a package runs on the server.

## 2. Components

```mermaid
flowchart LR
  subgraph Studio[Creator studio]
    ED[Editor] --> CC[Compiler and checker]
    CC --> SIM[Simulator and fuzzer]
  end
  CC -->|package| REG[(Registry)]
  REG --> MH[Match host]
  REG --> CL[Client]
  LB[Lobby] --> MH
  CL <-->|WebSocket| GW[Gateway]
  GW <--> MH
  MH --> LOG[(Match store)]
  BOT[Bot runner] <--> GW
  LOG --> RP[Replay service]
```

| Component | Responsibility |
| --- | --- |
| Editor | Edits `.kmj` files and assets. Shows checker diagnostics as the creator types. |
| Compiler and checker | Parses `.kmj` into IR, resolves names, checks types and every rule in SPEC.md section 17, and generates TypeScript types for custom parts. |
| Simulator and fuzzer | Runs the engine locally with every seat controlled by the creator or by bots. Runs random playouts to find rule faults ([section 11](#11-creator-tools)). |
| Registry | Stores immutable game packages by content hash. Serves IR to match hosts and IR, assets, and part bundles to clients. |
| Lobby | Creates matches, offers the options that the game declares, fills seats with players or bots, and picks a match host. |
| Match host | Holds the authoritative state of a match. Runs the engine, keeps clocks, and computes projections. |
| Gateway | Ends WebSocket connections, checks the session, and routes messages between clients and match hosts. |
| Match store | Holds match records: header, history, snapshots, and final result. |
| Bot runner | Plays seats as bots. It connects through the gateway like a client and receives projections only. |
| Replay service | Serves finished matches for replay and lets anyone verify the seed commitment. |
| Client | Runs a view: draws the projection, hosts custom parts, animates events, and sends moves. |

## 3. The engine library

The engine is one deterministic library with no I/O, no clock, and no ambient randomness. It is written in Rust and built for native servers and for WebAssembly in the studio and the client tools. [TECH_STACK.md](TECH_STACK.md) gives the reasons and the libraries.

```
init(ir, options, seed)          -> State
decision(state)                  -> Decision | Finished(result)
legal(state, player, path?)      -> MoveTree page
apply(state, move)               -> (State, Event[]) | Fault
project(state, viewer)           -> Projection
projectEvents(events, viewer)    -> ProjectedEvent[]
```

- `init` evaluates variable initializers and `setup`, then advances to the first decision point.
- `decision` names the decision kind, the deciding players, the ask name if any, and the decision sequence number.
- `legal` returns the move tree of SPEC.md section 13, one page at a time. `path` selects a branch to expand.
- `apply` validates and resolves one move, as SPEC.md section 12.4 describes, and advances to the next decision point. On a rule fault it returns the fault and no new state.
- `project` and `projectEvents` apply SPEC.md section 14. They need the per-match handle key, which the match host passes in and never stores in the state.

`State` serializes to a canonical byte form. Its hash after each move is part of the match record, so two engines can compare their runs move by move.

## 4. Game packages and the registry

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
- Publishing requires a clean checker run: no errors. It also requires a fuzzer run with no rule faults ([section 11](#11-creator-tools)).

## 5. Match lifecycle

```mermaid
sequenceDiagram
  participant L as Lobby
  participant H as Match host
  participant C as Clients
  L->>H: create(game hash, options, seats)
  H->>H: seed = random 256 bits, handle key = random
  H->>C: start(seed hash, projection per seat)
  loop until finished
    H->>C: decision(seq, waiting for, own move tree page)
    C->>H: move(seq, move)
    H->>H: apply, append to history
    H->>C: projected events, next decision
  end
  H->>C: result, seed
  H->>H: archive record
```

1. **Create.** Before the match starts, the lobby shows each `option` that the game declares ([SPEC 5.8](SPEC.md#58-options)), with its label and its default, and offers every value of its type. The lobby sends the package hash, the options (the player count and the value of every declared option), and the seat assignments. The host loads the IR from the registry and rejects a value that is outside the type of its option. The player who creates the match chooses the option values, and the values are fixed once the match starts.
2. **Commit.** The host draws the seed and the handle key from the operating system's secure random source. It publishes the SHA-256 of the seed.
3. **Initialize.** The host calls `init` and sends each seat its projection.
4. **Play.** For each decision, the host sends every client the projected events and the list of players it waits for. It sends each deciding player the first page of that player's move tree. It accepts the first valid move with the current sequence number and rejects the rest. In a `simultaneous` node, the decision stays open until the reveal. The host accepts a later move from a player who has already submitted, and the new submission replaces the old one ([SPEC 12.6](SPEC.md#126-simultaneous-resolution)). Each submission carries the player's own counter, and the engine ignores one whose counter is not above the last accepted one ([SPEC 12.2](SPEC.md#122-decision-points)). The host tells other players only that the player has submitted. It tells the submitter about each replacement.
5. **Finish.** When `decision` returns `Finished`, the host sends the result, publishes the seed, and writes the final record.
6. **Fault.** On a rule fault, the host stops the match with the status `faulted`, records no result, and files a report for the creator with the history and the engine trace.

## 6. Client protocol

Clients talk to their match host over one WebSocket through the gateway. Messages are JSON in this draft. A binary encoding can replace JSON later without a change in meaning.

Client to server:

| Message | Fields | Meaning |
| --- | --- | --- |
| `hello` | `match`, `token`, `last_event` | Join or rejoin. `last_event` is the last event number the client has in its own stream. |
| `move` | `seq`, `move` | Submit a move for decision `seq`. `move` is a move record of [ir-schema.md section 14.2](ir-schema.md#142-move-records). A `submit` carries `counter`. |
| `expand` | `seq`, `path` | Ask for a deeper page of the move tree. |
| `ping` | | Keep the connection alive and measure latency. |

Server to client:

| Message | Fields | Meaning |
| --- | --- | --- |
| `snapshot` | `event`, `projection`, `decision` | The full projection for a fresh or late client. |
| `events` | `from`, `events`, `decision` | Projected events of the client's stream since event number `from`, and the new decision. |
| `tree` | `seq`, `path`, `children`, `more` | A page of the move tree, sent only to the deciding player. |
| `move_result` | `seq`, `counter`, `accepted`, `reason` | The answer to a `move`. `counter` is present for a `submit`. |
| `clock` | `player`, `remaining_ms` | The clock of the current decision. |
| `finished` | `result`, `seed` | The end of the match. |

Rules for the protocol:

- Each viewer has its own event stream: one per seat, and one that all spectators share. A stream numbers its events from 1 without gaps, and an event that a viewer does not receive takes no number in that viewer's stream. So the numbers do not show that other viewers received events ([SPEC 14.4](SPEC.md#144-events-and-log-in-projections), [SEMANTICS.md section 11.5](SEMANTICS.md#115-records-and-projected-events)).
- A client that sees a gap in its stream sends `hello` with its last number. The host answers with `events` from that number when it still holds them, and with `snapshot` otherwise. `snapshot` carries the number of the last event that the projection includes.
- `move` is idempotent. The host answers a repeated `move` for an old `seq` with the original `move_result`. While a simultaneous decision is open, each `submit` carries the player's counter ([SPEC 12.2](SPEC.md#122-decision-points)). The host answers a `submit` whose counter equals the last accepted one with the original `move_result`. It answers a `submit` whose counter is below the last accepted one with `accepted: false` and the reason `superseded`. The engine ignores both. A client gives each new submission in one node the next counter, starting at 1, also after it reconnects, because its projection holds the last accepted counter.
- `reason` names a rejection by kind, as `apply` gives it ([SEMANTICS.md section 9.2](SEMANTICS.md#92-the-procedure)): `finished`, `stale`, `wrong_move`, `illegal`, `replace_limit`, or `superseded`. A move that names a piece by an id that the player does not see as an id gets `illegal`, as any illegal move does ([SPEC 14.3](SPEC.md#143-piece-identity-in-projections)).
- The host never sends one player's `tree` or `decision` details to another player.

## 7. Storage and recovery

The match store keeps for each match:

- the header: package hash, engine version, options (the player count and the value of every declared option, [ir-schema.md section 14.5](ir-schema.md#145-match-options)), seats, seed hash,
- the history: each accepted move, its decision number, the player, the server time, and a mark when a timeout chose it. A submission that a later submission replaced stays in the history,
- the state hash after each move,
- a snapshot of the state every 50 moves,
- after the end: the seed, the result, and the final state hash.

Each move is written before the host sends its events. If a host stops, a new host loads the latest snapshot, replays the moves after it, checks the state hashes, and continues. The record keeps, with each snapshot, the number of the last event of each viewer stream. The new host continues each stream from there, so a client that reconnects with `hello` gets the same numbers that the old host would have sent. The numbers follow from the history, so a host can also recount them by replaying the history from the start. The seed and the handle key are stored encrypted, and only match hosts can read them during the match.

## 8. Clocks, disconnects, and bots

**Clocks.** The match host keeps every clock. A client clock only shows the host's value. When the game sets `timeout`, the host applies SPEC.md section 12.9: it chooses the first legal move in canonical order and records it. In a `simultaneous` node, each participant has their own clock. The host reveals when every participant has a submission, or when the clock of every participant without one has run out. A participant who has a submission gets no timeout move, and can replace the submission until the reveal.

**Disconnects.** When a seated player disconnects, the host keeps their clock running. The lobby setting `on_disconnect` chooses what happens after a grace period of 60 seconds:

- `wait`: the clock keeps running, and timeouts make the moves. This is the default for games with `timeout`.
- `bot`: a bot takes the seat until the player returns. The record marks the moves that the bot made.
- `abandon`: the match ends, and the platform records the result as abandoned.

**Bots.** A bot is a program that chooses among legal moves. It is not part of the engine, and the engine stays deterministic because a bot's moves enter the history like any other moves.

- A bot connects through the gateway and receives the same projection and move tree as a human in that seat. A bot never receives the full state.
- The default bot runs Monte Carlo tree search with determinization: it samples full states that match its projection, then plays them forward with the engine. Determinization needs a sampler that fills the hidden pieces in a way that matches the projection. The sampler must work from the projection and the IR alone. [OPEN_QUESTIONS.md](../OPEN_QUESTIONS.md) records how to build it.
- Bots fill empty seats, play in the creator simulator, and give a difficulty estimate for the game page.

The rule "no AI during a game" in the language design means that the rules and the engine never call a model or any non-deterministic service. Bots follow that rule because they are players, outside the engine.

## 9. Spectators and replays

**Spectators** receive the public projection of SPEC.md section 14.7. A match can also offer full-information spectating with a delay, for example two minutes or until the match ends. A delayed spectator receives full projections from a separate stream that the host builds with the delay. A seated player can never join that stream for their own running match.

**Replays.** After a match ends, the replay service serves the header, the seed, and the history. The replay viewer runs the engine library in the browser, so it can show the match from any seat or with full information. Anyone can check two facts:

- The SHA-256 of the published seed equals the hash published at the start.
- Replaying the history from the seed gives the recorded state hashes.

A replay that a player shares during a match is not possible, because the seed is still secret and the replay service serves only finished matches.

## 10. The client

The client is a web application. It runs in browsers and in thin native shells for mobile.

- **View selection.** The client picks a view as SPEC.md section 15.10 describes and switches when the viewport size crosses a `when` condition.
- **Renderer.** The renderer interprets the view IR: it lays out the parts, applies looks, and draws on a 2D canvas, with DOM overlays for text and buttons so that screen readers can read them.
- **State.** The client keeps the latest projection and applies projected events to it. It never computes rules. It evaluates view expressions, which read only the projection.
- **Animation queue.** Events become animations in order (SPEC.md section 15.8). Input stays open during animations. A move made during an animation is sent at once.
- **Input.** Gestures become moves through the bindings (SPEC.md section 15.5). The client checks a move against its copy of the move tree before sending it, to give immediate feedback. The server still decides.
- **Part host.** The client creates the sandboxed frames for custom parts, passes props, relays events and legal targets, and runs the watchdog of SPEC.md section 16.6.
- **Accessibility.** Every part has a text description. The "built-in parts only" setting turns off custom parts. A list view of all legal moves, generated from the move tree, works with keyboards and screen readers in every game.

## 11. Creator tools

| Tool | What it does |
| --- | --- |
| Checker | Runs the checks of SPEC.md section 17 on every edit. |
| Simulator | Plays a match locally with any mix of creator-controlled seats and bots. The creator can switch the screen to any seat's projection, including spectators. |
| Fuzzer | Plays thousands of matches with random legal moves for every player count. It reports rule faults with the history that caused them, the step usage per resolution, match lengths, and actions that were never legal. |
| Golden tests | A creator saves a history with its final state hash as a test. The studio replays every saved test after each edit and shows which ones changed. |
| Projection diff | Shows, for one state, what each seat can see, side by side, so the creator can check visibility. |
| Part workbench | Runs a custom part with props the creator sets by hand, and shows the messages it sends. |

The fuzzer runs on the platform before publishing, with a fixed number of matches per player count. Publishing requires zero rule faults in that run.

## 12. Security

| Threat | Defense |
| --- | --- |
| A client reads hidden data | The server sends only projections (SPEC.md section 14). The option visibility rule keeps move trees free of hidden data. |
| A client tracks a card through a shuffle | Handles change on every shuffle and every hide, and come from a keyed hash with a per-match key (SPEC.md section 14.3). |
| A player predicts random results | The seed stays on the server. The stream is ChaCha20, so observed results do not reveal its state (SPEC.md section 12.7). |
| The server rigs random results | The seed hash is published at the start and the seed at the end, so anyone can replay and compare. |
| A client sends illegal or repeated moves | The engine checks every move against the legal set. Decision sequence numbers make repeats harmless, and submit counters keep a delayed old submission from replacing a newer one (SPEC.md section 12.2). |
| A client probes for hidden pieces by id | The host accepts an id only for a piece that the player sees as an id now, and checks this before anything else. Every rejection of that kind gives the same reason as any illegal move, so the answer shows nothing that the player does not already see (SPEC.md section 14.3). |
| A client counts other players' events | Each viewer's event stream numbers only its own events, without gaps (SPEC.md section 14.4). |
| A custom part steals data or calls home | The part runs in a sandboxed frame with no network, no storage, and no access to the page. It receives only `me`'s projection. |
| A custom part freezes the client | The watchdog stops it and shows the fallback. |
| Rules exhaust the server | The step limit bounds each resolution. The move limit bounds each match. Rules contain no creator code. |
| A package changes after publishing | Packages are content-addressed and immutable. A match records the hash it ran. |

Collusion between players, such as sharing hands over voice chat, is out of the platform's reach and out of scope.

## 13. Versioning

Three versions matter.

| Version | Who sets it | Rule |
| --- | --- | --- |
| Game version | The creator, in the `game` header | Semantic versioning. Each published version is immutable. A running match keeps its version until it ends. New matches use the latest version unless the lobby picks another. |
| IR schema version | The platform | Each package records the schema version it was compiled with. The registry keeps old schema versions readable. |
| Engine version | The platform | A match records the engine version it started with and finishes on it. A change to semantics, such as a new trigger order, needs a new major engine version. Match hosts keep the old major versions as long as matches or replays use them. |

A replay names its package hash and engine version, so it plays back exactly, even after the creator publishes new versions.

## 14. Scaling

- A match is a single-writer actor. One host owns it at a time. The lobby assigns matches to hosts by match id, and the gateway routes by the same id.
- The work for one move is bounded by the step limit. The default limit of 100,000 steps fits in a few milliseconds on one core, by estimate. The real figure needs measurement with the first engine.
- A match state is small: thousands of pieces at most, by the piece limit. So a host can keep many matches in memory and move a match to another host by sending its snapshot and recent moves.
- Projections are computed per viewer and per event. A host caches the projection of each connected viewer and updates it with the projected events, instead of projecting the full state each time.
