# Komaji execution semantics

Draft 0.3. Status: proposal. This document defines how the Takuza engine runs the IR of a Komaji game. [SPEC.md](SPEC.md) says what each construct means. This document fixes each procedure step by step, so that two engines written independently from it produce the same state bytes, the same state hashes, and the same step counts for every history.

Where this document and SPEC.md disagree, SPEC.md decides, and the difference is a bug in this document. [Section 14](#14-questions-for-spec) lists the questions that this document asked SPEC.md, with their answers, and the questions that are still open.

## Contents

1. [Conventions](#1-conventions)
2. [State](#2-state)
3. [Canonical bytes and the state hash](#3-canonical-bytes-and-the-state-hash)
4. [Expression evaluation](#4-expression-evaluation)
5. [Statement execution](#5-statement-execution)
6. [The trigger queue](#6-the-trigger-queue)
7. [Flow](#7-flow)
8. [Decisions and moves](#8-decisions-and-moves)
9. [Applying a move](#9-applying-a-move)
10. [Randomness](#10-randomness)
11. [Projection](#11-projection)
12. [Timeouts](#12-timeouts)
13. [Conformance testing](#13-conformance-testing)
14. [Questions for SPEC](#14-questions-for-spec)

## 1. Conventions

### 1.1 Pseudo-code

The pseudo-code is Rust-like.

- `s` is the working state. `cx` is the context of one call of `init` or `apply`: the step counter, the output records, the diagnostics, and the flag `resumed` ([section 2.5](#25-data-outside-the-state)).
- `?` passes a rule fault to the caller. `fault(kind)` raises one. A rule fault ends the whole `apply` or `init` call ([section 9.1](#91-rollback)). The one exception is a fault inside the check of one candidate move, which `candidate` catches ([section 8.2](#82-domains-and-the-canonical-search)).
- `charge(n)` adds `n` steps to the step counter of the running call ([section 4.2](#42-steps)).
- `emit(record)` appends a record to the output of the running call ([section 11.5](#115-records-and-projected-events)).
- `raise(event, current)` raises a trigger event ([section 6.1](#61-raising-an-event)). For the flow events and `action_done`, `raise` first emits the matching record. The statements emit the records of `enter`, `leave`, `shuffled`, `revealed`, and `rolled` themselves, because those records carry piece snapshots.
- `u8`, `u32`, `u64`, and `i32` are fixed-width integers. Engine counters that cannot overflow within the limits of [SPEC.md section 18](SPEC.md#18-limits) use plain arithmetic. Every arithmetic operation that a game can drive uses checked arithmetic and faults on overflow.

### 1.2 What this document decides

This document decides the representation of the state, its encoding, the order of evaluation, the step charges, the rollback method, and every procedure for which SPEC.md gives a result but no procedure.

Some procedures need an answer to a language question that SPEC.md leaves open. This document then takes a provisional answer so that engines agree, and marks it "Provisional" with the number of its entry in section 14, such as (Q32). A provisional answer changes when SPEC.md decides the question.

### 1.3 References to declarations and nodes

The state refers to declarations by index and to other IR nodes by id.

- A declaration is referred to by its index in its IR array ([ir-schema.md section 1.2](ir-schema.md#12-rules)): enums, components, zones, variables, options, actions, triggers, and end clauses. An enum member is referred to by its enum index and its member index. A component field is referred to by its index in `ComponentDecl.fields`. A cell field is referred to by its index in `ZoneDecl.cell_fields`.
- `Block`, flow node, `Binder`, `Ask`, and `ForEach` nodes are referred to by their `id` string ([ir-schema.md section 2.2](ir-schema.md#22-ids)). A published game version is immutable, so these ids stay valid for every match on that version.

### 1.4 Seats, zone instances, and cells

A player is a seat number `0..player_count`.

A zone instance is one zone of the game: a global zone, or one player's copy of a per-player zone.

```rust
struct ZoneInst { zone: u32, owner: Option<u32> }   // owner is the seat for a per-player zone
```

The canonical zone instance order lists the zones in `rules.zones` order. A global zone has one instance. A per-player zone has one instance per seat, in seat order. The canonical variable slot order uses the same rule over `rules.vars`.

A cell is a zone instance and a cell index. The cell index counts cells in canonical order ([SPEC.md section 5.3](SPEC.md#53-zones)).

| Kind | Cells | Index of a cell |
| --- | --- | --- |
| `grid W by H` | `(x, y)` with `0 <= x < W`, `0 <= y < H` | `y * W + x` |
| `hex radius R` | `(q, r)` with `abs(q) <= R`, `abs(r) <= R`, `abs(q + r) <= R` | Rows by ascending `r` from `-R` to `R`. In each row, `q` ascends from `max(-R, -R - r)` to `min(R, R - r)`. The index counts cells in that order from 0. |
| `graph E` | One per member of `E` | The member index |

**Corners and sides.** A hex zone that declares `corners` or `sides` has more cells after its hex cells: its corners, then its sides. The six directions of a hex position, in order, are `d0 = (1, 0)`, `d1 = (1, -1)`, `d2 = (0, -1)`, `d3 = (-1, 0)`, `d4 = (-1, 1)`, and `d5 = (0, 1)`. Corner `i` of position `h` is the point where `h`, `h + d(i)`, and `h + d(i + 1)` meet, with `i + 1` taken mod 6. Side `i` of `h` is where `h` and `h + d(i)` meet. A corner or side exists when at least one of its positions is a cell of the zone. So a zone of radius `R` has `6(R + 1)²` corners and `3(R + 1)(3R + 2)` sides. The engine numbers them by visiting the hex cells in canonical order, and for each its corners, or its sides, `0` to `5`. Each one not yet numbered takes the next index. The first corner takes the index after the last hex cell, and the first side the index after the last corner.

- Side `i` of `h` has the ends corner `i - 1` and corner `i` of `h`, with `i - 1` taken mod 6. Two corners are adjacent when they are the two ends of one side. Two sides are adjacent when they share an end.
- `corners(c)` of a hex cell lists its corners `0` to `5`, and `sides(c)` its sides `0` to `5`, in that order. `corners(s)` of a side lists its two ends, and `sides(k)` of a corner lists the two or three sides that end at it, by ascending index.

**Edge sets.** An `edge A, B in E` line also puts the edge in edge set `E`. `adjacent(c, E)` uses only the edges of `E`. Every other adjacency of a graph zone uses every edge.

Adjacency is the adjacency of [SPEC.md section 5.3](SPEC.md#53-zones). Grid cell `(x, y)` is adjacent to `(x ± 1, y)` and `(x, y ± 1)`. Hex cell `(q, r)` is adjacent to `(q + 1, r)`, `(q - 1, r)`, `(q, r + 1)`, `(q, r - 1)`, `(q + 1, r - 1)`, and `(q - 1, r + 1)`. Only cells inside the zone count. A graph node is adjacent to the nodes that share an `edge` line with it, as `ZoneDecl.edges` lists them ([ir-schema.md section 5](ir-schema.md#5-declarations)). The adjacency list of a cell is sorted by cell index and has no duplicates.

## 2. State

### 2.1 Values

```rust
enum Value {
    None,
    Bool(bool),
    Int(i32),
    Enum { e: u32, m: u32 },
    Player(u32),
    Piece(u32),
    Cell { zone: ZoneInst, index: u32 },
    Zone(ZoneInst),
    Bottom(ZoneInst),          // the destination bottom(z)
    List(Vec<Value>),
    Set(Vec<Value>),
    Map(Vec<Value>),
    Phase(String),             // a phase name
    Action(u32),
}
```

- A range value is an `Int`. The range belongs to the place that holds the value, not to the value.
- `Set` holds no two equal elements. It keeps the order in which elements were added ([SPEC.md section 4.7](SPEC.md#47-collections)).
- `Map` holds one value per key, in key order, with no keys stored. Key order is `false, true` for `bool`, member order for an enum, ascending for a range, and seat order for `Player`. The key of entry `k` is the `k`-th key in that order.
- An optional value is `None` or the value itself.
- Rules state holds no strings ([SPEC.md section 3.6](SPEC.md#36-literals)). `Phase` holds a phase name from the IR, which is part of the game, not of the state.

Equality is structural. Two `Piece` values are equal when their ids are equal. Two `Set` values are equal when each holds every element of the other, in any order. Every other compound value is equal when its parts are equal in order. `None` equals only `None`.

### 2.2 The state record

The state is one record. [Section 3](#3-canonical-bytes-and-the-state-hash) encodes it field by field in the order written here, so the order of fields is part of this specification.

```rust
struct State {
    format: u32,                 // the state format version, 1 in this document
    player_count: u32,
    options: Vec<Value>,         // one per option, in rules.options order, a Map from Player for a per-player option
    status: Status,
    rng: Rng,
    last_seq: u32,               // the sequence number of the newest decision, 0 before the first
    move_count: u32,             // accepted moves
    turn_number: i32,
    flow_done: bool,
    pieces: Vec<Piece>,          // index = piece id
    zones: Vec<Zone>,            // canonical zone instance order
    vars: Vec<Value>,            // canonical variable slot order
    var_stores: Vec<u32>,        // the store count of each variable slot, section 4.6
    cursor: Vec<FlowFrame>,      // the flow cursor, outermost first
    exec: Exec,                  // the statement machine and the continuation
}

struct Rng { key: [u8; 32], position: u64 }    // position counts 32-bit words consumed

enum Status { Running, Finished(Outcome) }
struct Outcome { clause: Option<u32>, kind: OutcomeKind }   // clause = index of the end clause
enum OutcomeKind {
    Winners(Vec<u32>),           // seats, ascending
    Draw(DrawReason),
    Ranks(Vec<u32>),             // the rank of each seat, in seat order, 1 = first
    Score(i32),                  // the shared score, every seat ranked 1
}
enum DrawReason { Clause, FlowFinished, MoveLimit }

struct Piece {
    comp: u32,
    removed: bool,
    fields: Vec<Value>,          // every field, in ComponentDecl.fields order
    stores: Vec<u32>,            // the store count of each field, in the same order
    reveal: Vec<u32>,            // the reveal set, seats ascending
    epoch: u32,                  // handle epoch, section 11.3
}

enum Zone {
    Stack(Vec<u32>),             // piece ids, bottom first
    Set(Vec<u32>),               // piece ids, arrival order
    Slots(Vec<Option<u32>>),     // exactly N entries, slot 0 first
    Spatial(Vec<Cell>),          // every cell, canonical order, then the corners and the sides of a hex zone
}
struct Cell { pieces: Vec<u32>, fields: Vec<Value>, stores: Vec<u32> }   // pieces bottom first, fields and their store counts in cell_fields order
```

The flow cursor is a stack of frames, one per running flow node. [Section 7](#7-flow) defines each stage.

```rust
enum FlowFrame {
    Root { next: u32 },
    Phase { node: String, stage: PhaseStage, next: u32 },
    Rounds { node: String, n: i32, i: i32, stage: LoopStage, next: u32 },
    Repeat { node: String, n: i32, i: i32, stage: LoopStage, next: u32 },
    RepeatUntil { node: String, stage: UntilStage, next: u32 },
    Turns { node: String, stage: TurnsStage, seat: u32, idle: u32, positions: u32, turn: Option<Turn> },
    Do { node: String, stage: DoStage },
    Simultaneous { node: String, stage: SimStage, participants: Vec<u32>, elems: Vec<Vec<Value>>,
                   subs: Vec<Option<Submission>>, replacements: Vec<u32>, counters: Vec<u32>, i: u32, j: u32 },
    Single { node: String, stage: TurnsStage, seat: u32, turn: Option<Turn> },   // turn E:
}
enum PhaseStage { Start, Body, End }
enum LoopStage { Start, Next, Body }
enum UntilStage { Check, Body }
enum DoStage { Start, After }
enum TurnsStage { Start, Position, Started, Choose, Await { seq: u32 }, Body { action: u32 }, Done, End, Ended }
struct Turn { limit: Option<i32>, done: i32, end_turn: bool, moved: bool }
enum SimStage { Start, Collect { seq: u32 }, Resolve, Body, Done }
struct Submission { orders: Vec<Order> }
struct Order { action: u32, args: Vec<Value> }
```

A new flow frame starts with stage `Start` (or `Check` for `RepeatUntil`), every number at 0, every list empty, and `turn` absent.

In a `Simultaneous` frame, `counters` holds the last accepted submit counter of each participant, 0 before the first ([SPEC.md section 12.2](SPEC.md#122-decision-points)). In a `per` node, `elems` holds the element list of each participant ([SPEC.md section 12.6](SPEC.md#126-simultaneous-resolution)). Without `per`, it is empty, and each submission holds exactly one order. `i` is the index of the sheet that resolves, and `j` the index of the order within it.

The statement machine holds the running blocks, the trigger queue, and the waiting ask. Together they are the continuation of [SPEC.md section 12.5](SPEC.md#125-ask-suspension-and-resumption).

```rust
struct Exec { frames: Vec<Frame>, queue: Vec<Queued>, waiting: Option<Waiting> }

struct Frame {
    block: String,               // Block id
    next: u32,                   // index of the next statement
    locals: Vec<Local>,          // sorted by binder id, bytewise
    current: Option<u32>,
    trigger: Option<u32>,        // trigger index, only on the frame of a trigger body
    each: Option<Each>,          // only on the body frame of a running ForEach
}
struct Local { binder: String, value: Value }
struct Each { stmt: String, remaining: Vec<Value> }   // stmt = ForEach id

struct Queued { trigger: u32, bindings: Vec<Local>, current: Option<u32> }

struct Waiting { ask: String, seq: u32, each: bool, asks: Vec<Pending> }
struct Pending { player: u32, options: Vec<Value>, count: Count, answer: Option<Value>, auto: bool }
enum Count { One, Sizes { lo: u32, hi: u32 }, Order }
```

A plain `ask` waits with one `Pending` and `each = false`. An `ask each` has one `Pending` for each player of `S`, in the order of `S` ([SPEC.md section 7.2](SPEC.md#72-asks-to-several-players)). `answer` holds the answer of that player once it is given, and `auto` is true for an automatic answer.

The continuation JSON of [ir-schema.md section 14.3](ir-schema.md#143-continuation-frames) is a view of `Exec` for logs and traces. The state record above is the form that engines store and hash.

### 2.3 Piece ids

Piece ids count from 0 in the order of creation. `put` creates pieces ([section 5.3](#53-statements)). Ids are never reused. A removed piece keeps its record with `removed = true`, its fields, their store counts, and its epoch, and leaves its container. Its reveal set is cleared.

The piece limit of [SPEC.md section 18](SPEC.md#18-limits) counts created pieces, removed ones included. So creating the piece with id 10,000 is a rule fault.

### 2.4 Values derived from the state

These values are functions of the state. They are not stored.

- **The container of a piece** is the zone instance that lists its id, together with the cell for a spatial zone. Engines may keep an index from id to container. The index is not part of the state.
- **`current`** is `current_of(state)`: the `current` of the top frame of `exec` when a frame exists. Otherwise it is the seat of the running turn when the top cursor frame is a `Turns` or `Single` frame with a turn. Otherwise it is absent.
- **`round_number`** is `i` of the innermost `Rounds` frame on the cursor. With no such frame it is 0 ([SPEC.md section 6.4](SPEC.md#64-built-in-names)).
- **The decision** is `decision(state)` ([section 8.1](#81-the-current-decision)).
- **The seed hash** is the SHA-256 of `rng.key`.
- **The seat sets** are `seat_sets`: for each `shown to` declaration, the evaluated set `S` of each owner seat, or one set when the declaration has no owner and `S` does not read `owner`. They depend only on `player_count` and `options`, so they never change during the match. `init` evaluates them ([section 9.3](#93-init)), and an engine keeps them beside the state.

### 2.5 Data outside the state

These belong to one call of `init` or `apply` and are not part of the state:

- the step counter,
- the output records ([section 11.5](#115-records-and-projected-events)),
- the diagnostics, such as clamp records ([section 4.6](#46-stores-and-clamping)) and candidate faults ([section 8.2](#82-domains-and-the-canonical-search)),
- the flag `resumed`, which is true during an `apply` of the answer that closes an ask ([section 7.2](#72-advance)).

The handle key belongs to the match host and never enters the state ([contracts.md section 1](../takuza/contracts.md#1-the-engine-library)).

## 3. Canonical bytes and the state hash

### 3.1 Encoding rules

The canonical bytes of a state are the 4 ASCII bytes `KMJS` followed by the encoding of the `State` record. Every type in [section 2](#2-state) encodes by these rules.

| Type | Encoding |
| --- | --- |
| `u8` | 1 byte. |
| `u32`, `i32` | 4 bytes, big-endian. `i32` is two's complement. |
| `u64` | 8 bytes, big-endian. |
| `bool` | 1 byte, `0x00` for false, `0x01` for true. |
| `[u8; 32]` | The 32 bytes as they are. |
| `String` | The byte length as `u32`, then the UTF-8 bytes. |
| `Vec<T>` | The element count as `u32`, then each element. |
| `Option<T>` | `0x00` for absent. `0x01` followed by the value when present. |
| A struct | Each field in declaration order, with nothing between fields. |
| An enum | The variant index as `u8`, counted from 0 in declaration order, then the variant's fields in order. |

`Value` is an enum, so its variant index is its tag.

| Tag | Variant | Tag | Variant |
| --- | --- | --- | --- |
| `0x00` | `None` | `0x07` | `Zone` |
| `0x01` | `Bool` | `0x08` | `Bottom` |
| `0x02` | `Int` | `0x09` | `List` |
| `0x03` | `Enum` | `0x0a` | `Set` |
| `0x04` | `Player` | `0x0b` | `Map` |
| `0x05` | `Piece` | `0x0c` | `Phase` |
| `0x06` | `Cell` | `0x0d` | `Action` |

The list `[3, players[1]]` encodes as `09 00000002 02 00000003 04 00000001`.

Every list in the state has one defined order, given with its field in [section 2.2](#22-the-state-record). Engines must not use hash-ordered maps for any of them ([tech-stack.md](../../docs/decisions/tech-stack.md)).

### 3.2 State hash

The state hash is the SHA-256 of the canonical bytes, written as 64 lowercase hex digits. The bytes start with the format version, so a change of format changes every hash.

The state holds the random stream key, so the hash depends on the seed. [SPEC.md section 12.1](SPEC.md#121-state) forbids sending a state hash to a client before the match ends.

### 3.3 Test vector

The initial state of `tic_tac_toe.kmj` for 2 players, with the IR ids of [ir-schema.md section 1.3](ir-schema.md#13-skeleton) and the seed `00 01 02 ... 1f`, is this record:

- `format` 1, `player_count` 2, no options, `Running`, the key, position 0,
- `last_seq` 1, `move_count` 0, `turn_number` 1, `flow_done` false, no pieces,
- one zone, `Spatial` with 9 empty cells without fields or store counts, no variables and no variable store counts,
- cursor `[Root { next: 1 }, Turns { node: "f1", stage: Await { seq: 1 }, seat: 0, idle: 0, positions: 0, turn: Some(Turn { limit: Some(1), done: 0, end_turn: false, moved: false }) }]`,
- an empty `exec`.

Its canonical bytes are 253 bytes long, and its state hash is:

```
5206723f8afb91315ced0fcf4d0dfe91eeaaa8cff4f08cadd42734e2696de9bb
```

The bytes come from a Python encoder that follows [section 3.1](#31-encoding-rules) field by field. After the key, they read `0000000000000000` (position), `00000001` (`last_seq`), `00000000`, `00000001`, `00`, `00000000` (no pieces), `00000001 03 00000009` and nine empty cells of 12 zero bytes each, `00000000` (no variables), `00000000` (no variable store counts), then the cursor `00000002 00 00000001 05 00000002 6631 04 00000001 00000000 00000000 00000000 01 01 00000001 00000000 00 00`, then `00000000 00000000 00` for `exec`.

`init` charged 19 steps for it ([section 4.2](#42-steps)). Three steps evaluate `players[0]`, one evaluates `actions: 1`, and fifteen run the search for the first legal move of `place`: the `Filter` node, the `ZoneRef` and `Elements` nodes with 9 produced cells, one tested element, and the `Member` and `Local` nodes of `.empty`.

## 4. Expression evaluation

### 4.1 The evaluator

`eval(expr, env)` evaluates one expression node and returns a `Value`. Expressions never change the state.

The environment has three parts:

- the lambda bindings, a stack of binder id and value pairs that lambdas and function calls push,
- the frames of `exec`, whose locals hold the bindings of statements,
- the current player.

A `Local` node looks up its binder id in the lambda bindings from the innermost outward, then in the frames of `exec` from the top down. The checker guarantees that the binding exists. Because Komaji has no recursion, the first match is the right one.

Children evaluate in the order of their fields in [ir-schema.md section 8](ir-schema.md#8-expressions), left to right, unless the table in [section 4.3](#43-expression-nodes) says otherwise.

### 4.2 Steps

Each call of `init` and `apply` has one step counter that starts at 0. It is one resolution of [SPEC.md section 12.8](SPEC.md#128-step-limit). In `apply`, the resolution starts when the move is accepted. The check of the move comes before that, on counters of its own ([section 8.4](#84-validating-a-move)). The counter grows in four ways.

1. **Node charge.** 1 step each time the evaluator starts an expression node, and 1 step each time the statement machine starts a statement ([section 5.2](#52-the-statement-loop)). A `Lambda` is not an expression and costs nothing itself. Its body costs its nodes each time it runs. A `Block` costs nothing.
2. **Element charge.** The nodes and statements in the tables below charge for each element they produce, test, or process. [SPEC.md section 12.8](SPEC.md#128-step-limit) counts each item of a list literal, each element that a built-in, a range, or a filter visits, and each element of a value that a store writes, nested ones included ([section 4.6](#46-stores-and-clamping)). This document counts every other operation over a collection that the engine provides in the same way.
3. **Nesting charge.** The deep count of a value is 0 for a scalar, and for a list, set, or map the number of its elements plus the deep count of each element. A node or statement that builds a list, set, or map charges the deep count of each value that it puts into it and did not build itself: an item of a list literal, an element of a source collection or of an argument, the value of `MapFill`, or the result of a lambda. It charges each value just before it puts the value in. So a result of scalars costs nothing more, and `values(a, i => b)` charges the deep count of `b` for each element of `a`.
4. **Search charge.** The search for a legal move charges as [section 8.2](#82-domains-and-the-canonical-search) defines. The check of a move charges in the same way on a counter of its own ([section 8.4](#84-validating-a-move)).

The nesting charge and the store charge of [section 4.6](#46-stores-and-clamping) pay for different work. The nesting charge pays once for each value that a new collection takes in, so every list, set, or map that a local, an ask, or a flow frame holds was paid for when it was built. A store writes one more copy into the state and charges its deep count again, because one built value can be stored in many places. Binding a local is not a store and charges nothing more.

After every charge, if the counter exceeds the limit (the header's `max_steps`, or 100,000), the call raises the fault `StepLimit`. The engine adds an element charge before it builds the collection, so a huge range faults before it is built. A statement adds its element charge one element at a time, before the work on each element ([section 5.3](#53-statements)).

Element charges of expression nodes:

| Node | Extra steps |
| --- | --- |
| `ListLit` | The number of items. |
| `Range` | The number of integers in the result. |
| `Elements` | The number of elements in the result. |
| `Filter` | The number of source elements tested. |
| `ToSet` | The number of source elements. |
| `MapFill` | The number of keys. |
| `Member` `pieces`, `cells` | The number of elements in the result. |
| `Bin` `==`, `!=` on lists | The number of element pairs compared ([section 4.3](#43-expression-nodes)). |
| `Bin` `in`, `not_in` | The number of elements compared ([section 4.3](#43-expression-nodes)), plus the element pairs of each comparison of two lists. |
| `BCall` | The visits in [section 4.4](#44-built-in-functions). |

Element charges of statements are in [section 5.3](#53-statements). Raising an event and testing trigger patterns cost nothing. The nodes of a trigger's `when` condition cost their node charges.

### 4.3 Expression nodes

| Node | Evaluation |
| --- | --- |
| `IntLit`, `BoolLit`, `NoneLit` | The literal. |
| `ListLit` | Each item in order. The result is a `List`, or a `Set` built by adding each item in order when the node type is a set. |
| `Local` | The bound value ([section 4.1](#41-the-evaluator)). |
| `Name` | `players`: `List` of `Player(0)` to `Player(n - 1)`. `player_count`: `Int`. `owner`: the owner seat that `init` binds while it evaluates a seat set. `current`: `current_of(state)`, and the fault `NoCurrent` when it is absent, which a checked document never reaches. `turn_number`, `round_number`, `flow_done`: the values of [section 2.4](#24-values-derived-from-the-state). |
| `ZoneRef` | `Zone` of the global instance. |
| `VarRef` | The value of the global variable slot. |
| `OptionRef` | The value of the option in `options`. |
| `PlayerZone`, `PlayerVar` | Evaluate `player`. With `opt` and a `None` player, the result is `None`. Otherwise the zone instance or the variable slot of that seat. |
| `PlayerOption` | Evaluate `player`. With `opt` and a `None` player, the result is `None`. Otherwise the entry of that seat in the `Map` of the option in `options`. |
| `EnumRef` | `Enum` of the member. |
| `EnumAll` | `List` of every member in order. |
| `PhaseRef` | `Phase` of the name. |
| `ActionRef` | `Action` of the action index. |
| `Field` | Evaluate `obj`. With `opt` and `None`, the result is `None`. On a piece, the field value. On a cell, the cell field value. On an enum member, the member's data value ([section 9.4](#94-enum-data)). |
| `Member` | See the member table below. |
| `Index` | Evaluate `obj`, then `args` in order. See the index table below. |
| `Bin` `and` | Evaluate `l`. If it is false, the result is false and `r` is not evaluated. Otherwise the result is `r`. |
| `Bin` `or` | Evaluate `l`. If it is true, the result is true and `r` is not evaluated. Otherwise the result is `r`. |
| `Bin` `==`, `!=` | Evaluate `l`, then `r`. Equality of [section 2.1](#21-values). The operands are scalars, `None`, or lists ([SPEC.md section 6.1](SPEC.md#61-precedence)). Two lists of different lengths are unequal with no element charge. Otherwise the elements are compared in order, and the comparison stops at the first unequal pair. Each pair compared is one element charge, and a pair of lists inside charges its own pairs too. |
| `Bin` `<`, `<=`, `>`, `>=` | Integer comparison. |
| `Bin` `in`, `not_in` | Evaluate `l`, then `r`. Compare `l` with each element of `r` in collection order and stop at the first equal one. The number of comparisons is the element charge. |
| `Bin` `+`, `-`, `*`, `//`, `%` | Checked `i32` arithmetic ([section 4.5](#45-integers)). |
| `Not` | Boolean negation. |
| `Neg` | Checked negation. |
| `Is` | True when the value is a piece of the component. `None` gives false. |
| `Range` | Evaluate `lo`, then `hi`. The `List` of integers from `lo` to `hi` ascending, empty when `hi < lo`. |
| `Cond` | Evaluate `cond`, then only the chosen branch. |
| `Filter` | Evaluate `src`. For each element in order, charge 1, bind the lambda parameter to it, and evaluate the body. The result is the `List` of the elements whose body gave true. |
| `Elements` | A container zone gives its pieces in zone order: a stack bottom first, a set in arrival order, slots in slot order without empty slots. A spatial zone gives its cells in canonical order, without the corners and sides of a hex zone. A cell gives its pieces bottom first. The result is a `List`. |
| `ToSet` | A `Set` built by adding each element in order. Duplicates after the first are dropped. |
| `MapFill` | Evaluate `value` once. A `Map` with that value at every key. |
| `Call` | Evaluate the arguments in order. Push one lambda binding per parameter. For each `Let` of `lets`, when present, in order, evaluate its value and push one lambda binding for its binder. A `Let` here is not a statement and has no statement charge. Evaluate the body, and pop every binding the call pushed. The current player stays the same. |
| `BCall` | [Section 4.4](#44-built-in-functions). |

Members:

| Object | Member | Result |
| --- | --- | --- |
| piece | `location` | `Zone` of its container. The fault `Removed` for a removed piece ([SPEC.md section 7](SPEC.md#7-effects)). |
| piece | `position` | `Cell` when its container is a cell, otherwise `None`. The fault `Removed` for a removed piece. |
| cell | `pieces` | `List` of its pieces, bottom first. |
| cell | `count`, `empty`, `top` | The piece count, whether it is 0, and the top piece or `None`. |
| cell | `location` | `Zone` of its zone instance. |
| cell | `x`, `y`, `q`, `r`, `node` | The coordinates of [section 1.4](#14-seats-zone-instances-and-cells). `node` is an `Enum`. |
| zone | `count`, `empty` | The number of pieces, on all cells for a spatial zone, and whether it is 0. |
| zone | `pieces` | `List` of all pieces in zone order. For a spatial zone, the pieces of each cell in cell order. |
| zone | `cells` | `List` of all cells in canonical order. On a hex zone, the hex cells only. |
| zone | `corners`, `sides` | `List` of the corner cells or the side cells, by ascending index. |
| zone | `top` | The top piece of a stack, or `None`. |
| list, set, map | `count` | The number of elements. A map has one per key. |
| player | `seat` | `Int` of the seat. |

Index modes:

| Mode | Result | Fault |
| --- | --- | --- |
| `list` | The element at position `i`. | `Index` when `i < 0` or `i >= count`. |
| `map` | The value at the key. | `Index` when the key type is a range and the key is outside it. |
| `slot` | The piece in slot `i`, or `None`. | `Index` when `i < 0` or `i >= N`. |
| `grid` | The cell at `(x, y)`. | `Index` outside the grid. |
| `hex` | The cell at `(q, r)`. | `Index` outside the zone. |
| `graph` | The cell of the member. | |

### 4.4 Built-in functions

The collection argument of a built-in is evaluated first, in the enclosing scope. A lambda argument runs once per visited element, with its parameter bound to the element. Other arguments are evaluated in order before any element is visited. `default` of `max_of` and `min_of` is evaluated once, after the arguments and before any element is visited, also when the collection is not empty ([SPEC.md section 6.3](SPEC.md#63-implicit-subject), rule 6).

| Function | Result | Visits |
| --- | --- | --- |
| `count(S)`, `any(S)` | The count, or whether it is above 0. | 0 |
| `count(S, P)` | The number of elements for which `P` is true. | `S.count` |
| `any(S, P)` | Stops at the first element for which `P` is true. | Elements up to and including that one, or `S.count` |
| `all(S, P)` | Stops at the first element for which `P` is false. True for an empty `S`. | Elements up to and including that one, or `S.count` |
| `sum(S, f)` | Checked sum in order, starting at 0. Any overflow of a partial sum is the fault `Overflow`. | `S.count` |
| `max_of(S, f)`, `min_of(S, f)` | The largest or smallest `f`. Empty `S`: `default`, or the fault `Empty` without one. | `S.count` |
| `max_by(S, f1, ...)`, `min_by(S, f1, ...)` | The first element with the largest or smallest keys, compared by the first key, then each next key on a tie. Each visit evaluates every key in order. Empty `S`: the fault `Empty`. | `S.count` |
| `first(S)`, `last(S)` | The first or last element. Empty `S`: the fault `Empty`. | 0 |
| `sort_by(S, f1, ...)` | Evaluates every key once per element in order, then sorts stably by ascending keys, compared as for `max_by`. Comparisons cost nothing. | `S.count` |
| `values(S, f)` | The `List` of `f` for each element, in order. | `S.count` |
| `distinct(S)` | A `Set` built by adding each element in order, as `ToSet` does. | `S.count`, as `ToSet` charges, so an engine that hashes and one that scans agree |
| `concat(a, b, ...)` | The `List` of the elements of each argument in turn. The arguments are evaluated in order. | The sum of the element counts of the arguments |
| `reduce(S, init, f)` | Evaluates `S`, then `init`. Binds the accumulator to `init`. For each element in order, pushes the element binding and the accumulator binding, evaluates `f`, pops both, and binds the accumulator to the result. The result is the last accumulator. | `S.count` |
| `subsets(S, a..b)` | Every sub-list with a size from `max(a, 0)` to `min(b, S.count)`. By ascending size, then by the positions in `S` in lexicographic order. The second argument is a `Range` node. The engine evaluates its bounds and charges the node, but builds no list. | The sum of the sizes of the produced sub-lists |
| `bags(S, a..b)` | Drops repeated elements of `S`, keeping the first of each. Then every multiset with a size from `max(a, 0)` to `b`, each a list in the order of `S`, by ascending size, then by the positions in `S` in lexicographic order. The second argument is a `Range` node, as for `subsets`. | `S.count` plus the sum of the sizes of the produced lists |
| `min(a, b)`, `max(a, b)` | Integer minimum and maximum. | 0 |
| `abs(a)` | Checked absolute value. `abs` of `-2147483648` is the fault `Overflow`. | 0 |
| `can_act(A, p)` | Runs `search` of [section 8.2](#82-domains-and-the-canonical-search) for action `A` with `p` as the current player, and is true when it finds a legal move. Candidate faults remove candidates as in that section. | The steps that the search charges |
| `others(p)` | Seats `p + 1` to `n - 1`, then `0` to `p - 1`. | `n - 1` |
| `left_of(p)`, `right_of(p)` | Seat `(p + 1) mod n` and seat `(p + n - 1) mod n`. | 0 |
| `adjacent(c)`, `adjacent(c, E)` | The adjacency list of `c`, or of `c` in edge set `E` ([section 1.4](#14-seats-zone-instances-and-cells)). | The number of cells returned |
| `corners(x)`, `sides(x)` | The lists of [section 1.4](#14-seats-zone-instances-and-cells). | The number of cells returned |
| `lines(z, n)` | See below. | `n` times the number of lines |
| `groups(S)` | See below. | `S.count` plus the sum of the adjacency list sizes of the cells of `S` |
| `connected(a, b, S)` | Whether `a` and `b` are in one group of `groups(S)`. The fault `CellArgs` when `a` or `b` is not in `S`. | As `groups(S)` |
| `group_of(c, S)` | See below. | `S.count` plus the sum of the adjacency list sizes of the cells of the result |
| `neighbors(S)` | Drops duplicate cells of `S`. Every cell that is adjacent to a cell of `S` and not in `S`, by ascending index. Cells of more than one zone instance are the fault `CellArgs`. | `S.count` plus the sum of the adjacency list sizes of the cells of `S` |
| `between(a, b)` | See below. | The number of cells returned |
| `distance(a, b)` | Grid: `abs(dx) + abs(dy)`. Hex: `(abs(dq) + abs(dr) + abs(dq + dr)) / 2`. Graph: see below. The fault `CellArgs` when the cells are in different zone instances. | 0 on a grid or hex zone. On a graph, the sum of the adjacency list sizes of the cells that the search takes from its queue |
| `longest_trail(S, P)` | See below. | One per cell that the search adds to a trail, plus the size of each adjacency list that it reads |
| `bottom(z)` | `Bottom` of the zone instance. | 0 |

`lines(z, n)` lists lines by start cell in canonical order. For each start cell, it tries the directions in this order and emits the line when all `n` cells exist. Grid directions as `(dx, dy)`: `(1, 0)`, `(0, 1)`, `(1, 1)`, `(-1, 1)`. Hex directions as `(dq, dr)`: `(1, 0)`, `(0, 1)`, `(-1, 1)`. Each line lists its cells from the start cell along the direction. Each direction moves forward in canonical order, so every line appears once. `n < 1` gives an empty list. [SPEC.md section 6.5](SPEC.md#65-built-in-functions) gives no order, so this document fixes it.

`groups(S)` drops duplicate cells, then splits the cells into groups that are connected through adjacent cells of `S`. Each group lists its cells by ascending index. Groups are ordered by the index of their first cell. Cells of more than one zone instance are the fault `CellArgs`.

`group_of(c, S)` is the group of `groups(S)` that holds `c`, with its cells by ascending index. The engine may find it from `c` alone, so it visits only that group. The fault `CellArgs` when `c` is not in `S`, or when the cells are of more than one zone instance.

`between(a, b)` takes the steps `d = b - a`, as `(dx, dy)` on a grid or `(dq, dr)` on a hex zone. On a grid, `a` and `b` share a line when `dx == 0`, `dy == 0`, or `abs(dx) == abs(dy)`. On a hex zone, they share an axis when `dq == 0`, `dr == 0`, or `dq == -dr`. Then the result is the cells `a + k * (sgn(dx), sgn(dy))`, or the same with `dq` and `dr`, for `k` from 1 to `n - 1`, where `n` is the larger of the absolute steps. Otherwise, and when `a == b`, the result is empty. Cells of different zone instances are the fault `CellArgs`. A graph zone is `E0201`, so no rule reaches one.

`distance(a, b)` on a graph zone, and between two corners or two sides, runs a breadth-first search from `a`. It takes cells from a first-in, first-out queue, and adds each cell of the adjacency list that it has not seen. The result is the number of edges from `a` to `b` on the path it finds, which is a shortest path. When the queue empties before it reaches `b`, the result is the fault `CellArgs`.

`longest_trail(S, P)` drops duplicate cells of `S`, keeping the first, and returns 0 when `S` is empty. Otherwise it runs a depth-first search. It starts a trail at each cell of `S` in order. At each trail it reaches, it takes three steps in order. First, when the trail has two or more cells, it evaluates `P` with the last cell as the subject, because that cell would lie between the ends of any longer trail. It does so before it looks at the adjacency list, also when no cell can extend the trail, and the trail ends there when `P` is false. Second, it reads the adjacency list of the last cell and charges its size. Each read is charged, also when no cell of the list extends the trail. Third, it extends the trail by each cell of that list that is in `S` and not on the trail, in adjacency order. On sides, the search tracks the corner by which the trail entered its last side. It extends only by sides at the other end of that side, the joint. It reads the list of the sides at the joint in place of the adjacency list, and evaluates `P` on the joint instead. A trail of one side may leave by either end, so the search reads the list at each end, the corner of lower index first. The result is the largest number of cells on any trail. Cells of more than one zone instance are the fault `CellArgs`.

### 4.5 Integers

`int` is `i32` ([SPEC.md section 4.1](SPEC.md#41-primitive-types)). `+`, `-`, `*`, and unary `-` fault with `Overflow` when the exact result is outside `i32`.

`a // b` is the floor of the exact quotient, and `a % b` is `a - b * (a // b)`, which takes the sign of `b`. `b == 0` is the fault `DivZero`. `-2147483648 // -1` is the fault `Overflow`, and `-2147483648 % -1` is 0.

### 4.6 Stores and clamping

A store writes a value into a place with a declared type. These are the stores:

- a `Set` statement, into a variable slot, a variable field of a piece, a cell field, or a map entry,
- a variable initializer,
- the field values and defaults of `put`,
- a cell field initializer.

Every store passes the value through `coerce` with the declared type of the place. `coerce` charges 1 for each element of each list, set, and map that it walks, before it walks them. So a store charges the deep count of the value it writes ([section 4.2](#42-steps)), and a scalar costs nothing more.

Each variable slot, piece field, and cell field has a store count. It is 0 when the place is created, by `init` for a slot or a cell field and by `put` for a piece field. Each `Set` statement adds 1 to the count of the place it writes, also when the value does not change. A store into a map entry adds 1 to the count of the slot or field that holds the map. Initializers, defaults, and the field values of `put` set no count. The count decides the token of a piece in the place ([section 11.4](#114-project)).

```rust
fn coerce(t: &Type, v: Value, node: &str, cx: &mut Cx) -> Result<Value, Fault> {
    Ok(match (t, v) {
        (Type::Range(a, b), Value::Int(x)) => {
            let y = x.clamp(*a, *b);
            if y != x { cx.diagnostics.push(Clamp { node: node.into(), value: x, stored: y }) }
            Value::Int(y)
        }
        (Type::Strict(a, b), Value::Int(x)) => {
            if x < *a || x > *b { return fault(Strict) }
            Value::Int(x)
        }
        (Type::Opt(u), Value::None) => Value::None,
        (Type::Opt(u), v) => coerce(u, v, node, cx)?,
        (Type::List(u), Value::List(xs)) => { cx.charge(xs.len())?; Value::List(xs.into_iter().map(|x| coerce(u, x, node, cx)).collect::<Result<_, _>>()?) }
        (Type::Set(u), Value::Set(xs)) => { cx.charge(xs.len())?; set_from(xs.into_iter().map(|x| coerce(u, x, node, cx)).collect::<Result<_, _>>()?) }
        (Type::Map(_, u), Value::Map(xs)) => { cx.charge(xs.len())?; Value::Map(xs.into_iter().map(|x| coerce(u, x, node, cx)).collect::<Result<_, _>>()?) }
        (_, v) => v,
    })
}
```

`set_from` adds the elements in order and drops duplicates, because two elements can clamp to the same value. `node` is the id of the store node: the `Set` or `Put` statement, the `VarDecl`, or the `ZoneDecl`. The diagnostics are an output of the call ([section 2.5](#25-data-outside-the-state)). They do not change the state or its hash.

`set x += e` and `set x -= e` compute the new value with checked `i32` arithmetic first, then clamp. So `coins: 0..99` at 97 with `+= 5` computes 102 and stores 99. An `i32` overflow in that computation is still the fault `Overflow`.

Binding a local, passing an argument, returning a function result, and binding a lambda parameter are not stores, so they never clamp. The checker requires their values to have the declared type already ([CHECKER.md section 4.9](CHECKER.md#49-range-entry)).

A store into a range type never faults for being out of range. A store into a strict range faults with `Strict` instead, and stores nothing ([SPEC.md section 4.1](SPEC.md#41-primitive-types)).

### 4.7 Rule faults

A rule fault has a kind. These are all the kinds.

| Kind | Condition |
| --- | --- |
| `Overflow` | An `i32` result is out of range ([section 4.5](#45-integers)), in arithmetic, `abs`, `sum`, a `rolled` total, a `turn_number` or round counter. |
| `DivZero` | `//` or `%` by zero. |
| `Index` | A list index, slot number, grid or hex coordinate, or range-typed map key outside its collection. |
| `Empty` | `first`, `last`, `max_by`, `min_by` of an empty collection, or `max_of`, `min_of` of one without `default`. |
| `CellArgs` | `connected` with `a` or `b` outside `S`, `group_of` with `c` outside `S`, `distance` on a graph without a path, and `distance`, `groups`, `group_of`, `neighbors`, `between`, or `longest_trail` across zone instances. |
| `SlotsFull` | A piece enters a `slots` zone with no empty slot. |
| `Strict` | A store puts a value outside a `strict` range ([section 4.6](#46-stores-and-clamping)). |
| `NoAnswer` | An ask has no valid answer ([section 5.5](#55-asks)). |
| `RandomCount` | `random N from S` with `N > S.count`, or `N < 0` ([SPEC.md section 7](SPEC.md#7-effects)). |
| `StepLimit` | The step counter exceeds the limit. |
| `PieceLimit` | A `put` would create the piece with id 10,000 ([SPEC.md section 18](SPEC.md#18-limits)). |
| `Removed` | A removed piece is moved, revealed, removed again, written, or asked for its `location` or `position` ([SPEC.md section 7](SPEC.md#7-effects)). Other uses do not fault ([Q32](#142-settled-by-the-second-answers)). |
| `SetupAsk` | An ask is reached during `init`. A checked document never reaches it (`E0402`). |
| `Shuffle` | `shuffle` of a spatial zone. A checked document never reaches it (`E0201`). |
| `StreamEnd` | The random stream passes block 2³² − 1 ([section 10.1](#101-the-stream)). |
| `NoCurrent` | `current` is read where none exists. A checked document never reaches it. |

`roll` with fewer than 1 side cannot pass the checker. An engine treats it as `Overflow` if it meets one.

## 5. Statement execution

### 5.1 Frames

The statement machine runs blocks on the frame stack `exec.frames`. Each frame runs one `Block`. `next` is the index of the next statement. `locals` holds the bindings made in that block. `current` is the current player of that block.

A statement binds names in the frame where it runs:

- `Let`, `Roll`, `Random`, and `Ask` bind their binder in the top frame,
- `ForEach` binds its binder in the frame of its body,
- an action's parameters and a procedure's parameters are bound in the frame of the body,
- a trigger's pattern binders are bound in the frame of the trigger body.

A new frame for a nested block (`If`, `Match`, or `ForEach` body, procedure body) copies `current` from the frame below it and has no `trigger`.

A frame with `trigger` set is the frame of a trigger body run from the queue. A trigger is running while such a frame is on the stack.

### 5.2 The statement loop

```rust
fn run_exec(s: &mut State, cx: &mut Cx) -> Result<(), Fault> {
    loop {
        let trigger_running = s.exec.frames.iter().any(|f| f.trigger.is_some());
        if !trigger_running && !s.exec.queue.is_empty() {
            let q = s.exec.queue.remove(0);
            s.exec.frames.push(Frame {
                block: trigger_body(q.trigger), next: 0, locals: q.bindings,
                current: q.current, trigger: Some(q.trigger), each: None,
            });
            continue;
        }
        let Some(top) = s.exec.frames.last_mut() else { return Ok(()) };
        if (top.next as usize) < stmts(&top.block).len() {
            let stmt = stmts(&top.block)[top.next as usize];
            top.next += 1;
            cx.charge(1)?;
            exec_stmt(s, cx, stmt)?;          // may push a frame or set exec.waiting
            if s.exec.waiting.is_some() { return Ok(()) }
        } else if let Some(each) = top.each.as_mut().filter(|e| !e.remaining.is_empty()) {
            let v = each.remaining.remove(0);
            top.next = 0;
            top.locals = vec![Local { binder: for_binder(&each.stmt), value: v }];
        } else {
            s.exec.frames.pop();
        }
    }
}
```

The first branch is the drain rule of [section 6.2](#62-drain-points). The loop returns when the frames and the queue are empty, or when a statement suspends at an ask.

A compound statement (`If`, `ForEach`, `Match`, `CallProc`) completes when the frame it pushed is popped. Nothing else happens at that moment, because the queue was already checked before each statement inside it.

### 5.3 Statements

Each statement costs its node charge of 1 when it starts, plus the expression charges of what it evaluates, plus the element charge given here. A statement adds its element charge one element at a time. It charges for an element just before it works on that element, so a fault in the middle of a statement leaves charged the elements before it and the element that faulted, and no later one. `Shuffle` and `Random` charge their count at once, before they start.

**`Let`.** Evaluate `value`. Bind it.

**`Set`.** Evaluate the target as a place, then `value`. A place is a global variable slot (`VarRef`), a per-player slot (`PlayerVar`, evaluating `player`), a piece field or cell field (`Field`, evaluating `obj`), or a map entry (`Index` with mode `map`, evaluating `obj` as a place and then the key). Then apply `op` ([ir-schema.md section 7.1](ir-schema.md#71-set-operators)).

| `op` | Effect | Element charge, besides `coerce` |
| --- | --- | --- |
| `assign` | Store the value. | 0 |
| `add`, `sub` | Store `old + v` or `old - v`, computed with checked arithmetic. | 0 |
| `insert` | Add the element at the end if the set does not hold it. | 0 |
| `insert_all` | `insert` each element in order. | Elements of the value |
| `delete` | Remove the element if the set holds it. Missing elements are no error. | 0 |
| `delete_all` | `delete` each element in order. | Elements of the value |
| `append` | Add the element at the end of the list. | 0 |
| `append_all` | `append` each element in order. | Elements of the value |

The new value of `assign`, `add`, and `sub` goes through `coerce` ([section 4.6](#46-stores-and-clamping)), and the store count of the place grows by 1. For `insert`, `append`, and each element of `insert_all` and `append_all`, only the element goes through `coerce`, with the element type, and the elements already in the place are not walked again. `coerce` charges the elements that it walks, so `set grid = c` charges every element of `c`, nested ones included. Writing a field of a removed piece is the fault `Removed`.

**`Move`.** Evaluate `item`, then `to`. If `item` is a piece, move it. If it is a collection, move each piece in collection order. Each piece is one `relocate` ([section 5.4](#54-moving-a-piece)). Element charge: 1 for each piece, before its `relocate`.

**`Put`.** Evaluate `n`, then each given field value in `Put.fields` order, then the default of each other field in `ComponentDecl.fields` order, then `to`. Each value goes through `coerce` with the field type. Then create `max(n, 0)` pieces, one at a time, each with its own copy of the field values. Creating the piece with id 10,000 is the fault `PieceLimit`. Each new piece takes the next id, `removed = false`, the field values, a store count of 0 for each field, an empty reveal set, and epoch 0. It enters the destination as in [section 5.4](#54-moving-a-piece), without a leave. Then `emit(Enter { created: true, .. })` and `raise(enter(piece, zone))`. Element charge: for each piece, before the engine creates it, 1 plus the deep count of its field values.

**`Draw`.** Evaluate `n`, then `from`, then `to`.

```rust
for _ in 0..max(n, 0) {
    if zone_is_empty(z) {
        if let Some(r) = refill_zone(z) {             // the same player's zone when both are per-player
            if !zone_is_empty(r) {
                for p in zone_pieces(r) {             // a snapshot, in zone order
                    cx.charge(1)?;
                    relocate(s, cx, p, Dest::Zone(z))?;   // pushes onto the top of z
                }
                shuffle_zone(s, cx, z)?;              // charges its own count
            }
        }
        if zone_is_empty(z) { break }
    }
    cx.charge(1)?;
    relocate(s, cx, stack_top(z), d)?;
}
```

When the refill zone is empty too, the draw stops without a shuffle. It takes no random word and raises no `shuffled` event ([SPEC.md section 5.3](SPEC.md#53-zones)).

**`Shuffle`.** Evaluate `zone`. Run `shuffle_zone`.

```rust
fn shuffle_zone(s: &mut State, cx: &mut Cx, z: ZoneInst) -> Result<(), Fault> {
    let entries = match zone(z) {
        Zone::Stack(v) | Zone::Set(v) => v,      // position 0 is the bottom or the first arrival
        Zone::Slots(v) => v,                     // all N entries, empty ones included (SPEC.md section 7)
        Zone::Spatial(_) => return fault(Shuffle),
    };
    cx.charge(entries.len())?;
    for i in (1..entries.len()).rev() {
        let j = uniform(s, i as u64 + 1)?;
        entries.swap(i, j as usize);
    }
    for p in pieces_of(z) { piece(p).reveal.clear(); piece(p).epoch += 1 }
    emit(Shuffled { zone: z, entries: entry_snaps(z) });   // zone order, None for an empty slot
    raise(shuffled(z), current);
    Ok(())
}
```

**`Roll`.** Evaluate `dice`. Let `k = sides`. Draw `1 + uniform(k)` for each of `max(dice, 0)` dice, in order. The total is the checked sum. When the binder type is `int`, bind the first value. Otherwise bind the `List` of values. Then `emit(Rolled { total, values })` and `raise(rolled(total))`. Element charge: 1 for each die, before it is drawn.

**`Random`.** Evaluate `n`, then `from`. Run [section 10.2](#102-uniform-shuffle-roll-and-random). When the binder type is a list, bind the `List` of chosen elements. Otherwise bind the one element. No record and no event. Element charge: `from.count`.

**`Ask`.** [Section 5.5](#55-asks).

**`Reveal`.** Evaluate `item`, then `to`. For each piece in order, and for each player in order: add the seat to the reveal set, keeping it ascending and without duplicates, then `emit(Revealed { .. })` and `raise(revealed(piece, player))`. The event is raised even when the seat was already in the set. Element charge: 1 for each piece and player pair, before the engine adds the seat.

**`Remove`.** Evaluate `item`. For each piece in order: take its snapshot, take it out of its container, clear its reveal set, set `removed = true`, then `emit(Leave { removed: true, .. })` and `raise(leave(piece, zone))`. Element charge: 1 for each piece, before the engine takes its snapshot.

**`EndTurn`.** Set `end_turn = true` on the turn of the `Turns` or `Single` frame at the top of the cursor. The checker allows `end turn` only where a turn is running (`E0305`), so that frame exists. The one exception is a trial that `can_act` runs where no turn is running ([section 8.2](#82-domains-and-the-canonical-search)). There `EndTurn` does nothing, because the engine drops the copy. In a `turn_start` trigger, the flag ends the turn before its first decision ([section 7.5](#75-turns), [SPEC.md section 7](SPEC.md#7-effects)).

**`If`.** Evaluate each branch condition in order until one is true, and push a frame for its body. If none is true and `else` exists, push a frame for it.

**`ForEach`.** Evaluate `src`. This list is the snapshot. If it is empty, the statement is done. Otherwise push a frame for the body with the first element bound and `each = Some(Each { stmt, remaining })` holding the rest.

**`Match`.** Evaluate `subject`. Push a frame for the first case whose members hold it, or for `else`.

**`CallProc`.** Evaluate the arguments in order. Push a frame for the procedure body with each parameter bound.

### 5.4 Moving a piece

`relocate` moves one existing piece. `Move`, `Draw`, and the refill in `Draw` use it.

```rust
fn relocate(s: &mut State, cx: &mut Cx, id: u32, dest: Dest) -> Result<(), Fault> {
    if piece(id).removed { return fault(Removed) }        // SPEC.md section 7
    let from = container_of(id);
    let leave_snap = snap(id, from);                      // taken before the piece leaves
    take_out(id, from);                                   // keeps the order of the others, a slot becomes empty
    let to = match dest {
        Dest::Zone(z) => match zone(z) {
            Zone::Stack(v) | Zone::Set(v) => { v.push(id); Place::zone(z) }
            Zone::Slots(v) => match v.iter().position(|e| e.is_none()) {
                Some(k) => { v[k] = Some(id); Place::zone(z) }
                None => return fault(SlotsFull),
            },
            Zone::Spatial(_) => unreachable!(),           // the checker rejects a spatial zone as a destination
        },
        Dest::Cell(z, c) => { cell(z, c).pieces.push(id); Place::cell(z, c) }
        Dest::Bottom(z) => { stack(z).insert(0, id); Place::zone(z) }
    };
    if container(to) != container(from) {
        if keeps_reveal(from.zone) && keeps_reveal(to.zone) {     // both Hidden, OwnerOnly, or ShownTo
            for v in viewers(&leave_snap) { piece(id).reveal.insert(v) }   // ascending, no duplicates
        } else {
            piece(id).reveal.clear();
        }
        piece(id).epoch += 1;
    }
    let enter_snap = snap(id, to);
    let (leave_count, enter_count) = (piece_count(from.zone), piece_count(to.zone));   // after the whole move
    emit(Leave { piece: leave_snap, removed: false, count: leave_count });
    raise(leave(id, from.zone), current);
    emit(Enter { piece: enter_snap, created: false, count: enter_count });
    raise(enter(id, to.zone), current);
    Ok(())
}
```

- The container of a piece in a container zone is the zone instance. The container of a piece in a spatial zone is its cell ([SPEC.md section 14.1](SPEC.md#141-zone-visibility)).
- `keeps_reveal(z)` holds when the visibility of `z` is `Hidden`, `OwnerOnly`, or `ShownTo`. A move between two such containers keeps the reveal set. `viewers` are the seats that saw the piece in the container it left by the rule of its zone: none for `Hidden`, the owner for `OwnerOnly`, and the seat set for `ShownTo` ([section 11.2](#112-visibility-of-a-piece)). The owner is the zone owner, or the `owner` field in a global zone. So every seat that saw the face just before the move still sees it ([SPEC.md section 14.1](SPEC.md#141-zone-visibility)). A shuffle and a move from or to any other zone clear the set.
- A move into the same container still takes the piece out and puts it back, and raises `leave` and `enter`. A stack receives it on top again, a set at the end, and `slots` in the lowest empty slot. The reveal set and the epoch stay ([SPEC.md section 7](SPEC.md#7-effects)).
- The piece reaches its destination before either event is raised. Both `when` conditions see the piece in the destination ([SPEC.md section 10.2](SPEC.md#102-patterns)).
- The `zone` parameter of `leave` and `enter` is the zone instance, also for a spatial zone.
- Both counts are taken once the piece is in its destination. So `Leave.count` is the piece count of the zone instance it left after the whole `relocate`. For a move inside one zone instance, both counts equal the count before the move.

### 5.5 Asks

```rust
fn exec_ask(s: &mut State, cx: &mut Cx, a: &Ask) -> Result<(), Fault> {
    let mut asks = vec![];
    match &a.each {
        None => asks.push(pending(cx, a)?),
        Some(e) => {
            let seats = dedupe(eval(&e.players)?);      // once, keeping the first of each, in the order of S
            cx.charge(seats.len())?;
            for p in seats {
                asks.push(with_local(&e.binder, p, || pending(cx, a))?);   // `player` is Local(e.binder)
            }
        }
    }
    if asks.iter().all(|q| q.answer.is_some()) {        // every answer automatic, or an empty S
        bind(&a.bind, result(a.each.is_some(), &asks));
        return Ok(());
    }
    let seq = new_seq(s);
    s.exec.waiting = Some(Waiting { ask: a.id.clone(), seq, each: a.each.is_some(), asks });
    Ok(())
}

fn pending(cx: &mut Cx, a: &Ask) -> Result<Pending, Fault> {
    let player = eval(&a.player)?;
    let (lo, hi) = match a.pick.count {                 // evaluated in field order
        One => (1, 1),
        Exact(n) => { let n = eval(n)?; (n, n) }
        Range(lo, hi) => (eval(lo)?, eval(hi)?),
        UpTo(n) => (0, eval(n)?),
        Order => (0, i32::MAX),                         // clipped to the option count below
    };
    let options = dedupe(eval(&a.pick.from)?);          // keep the first of equal elements (SPEC.md section 7.1)
    cx.charge(options.len())?;
    let m = options.len() as i64;
    let (lo, hi) = (max(lo as i64, 0), min(hi as i64, m));
    if lo > hi { return fault(NoAnswer) }               // for pick 1 this means m == 0
    let count = match a.pick.count { One => Count::One, Order => Count::Order, _ => Count::Sizes { lo, hi } };
    let unique = match count {
        Count::One => m == 1,
        Count::Sizes { lo, hi } => lo == hi && (lo == 0 || lo == m),
        Count::Order => m <= 1,
    };
    if unique && a.public_options {                     // false when the field is absent
        let choice = only_answer(&options, count);      // the element, [], or every option in order
        emit(Answer { player, ask: a.id.clone(), choice: choice.clone(), auto: true });
        return Ok(Pending { player, options, count, answer: Some(choice), auto: true });
    }
    Ok(Pending { player, options, count, answer: None, auto: false })
}

fn result(each: bool, asks: &[Pending]) -> Value {
    if !each { return asks[0].answer.clone().unwrap() }
    let mut entries = vec![List(vec![]); player_count()];   // [] for a player outside S
    for q in asks {
        let v = q.answer.clone().unwrap();
        entries[q.player] = if q.count == Count::One { List(vec![v]) } else { v };
    }
    Map(entries)                                            // map Player to list of T, in seat order
}
```

- The number of valid answers is `m` for `pick 1`, `m!` for `pick order`, and the sum of `C(m, k)` for `k` from `lo` to `hi` otherwise. It is exactly 1 in the cases `unique` names.
- `public_options` is the checker's proof that the option set and the count read only public data ([SPEC.md section 7.1](SPEC.md#71-ask), [ir-schema.md section 7.2](ir-schema.md#72-ask)).
- The waiting ask keeps the evaluated options, so the answer is checked against them without evaluating anything again. Nothing runs between the suspension and the answer, so the state they were computed from does not change.
- `with_local` binds the player to the binder of `P` while one `pending` runs. The binding is not stored in the frame, because no statement after the ask can name `P`.
- An `ask each` charges the evaluation of `S`, one step per player of `S`, and one `pending` per player. That is the cost of one ask for each player ([SPEC.md section 7.2](SPEC.md#72-asks-to-several-players)).
- An automatic answer emits its record at once, to the asked seat only. It needs no number.
- An ask reached during `init` is the fault `SetupAsk`. The checker rejects every such ask, also one in a trigger that `setup` starts (`E0402`).

When the last answer arrives, [section 9.2](#92-the-procedure) binds `result` to `a.bind` in the top frame, clears `waiting`, and continues the statement loop. The top frame's `next` already points past the ask.

## 6. The trigger queue

### 6.1 Raising an event

`raise(event, current)` matches the event against every trigger at once, in source order ([SPEC.md section 12.4](SPEC.md#124-resolving-a-move)).

```rust
fn raise(s: &mut State, cx: &mut Cx, ev: Event, current: Option<u32>) -> Result<(), Fault> {
    for (k, t) in triggers().enumerate() {
        if t.event != ev.name() { continue }
        let Some(bindings) = match_patterns(&t.patterns, &ev.params()) else { continue };
        if let Some(w) = &t.when {
            if !eval_with(w, &bindings, current)?.as_bool() { continue }
        }
        s.exec.queue.push(Queued { trigger: k, bindings: sorted(bindings), current });
    }
    Ok(())
}
```

Patterns match parameters in order ([ir-schema.md section 9](ir-schema.md#9-triggers-and-event-patterns)).

| Pattern | Matches |
| --- | --- |
| `PAny` | Anything. |
| `PBind` | Anything, and binds it. |
| `PZone` | A `Zone` value of the global instance of that zone. |
| `PPlayerZone` | A `Zone` value of any instance of that per-player zone, and binds `Player(owner)`. |
| `PValue` | A value equal to the `EnumRef`, `PhaseRef`, `ActionRef`, or `IntLit`. |

The `when` condition is evaluated at the raise, with the pattern bindings and the `current` of the raise. Its node charges count. A fault in it is a rule fault.

The `current` of an event is the `current` of the frame whose statement raised it. Flow events take the `current` that [section 7](#7-flow) gives them.

### 6.2 Drain points

The queue drains by one rule in the statement loop: **before every statement, and before the loop returns, if no trigger is running and the queue is not empty, the first entry starts.** An entry starts by popping it from the front of the queue and pushing a frame for the trigger body, with its bindings and its `current`. The body runs to completion, and its own events join the end of the queue. When its frame is popped, no trigger is running, so the next entry starts.

This rule gives every drain point of SPEC.md section 12.4:

- After each simple statement of an action body, a `do` block, `setup`, or a procedure called from them, at every nesting depth. Statements inside `if`, `match`, and `for each` bodies drain alike, and a compound statement adds no drain point of its own ([SPEC.md section 12.4](SPEC.md#124-resolving-a-move)).
- After each flow event. [Section 7](#7-flow) raises flow events while `exec` has no frames, so the loop drains the queue at once.
- Never inside a trigger body, nor inside a procedure that a trigger body calls. A trigger frame lies below those frames.

Triggers resolve breadth-first: each body runs to completion, then the next entry in raise order runs. A trigger body that reaches an ask suspends everything. The frames below it, its own frames, and the rest of the queue stay in `exec`.

### 6.3 Example: buying a gem

This trace follows the `trade` order of `gem_market.kmj` with 2 players. Trigger 0 is `on leave(_, market)` (`trig#0`). Trigger 1 is `set_bonus`. Trigger 2 is `on turn_end(p)` (`trig#2`). The block ids `b_play` and `b_trade` stand for the body of `play` and the `trade` case. `t24` is the body of `set_bonus` ([ir-schema.md section 13.3](ir-schema.md#133-gem-market-set-bonus-trigger)).

At the start, seat 0 has 4 coins, two rubies in `vault`, nothing in `claimed`, and the trade order `o1` in `hand`. `market` holds `m0` to `m3` in slots 0 to 3. `m1` is a ruby of cost 2. `d1` is the top of `gem_deck`. Seat 0 has a turn with `actions: 1`.

| # | What runs | Events raised and matches | Queue after |
| --- | --- | --- | --- |
| 1 | Move `act(play, [o1])` is valid. Push `b_play` with `o = o1`, current 0. | | |
| 2 | `b_play` statement 0: `move o to order_discard`. | `leave(o1, hand of 0)`: trigger 0 needs `market`, no match. `enter(o1, order_discard)`: trigger 1 needs a `vault`, no match. | empty |
| 3 | `b_play` statement 1: `match o.effect`, case `trade`. Push `b_trade`. | | empty |
| 4 | `b_trade` statement 0: the ask `play.gem`. Every gem in the market costs at most 4, so it has 4 options. Suspend with a new decision. | | empty |
| 5 | Move `answer(play.gem, m1)`. Bind `gem = m1`. | | empty |
| 6 | `b_trade` statement 1: `set current.coins -= gem.cost`. Coins become 2. | | empty |
| 7 | `b_trade` statement 2: `move gem to current.vault`. `m1` leaves slot 1 and enters the vault. | `leave(m1, market)`: trigger 0 matches. `enter(m1, vault of 0)`: trigger 1 binds `g = m1`, `p = 0`. Its `when` is true: ruby is not claimed, and the vault holds 3 rubies now. | `trig#0`, `set_bonus` |
| 8 | The statement is done and no trigger runs. Start `trig#0`: `draw 1 from gem_deck to market`. `d1` takes slot 1, the lowest empty slot. | `leave(d1, gem_deck)`, `enter(d1, market)`: no match. | `set_bonus` |
| 9 | `trig#0` is done. Start `set_bonus` (`t24`). Statement 0 adds ruby to `claimed`. Statement 1 is the ask `set_bonus.bonus` with 2 options. Suspend. | | empty |
| 10 | Move `answer(set_bonus.bonus, cash)`. Statement 2, case `cash`: coins become 5. `t24` is done. | | empty |
| 11 | `b_trade` and `b_play` have no statements left and pop. `exec` is empty. | | empty |
| 12 | The flow raises `action_done(play, 0)`, then checks the end clauses. The turn has had its 1 action. The flow raises `turn_end(0)`. | `turn_end(0)`: trigger 2 matches. | `trig#2` |
| 13 | `trig#2` draws orders until seat 0 holds 3. The flow checks the end clauses and gives seat 1 a turn. | | empty |

While step 9 waits, the continuation is:

```
frames: [b_play next 2 current 0] [b_trade next 3 current 0] [t24 next 2 current 0 trigger 1, locals g = m1, p = 0]
queue:  []
```

Step 8 runs before the set bonus because `leave` is raised before `enter`. So the market is full again before seat 0 chooses the bonus, which is the reason SPEC.md drains after each statement instead of after the action.

## 7. Flow

### 7.1 The cursor

The cursor is a stack of flow frames ([section 2.2](#22-the-state-record)). The bottom frame is `Root`, which runs `FlowDecl.body`. Each running container node has one frame above its parent. A frame's stage records what the node does next, so the engine can stop at a decision or an ask anywhere and continue later.

A container frame runs its children through `next`:

```rust
fn step_body(s: &mut State, body: &[FlowNode], next: &mut u32) -> bool {
    if (*next as usize) < body.len() {
        let child = &body[*next as usize];
        *next += 1;
        s.cursor.push(new_frame(child));
        true
    } else {
        false                                     // the body is finished
    }
}
```

### 7.2 Advance

`advance` runs the state forward until it reaches a decision, the game finishes, or an ask suspends.

```rust
fn advance(s: &mut State, cx: &mut Cx) -> Result<(), Fault> {
    loop {
        if !s.exec.frames.is_empty() || !s.exec.queue.is_empty() {
            run_exec(s, cx)?;
            if s.exec.waiting.is_some() { return Ok(()) }
        }
        if cx.resumed {
            cx.resumed = false;
            if !next_step_checks(s) { end_check(s, cx)? }
        }
        if s.status != Running { return Ok(()) }
        let Some(top) = s.cursor.last() else {
            s.flow_done = true;
            end_check(s, cx)?;
            if s.status == Running { finish(s, Outcome { clause: None, kind: Draw(FlowFinished) }) }
            return Ok(());
        };
        if step_frame(s, cx)? == Stop::Decision { return Ok(()) }
    }
}
```

`step_frame` runs one stage of the top frame, as sections 7.3 to 7.6 define. It returns `Stop::Decision` when it creates a decision, and `Stop::Continue` otherwise.

**End check after an answer.** [SPEC.md section 12.4](SPEC.md#124-resolving-a-move) checks the end clauses after every move resolves, and after an answer to an ask in a trigger that a flow event started, when the resumed work finishes. For an answer, the resumed work is done when it empties `exec`. If the next stage of the flow is itself an end check, or is an action body that will raise `action_done` and then check, the extra check is skipped. `next_step_checks(s)` is true when the top cursor frame is `Turns` or `Single` at stage `Body`, `Done`, or `Ended`, `Simultaneous` at stage `Resolve`, `Body`, or `Done`, or `Do` at stage `After`. In the other cases, such as an ask in a `turn_start` or `phase_start` trigger, the engine checks the end clauses at once. So every answer leads to exactly one end check before the next decision.

### 7.3 Container nodes

**Root.** If `step_body` pushes a child, continue. Otherwise pop the frame. The flow is finished when the cursor is empty ([section 7.2](#72-advance)).

**Phase.**

| Stage | Step |
| --- | --- |
| `Start` | Set stage `Body`. `raise(phase_start(name), None)`. |
| `Body` | `step_body`. When the body is finished, set stage `End` and `raise(phase_end(name), None)`. |
| `End` | `end_check_after(name)`. Pop. |

**Rounds.**

| Stage | Step |
| --- | --- |
| `Start` | Evaluate `n` with no current player. Set `i = 0`, stage `Next`. |
| `Next` | If `i >= n`, pop. Otherwise `i += 1`, `next = 0`, stage `Body`, and `raise(round_start(i), None)`. |
| `Body` | `step_body`. When the body is finished, set stage `Next` and `raise(round_end(i), None)`. |

`round_number` reads `i`, so it is `i` from `round_start` to `round_end` of each iteration.

**Repeat.** As `Rounds`, without events.

**RepeatUntil.**

| Stage | Step |
| --- | --- |
| `Check` | Evaluate `until` with no current player. If true, pop. Otherwise `next = 0` and stage `Body`. |
| `Body` | `step_body`. When the body is finished, set stage `Check`. |

A `repeat until` whose iterations reach no decision runs until the step limit ([SPEC.md section 8.1](SPEC.md#81-nodes)).

### 7.4 Do

| Stage | Step |
| --- | --- |
| `Start` | Push a frame for `body` with no current player. Set stage `After`. |
| `After` | `end_check`. Pop. |

The statement loop runs the block when `advance` loops. The block may ask named players and suspend.

### 7.5 Turns

The `Turns` frame keeps the seat of the next position (`seat`), the number of positions visited (`positions`), the length of the current run of positions without a move (`idle`), and the running turn (`turn`). `n` is `player_count`. `step(p)` is `(p + 1) mod n` for `clockwise` and `(p + n - 1) mod n` for `counterclockwise`.

| Stage | Step |
| --- | --- |
| `Start` | Evaluate `from` with no current player. Set `seat` to its seat and stage `Position`. |
| `Position` | 1. If `once` and `positions == n`, pop. 2. If `until` exists, evaluate it with no current player. If true, pop. 3. If `skip` exists, apply it to `Player(seat)` with no current player ([SPEC.md section 6.4](SPEC.md#64-built-in-names)). If true, `idle += 1`, `positions += 1`, `seat = step(seat)`, and if `idle == n`, pop. Stay at `Position`. 4. Otherwise start a turn: `turn = Some(Turn::default())`, checked `turn_number += 1`, stage `Started`, and `raise(turn_start(seat), Some(seat))`. |
| `Started` | If `actions` exists, evaluate it with current `seat` and set `limit`. Set stage `Choose`. |
| `Choose` | If `end_turn` is set, or `limit` is set and `done >= limit`, set stage `End`. Otherwise search for the first legal move of the turn ([section 8.2](#82-domains-and-the-canonical-search)). If none exists, `emit(NoLegalMove { p: seat })` and set stage `End`. Otherwise set stage `Await { seq: new_seq(s) }` and return `Stop::Decision`. |
| `Await` | Only `apply` leaves this stage ([section 9.2](#92-the-procedure)). |
| `Body { action }` | The action body has finished. If `action` is not in the node's `free` list, `done += 1`. Set stage `Done`. `raise(action_done(action, seat), Some(seat))`. |
| `Done` | `moved = true`. `end_check`. Set stage `Choose`. |
| `End` | Set stage `Ended`. `raise(turn_end(seat), Some(seat))`. |
| `Ended` | `end_check`. If `moved`, `idle = 0`, otherwise `idle += 1`. `positions += 1`, `seat = step(seat)`, `turn = None`, stage `Position`. If `idle == n`, pop. |

- `turn_number` grows before `turn_start` is raised, so triggers on `turn_start` read 1 during the first turn ([SPEC.md section 8.3](SPEC.md#83-turns)).
- `until` is evaluated before `skip` at every position, also for a player who will be skipped.
- A turn with a move is a turn in which at least one move was applied. `idle` counts consecutive positions whose player was skipped or made no move. When it reaches `n`, a full cycle passed without a move, and the node finishes ([SPEC.md section 8.2](SPEC.md#82-turn-order)).
- With `once`, the node visits exactly `n` positions, skipped ones included.
- The current player is `seat` from the raise of `turn_start` until the frame leaves `Ended`.
- A turn without `actions` lasts until `end turn` or until the player has no legal move ([SPEC.md section 8.3](SPEC.md#83-turns)).
- Without `allow`, the turn offers every action that is not simultaneous, in declaration order. With `allow`, it offers the actions of `allow` and `free`, in declaration order.

**Single.** A `Single` frame runs `turn E:` ([SPEC.md section 8.2](SPEC.md#82-turn-order)). It uses the stages of `Turns` except `Position`.

| Stage | Step |
| --- | --- |
| `Start` | Evaluate `player` with no current player. Set `seat` to its seat, `turn = Some(Turn::default())`, checked `turn_number += 1`, stage `Started`, and `raise(turn_start(seat), Some(seat))`. |
| `Started`, `Choose`, `Await`, `Body`, `Done`, `End` | As for `Turns`. |
| `Ended` | `end_check`. Pop. |

### 7.6 Simultaneous

| Stage | Step |
| --- | --- |
| `Start` | Evaluate `for` with no current player. Drop repeated players, keeping the first of each, in the order of `for`. Without `per`, for each player in that order, search for a first legal move among the actions of the node in declaration order, with that player current. A player with none is left out: `emit(LeftOut { p })`. With `per`, for each player in that order, evaluate the `per` lambda with the player as its argument and no current player, and drop repeated elements, keeping the first of each. Keep each element `e` for which some action, in declaration order, passes the membership test of `e` against its first parameter, as `check_args` tests one argument ([section 8.4](#84-validating-a-move)), and then `search` with `args = [e]` finds a leaf, with that player current ([section 8.2](#82-domains-and-the-canonical-search)). A player with no element left is left out: `emit(LeftOut { p })`. The steps are the sum over the players and the elements. If nobody is left, pop. Otherwise set `participants`, set `elems` to the element list of each participant when the node has `per`, set `subs` to one `None` and `replacements` and `counters` to one 0 per participant, set stage `Collect { seq: new_seq(s) }`, and return `Stop::Decision`. |
| `Collect` | Only `apply` leaves this stage. |
| `Resolve` | If `i == participants.len()`, `end_check`, then pop. If `j` is the number of orders of `subs[i]`, set `i += 1` and `j = 0`. Otherwise validate order `j` of `subs[i]` against the state now, with `participants[i]` current, as one check on a counter of its own, so its steps do not count toward the resolution ([section 8.4](#84-validating-a-move)). If it is not legal, also because its check faults or runs past its budget ([section 8.2](#82-domains-and-the-canonical-search)), `emit(Void { .. })` for that order and `j += 1`. If it is legal and the action has `after`, the state becomes the trial state that validation found, and the engine emits the trial's records in the order they were raised ([section 9.2](#92-the-procedure)). If it is legal without `after`, push a frame for the action body with the parameters bound and current `participants[i]`. In both legal cases, set stage `Body`. |
| `Body` | Set stage `Done`. `raise(action_done(action, p), Some(p))` for order `j` of the submission at `i`. |
| `Done` | `j += 1`. Set stage `Resolve`. |

`apply` stores each submission at stage `Collect`. Every participant may submit again until the reveal, and the new submission replaces the old one ([SPEC.md section 12.6](SPEC.md#126-simultaneous-resolution)). Each `submit` carries the submitter's counter. `apply` ignores a `submit` whose counter is not above the participant's entry in `counters`, and stores the counter of each accepted one ([SPEC.md section 12.2](SPEC.md#122-decision-points)). `replacements` counts the replacements of each participant. `apply` rejects a replacement after the 20th, and no replacement counts toward the move limit. When every participant has one, `apply` emits one `SubmissionShown` record per participant in the order of `participants`, sets `i = 0` and `j = 0`, and sets stage `Resolve` ([section 9.2](#92-the-procedure)). Resolution therefore runs in the order of `for S`, and the orders of a sheet in list order ([SPEC.md section 12.6](SPEC.md#126-simultaneous-resolution)). A void order raises no `action_done`. The node has one end check, at stage `Resolve` after the last order, so an end clause never sees the results of only some submissions.

### 7.7 End checks

```rust
fn end_check(s: &mut State, cx: &mut Cx) -> Result<(), Fault> { check_clauses(s, cx, None) }

fn end_check_after(s: &mut State, cx: &mut Cx, phase: &str) -> Result<(), Fault> { check_clauses(s, cx, Some(phase)) }

fn check_clauses(s: &mut State, cx: &mut Cx, phase: Option<&str>) -> Result<(), Fault> {
    let turn = current_of(s);                     // exec is empty, so this is the seat of the running turn, if any
    for (k, e) in ends().enumerate() {
        if e.after.as_deref() != phase { continue }
        if e.reads_current && turn.is_none() { continue }
        if eval(&e.when, turn)?.as_bool() {
            let kind = match &e.outcome {
                Winner(who) => Winners(sorted_unique_seats(eval(who, turn)?)),
                Draw => Draw(Clause),
                Rank(keys) => Ranks(rank(keys, turn)?),
                Score(value) => Score(eval(value, turn)?.as_int()),
            };
            finish(s, Outcome { clause: Some(k), kind });
            return Ok(());
        }
    }
    Ok(())
}
```

`rank` evaluates every key for seat 0, then every key for seat 1, and so on. Key tuples compare lexicographically, larger first. The rank of a seat is 1 plus the number of seats with a strictly larger tuple, so equal tuples share a rank and the next rank skips: 1, 1, 3 ([SPEC.md section 11](SPEC.md#11-end-conditions)). `winner` with an empty collection gives `Winners([])`, which means that every player loses. `score` gives every seat rank 1 and keeps the value as the shared score ([SPEC.md section 11](SPEC.md#11-end-conditions)).

`turn` is the current player of the clauses: the seat of the running turn when the top cursor frame is a `Turns` or `Single` frame with a turn, and absent otherwise. A clause with `reads_current` is skipped where it is absent ([SPEC.md section 11](SPEC.md#11-end-conditions)). `end_check_after` takes only the clauses whose `after` names the phase, and `end_check` only the clauses without `after`.

`finish` sets `status = Finished(outcome)` and emits `Finished`. The cursor and `exec` keep whatever they hold. `exec` is always empty at an end check.

End checks happen at exactly these points: `Turns` and `Single` stages `Done` and `Ended`, `Simultaneous` stage `Resolve` after the last order, `Do` stage `After`, the finished flow, and the end check after an answer ([section 7.2](#72-advance)). `Phase` stage `End` runs `end_check_after`.

## 8. Decisions and moves

### 8.1 The current decision

```rust
fn decision(s: &State) -> DecisionOrResult {
    if let Finished(o) = &s.status { return Result(o) }
    if let Some(w) = &s.exec.waiting { return Ask { seq: w.seq, ask: w.ask, waiting: seats_without_answer(&w.asks) } }
    match s.cursor.last() {
        Some(Turns { stage: Await { seq }, seat, .. }) => Turn { seq, player: seat },
        Some(Single { stage: Await { seq }, seat, .. }) => Turn { seq, player: seat },
        Some(Simultaneous { stage: Collect { seq }, participants, subs, .. }) =>
            Simultaneous { seq, participants, submitted: seats_with_some(subs) },
        _ => unreachable!(),
    }
}
```

After `init` or `apply` returns a running state, exactly one of these cases holds. The `waiting` of an ask lists the seats of `asks` without an answer, in the order of `asks`. It holds one seat for a plain `ask`.

`new_seq(s)` adds 1 to `last_seq` and returns it. The first decision of a match has sequence number 1. Every turn decision and every suspended ask gets a new number. An `ask each` gets one number for all its asked seats, and each seat answers that number once. A simultaneous node gets one number for its whole collection, and every submission and replacement answers that number ([ir-schema.md section 14.2](ir-schema.md#142-move-records)). An automatic answer gets no number.

### 8.2 Domains and the canonical search

The domain of an action parameter is split into a source and a filter. If `Binder.domain` is a `Filter` node, the source is its `src` and the filter is its `pred`. Otherwise the source is the whole domain and there is no filter. While the filter runs, the parameter's own binder is bound to the candidate as well, because a parameter's name refers to the candidate inside its own domain ([SPEC.md section 9](SPEC.md#9-actions)).

Two kinds of source produce their elements lazily during a search:

- a `Range` node: charge 1 for the node, evaluate `lo` and `hi`, then produce the integers in order, charging 1 for each,
- a `BCall` of `subsets` or `bags`: charge 1 for the `BCall` and 1 for its `Range` argument, evaluate the collection and the bounds, then produce the lists in canonical order, charging the size of each and the nesting charge of its elements ([section 4.2](#42-steps)). `bags` also charges the count of the collection before the first list.

Every other source is evaluated fully with the charges of [section 4](#4-expression-evaluation).

The canonical search finds the first legal move in canonical order ([SPEC.md section 13.3](SPEC.md#133-canonical-order)).

```rust
fn first_legal(s: &State, cx: &mut Cx, actions: &[u32], p: u32) -> Result<Option<(u32, Vec<Value>)>, Fault> {
    for &a in actions {                                   // declaration order
        let mut args = vec![];
        if search(s, cx, a, p, &mut args)? { return Ok(Some((a, args))) }
    }
    Ok(None)
}

fn search(s: &State, cx: &mut Cx, a: u32, p: u32, args: &mut Vec<Value>) -> Result<bool, Fault> {
    let params = &action(a).params;
    if args.len() == params.len() {
        return Ok(candidate(cx, a, |cx| complete(s, cx, a, p, args))?.map_or(false, |l| l.legal));
    }
    let (src, pred) = split_domain(&params[args.len()]);
    if pred.is_some() { cx.charge(1)? }                   // the Filter node
    let Some(vs) = candidate(cx, a, |cx| candidates(src, args, p, cx))? else { return Ok(false) };
    for v in vs {                                         // lazy for Range, subsets, and bags
        if let Some(f) = pred {
            cx.charge(1)?;                                // the element charge of Filter
            let keep = candidate(cx, a, |cx| eval_lambda(f, &v, args, p, cx))?;
            if !keep.map_or(false, |k| k.as_bool()) { continue }
        }
        args.push(v);
        if search(s, cx, a, p, args)? { return Ok(true) }
        args.pop();
    }
    Ok(false)
}

// One candidate check: a domain for a prefix of arguments, a `where` for one value, `when` for a tuple,
// or the check of one move (section 8.4).
fn candidate<T>(cx: &mut Cx, a: u32, check: impl FnOnce(&mut Cx) -> Result<T, Fault>) -> Result<Option<T>, Fault> {
    let outer = cx.candidate_limit.replace(narrow(cx.candidate_limit, cx.steps + cx.max_steps));   // a budget of its own
    let r = check(cx);
    cx.candidate_limit = outer;
    match r {
        Ok(v) => Ok(Some(v)),
        Err(StepLimit) if cx.resolution && cx.steps > cx.max_steps => Err(StepLimit),   // the resolution is spent
        Err(StepLimit) if outer.is_some_and(|l| cx.steps > l) => Err(StepLimit),        // the check around it is spent
        Err(kind) => { cx.diagnostics.push(CandidateFault { action: a, kind }); Ok(None) }
    }
}

// The budget of a check inside another check never passes the budget of the outer one.
fn narrow(outer: Option<u32>, own: u32) -> u32 { outer.map_or(own, |l| l.min(own)) }

struct Leaf { legal: bool, trial: Option<(State, Vec<Record>)> }

// `when`, then the trial of `after`, for one complete tuple, inside one candidate check.
fn complete(s: &State, cx: &mut Cx, a: u32, p: u32, args: &[Value]) -> Result<Leaf, Fault> {
    if let Some(w) = &action(a).when {
        if !eval(w, args, p, cx)?.as_bool() { return Ok(Leaf { legal: false, trial: None }) }
    }
    let Some(after) = &action(a).after else { return Ok(Leaf { legal: true, trial: None }) };
    let (t, records) = trial(s, cx, a, p, args)?;
    let legal = eval_on(&t, after, args, p, cx)?.as_bool();
    Ok(Leaf { legal, trial: legal.then(|| (t, records)) })
}

fn trial(s: &State, cx: &mut Cx, a: u32, p: u32, args: &[Value]) -> Result<(State, Vec<Record>), Fault> {
    let mut t = s.clone();                                // or an undo log (section 9.1)
    t.exec.frames.clear();                                // can_act may run inside a running body
    t.exec.queue.clear();
    let outer = std::mem::take(&mut cx.records);          // the trial's records stay apart
    push_body(&mut t, a, args, Some(p));
    let r = run_exec(&mut t, cx);                         // cannot suspend: E0306
    let records = std::mem::replace(&mut cx.records, outer);
    r?;
    Ok((t, records))
}
```

The search runs with `p` as the current player. During a resolution, every search this document calls for charges its steps to the resolution. Engines must follow this procedure during a resolution, including the order of `where` and `when`. SPEC.md lets an implementation evaluate conditions early, but inside a resolution and in a page of the move tree the step count follows this canonical evaluation ([SPEC.md section 13.2](SPEC.md#132-how-each-construct-becomes-finite)).

**Trials.** A complete tuple of an action with `after` passes `when` and then its trial, in one candidate check with one budget ([SPEC.md section 9.4](SPEC.md#94-legality-after-the-move)). `trial` runs the body on a copy of the state with an empty frame stack and an empty queue, and runs the queue after each statement as `run_exec` does. It stops when the frames and the queue are empty. That is before `action_done`, because only the flow raises it ([section 7.5](#75-turns)). `eval_on` evaluates `after` on the copy. A trial charges what the body, its triggers, and `after` charge, and nothing for the copy. The search drops the copy and its records. Only `apply` keeps them ([section 9.2](#92-the-procedure)). New pieces of a dropped copy take ids that the state never sees, so later ids do not depend on how many trials ran ([section 2.3](#23-piece-ids)). A trial reads no stream and no player, so every engine finds the same legal set and charges the same steps.

**Candidate faults.** A rule fault while the engine checks one candidate makes that candidate not legal, and the search goes on ([SPEC.md section 13.2](SPEC.md#132-how-each-construct-becomes-finite)). A fault in the domain of a parameter, given the arguments before it, removes every value of that parameter. A fault in `where` removes that value. A fault in `when` or in the trial of `after` removes that argument tuple. The engine records each such fault in the diagnostics of the call, as `CandidateFault { action, kind }`. The steps that the check charged before the fault stay charged. The canonical search, the move tree ([section 8.3](#83-the-move-tree)), and validation ([section 8.4](#84-validating-a-move)) all follow this rule. So a player whose move would make the check fault gets a rejection, and the match goes on.

**Candidate budgets.** Each candidate check has a step budget of its own, equal to the step limit ([SPEC.md section 13.2](SPEC.md#132-how-each-construct-becomes-finite)). `cx` holds one step counter. `Cx::new` makes the counter of a resolution, with `cx.resolution` true. `Cx::check` makes a counter outside every resolution, which starts at 0 and has `cx.resolution` false. `Cx::page` makes the counter of a page of the move tree ([section 8.3](#83-the-move-tree)), which is the same with `cx.candidate_limit` set to the step limit. `cx.charge` fails with `StepLimit` when the steps pass `cx.candidate_limit`, and also, on the counter of a resolution, when they pass `cx.max_steps`. A check that runs past its own budget makes that candidate not legal, like any other fault. A check inside another check, such as the search of `can_act` inside `when`, gets the smaller of its own budget and the budget of the outer check. So a nested check never widens a budget, and a check stays within its own budget whatever order its operands run in. A `StepLimit` passes out of `candidate` when the steps have also passed the budget of the outer check, which then fails as a whole, or on the counter of a resolution whose steps have passed its limit, and then the resolution ends as a rule fault. Validation and move tree pages run outside every resolution, so for them a heavy candidate is only not legal. A player therefore cannot stop a match with a move whose check is expensive.

For example, a hand holds cards of rank 3 and rank 5, and an action has the domain `c in current.hand where c.rank // (c.rank - 5) > 0`. The filter faults with `DivZero` on the rank 5 card. That card is not legal, the diagnostics hold one `CandidateFault`, and the rank 3 card is tested as usual. The match does not stop.

### 8.3 The move tree

`legal(state, player, path, start, limit)` returns one page of the move tree of [SPEC.md section 13.1](SPEC.md#131-the-move-tree). It changes nothing and charges nothing to any resolution.

- For a turn or a simultaneous decision, the children of the root are the actions with a legal move, in declaration order. The children of an action, or of a parameter value, are the legal values of the next parameter in domain order. A child is listed only when the canonical search below it finds a leaf.
- For a `per` decision, the children of the root are the elements of the seat's list in `elems`, in list order. The children of an element are the actions with a legal order for it, in declaration order, and below an action come the legal values of the second and later parameters. The first step of a path is the index of the element.
- For an ask, the tree of a seat comes from its own `Pending`. The children of the root are the valid answers: each option for `pick 1`, and each selection by ascending size and then by positions in lexicographic order otherwise. For `Count::Order`, the children of the root are the options, and the children of a node are the options not yet on its path, in option order. A leaf is a complete order.
- `start` and `limit` select a run of children. `start` is a position in the order of the candidates of the node: the actions of the decision, the values of the domain of the next parameter, the elements, or the options. The page tests the candidates from `start` on, in that order, and lists each one with a leaf below it, until it has `limit` children or no candidate is left. The page reports whether more candidates follow, and the position of the first one that it has not finished, which is the `start` of the next page. The host picks `limit` to stay within the move budget of [SPEC.md section 18](SPEC.md#18-limits).
- Values in the page are projected for the player. A piece is a piece view of its current container ([section 11.2](#112-visibility-of-a-piece)), an id or a zone handle, so the client can name it in a move ([section 11.6](#116-pieces-in-incoming-moves)). A removed piece is a token ([section 11.4](#114-project)), which no move can name.

**Page budget.** A page runs outside every resolution, on a counter of its own. `Cx::page` makes it: it starts at 0, and its `cx.candidate_limit` is the step limit. So the whole page is one step budget, and every candidate check in it gets at most what is left of that budget ([section 8.2](#82-domains-and-the-canonical-search)). The page charges what the canonical search charges for the domain of the node and below each candidate it tests, and each element that a lazy source produces from `start` on. When the budget runs out, the page stops. It returns the children that it has found and reports that more candidates follow, from the candidate it was testing. If the budget runs out during the first candidate of a page, that candidate is not listed and the next page starts after it, so every page moves on. A page of an ask charges nothing, because the check of an answer charges nothing ([section 8.4](#84-validating-a-move)).

A page follows the canonical search, including the order of `where` and `when`, so its steps, and the candidate at which its budget runs out, are the same in every engine. A rule fault in a candidate check removes that candidate, as in the canonical search ([section 8.2](#82-domains-and-the-canonical-search)). The page carries these candidate faults, and the host adds them to the match diagnostics. The match goes on ([SPEC.md section 13.2](SPEC.md#132-how-each-construct-becomes-finite)).

### 8.4 Validating a move

Validation decides whether a move is in the legal set of the current decision. `apply` runs it before it accepts the move, so it is not part of the resolution. Each act move, each order of a submission, and each answer is one candidate check ([section 8.2](#82-domains-and-the-canonical-search)), on a counter of its own that starts at 0, with a budget equal to the step limit. A check that runs past its budget makes the move not legal, and the match goes on. Stage `Resolve` checks each order again in the same way ([section 7.6](#76-simultaneous)). The steps of a check never count toward a resolution.

```rust
const NOT_LEGAL: Leaf = Leaf { legal: false, trial: None };

fn valid_args(s: &State, cx: &mut Cx, a: u32, p: u32, args: &[Value]) -> Leaf {
    if args.len() != action(a).params.len() { return NOT_LEGAL }
    let mut vx = Cx::check(cx.max_steps);                 // a counter of its own, outside every resolution
    let r = candidate(&mut vx, a, |vx| check_args(s, vx, a, p, args));   // section 8.2
    cx.diagnostics.append(&mut vx.diagnostics);
    r.ok().flatten().unwrap_or(NOT_LEGAL)                 // outside a resolution, candidate keeps every fault
}

fn check_args(s: &State, cx: &mut Cx, a: u32, p: u32, args: &[Value]) -> Result<Leaf, Fault> {
    let params = &action(a).params;
    let mut bound = vec![];
    for (k, v) in args.iter().enumerate() {
        let (src, pred) = split_domain(&params[k]);
        let member = match src {
            Range(lo, hi) => { cx.charge(1)?; let (l, h) = (eval(lo)?, eval(hi)?); is_int_in(v, l, h) }
            Subsets(coll, lo, hi) => { cx.charge(2)?; let c = eval(coll)?; let (l, h) = (eval(lo)?, eval(hi)?);
                                      is_sublist_in_order(v, &c) && size_in(v, l, h, c.len()) }
            Bags(coll, lo, hi) => { cx.charge(2)?; let c = eval(coll)?; let (l, h) = (eval(lo)?, eval(hi)?);
                                      cx.charge(c.len())?; is_multiset_in_order(v, &dedupe(c)) && size_in(v, l, h, i32::MAX) }
            other => { let c = eval(other, &bound, p)?; c.contains(v) }
        };
        if !member { return Ok(NOT_LEGAL) }
        if let Some(f) = pred {
            cx.charge(2)?;                                // the Filter node and its one tested element
            if !eval_lambda(f, v, &bound, p)?.as_bool() { return Ok(NOT_LEGAL) }
        }
        bound.push(v.clone());
    }
    complete(s, cx, a, p, &bound)                         // `when`, then the trial (section 8.2)
}
```

A check charges what the canonical search charges in the candidate checks of the same tuple: the domain of each parameter given the arguments before it, the `Filter` node and one element charge for each `where`, the `where` itself, `when`, and the trial of `after`. A test of membership in a domain costs nothing. A `Range` source costs its node and its bounds, with no element charge. A `subsets` or `bags` source costs its two nodes and its arguments, and `bags` also costs the count of its collection, as in the search. This is the direct check of a full selection that [SPEC.md section 13.4](SPEC.md#134-budget) asks for. The search also charges each element that a lazy source produces before it reaches the value. The check does not, because it tests the value directly.

`is_sublist_in_order` is true when `v` is a list of distinct positions of `c` in increasing order, compared by equality. `is_multiset_in_order` is the same with positions that may repeat, in non-decreasing order.

A fault anywhere in `check_args`, the trial included, makes the move not legal, as for any candidate. The move is rejected, the diagnostics hold the fault, and the state stays as it was ([SPEC.md section 13.2](SPEC.md#132-how-each-construct-becomes-finite)).

An answer is valid when it matches the `Pending` of the answering seat. Validation reads only the options that the `Pending` holds, so it cannot fault. It charges nothing, as the move tree charges nothing for the options of an ask, so an engine may test it in any way.

- For `Count::One`, the choice equals one of the options.
- For `Count::Sizes { lo, hi }`, the choice is a list whose size is in `lo..=hi`, whose elements equal options at strictly increasing positions.
- For `Count::Order`, the choice is a list of exactly `m` elements, and each option equals exactly one of them.

### 8.5 Moves

A move is the record of [ir-schema.md section 14.2](ir-schema.md#142-move-records) with piece ids, never handles ([section 11.6](#116-pieces-in-incoming-moves)).

```rust
struct Move { seq: u32, player: u32, kind: MoveKind, timeout: bool }
enum MoveKind { Act { action: u32, args: Vec<Value> }, Answer { ask: String, choice: Value },
                Submit { orders: Vec<Order>, counter: u32 } }
```

A submission in a node without `per` has one order. The JSON of [ir-schema.md section 14.2](ir-schema.md#142-move-records) writes that order as `action` and `args`, and a sheet as `orders`.

`counter` is the submitter's own counter ([SPEC.md section 12.2](SPEC.md#122-decision-points)). It starts at 1 in each simultaneous node and grows with each submission. A timeout submission takes the participant's last accepted counter plus 1.

## 9. Applying a move

### 9.1 Rollback

`apply` works on a copy of the state and returns the copy only when the call succeeds. On a rule fault, it drops the copy, so the state before the move stays as it was ([SPEC.md section 12.10](SPEC.md#1210-rule-faults)).

This document chooses the copy over a log of changes for three reasons:

- A copy cannot miss a change. An undo log must record every kind of write, and one missed write breaks determinism without any visible error.
- The state is small. The piece limit bounds it to thousands of pieces, so one copy per move costs little next to the resolution itself.
- The match host keeps the old state anyway, for the history and for snapshots. An engine may use a persistent data structure that shares unchanged parts between the copy and the original.

A rejected move also leaves the state unchanged. A rejection is not a fault.

### 9.2 The procedure

```rust
fn apply(s0: &State, mv: &Move) -> Result<(State, Vec<Record>, Diagnostics), Failure> {
    let mut s = s0.clone();
    let mut cx = Cx::new(max_steps());                    // the resolution: step counter, records, diagnostics
    if s.status != Running { return Err(Reject(Finished)) }
    let d = decision(&s);
    if mv.seq != d.seq() { return Err(Reject(Stale)) }
    let mut open = false;                                 // true while an ask each waits for more answers
    match (&mv.kind, d) {
        (Act { action, args }, Turn { player, .. }) if mv.player == player => {
            if !turn_allows(&s, *action) { return Err(Reject(Illegal)) }
            // Validation runs outside the resolution, so every candidate fault, StepLimit included, makes the move illegal.
            let leaf = valid_args(&s, &mut cx, *action, player, args);
            if !leaf.legal { return Err(Reject(Illegal)) }
            let kept = leaf.trial.map(|(t, records)| { s = t; records });   // the trial state, after the body
            s.move_count += 1;
            cx.emit(Act { player, action: *action, args: snaps(args) });
            match kept {
                Some(records) => cx.records.extend(records),             // after the act record, in the order raised
                None => push_body(&mut s, *action, args, Some(player)),
            }
            set_turns_stage(&mut s, Body { action: *action });
        }
        (Answer { ask, choice }, Ask { waiting, .. }) if waiting.contains(&mv.player) => {
            let w = s.exec.waiting.as_mut().unwrap();
            let k = w.asks.iter().position(|q| q.player == mv.player).unwrap();
            if *ask != w.ask || !valid_answer(&w.asks[k], choice) { return Err(Reject(Illegal)) }   // section 8.4, no charge
            s.move_count += 1;
            w.asks[k].answer = Some(choice.clone());
            if w.asks.iter().any(|q| q.answer.is_none()) {      // an ask each that waits for other seats
                cx.emit(Answered { player: mv.player, ask: ask.clone(), choice: snap(choice) });
                open = true;
            } else {
                for q in w.asks.iter().filter(|q| !q.auto) {    // in the order of S
                    cx.emit(Answer { player: q.player, ask: ask.clone(), choice: snap(q.answer.as_ref().unwrap()), auto: false });
                }
                bind_in_top_frame(&mut s, ask_binder(ask), result(w.each, &w.asks));
                s.exec.waiting = None;
                cx.resumed = true;
            }
        }
        (Answer { .. }, Ask { .. }) if has_answered(&s, mv.player) => return Err(Reject(Stale)),
        (Submit { orders, counter }, Simultaneous { participants, submitted, .. }) if participants.contains(&mv.player) => {
            let k = index_of(&participants, mv.player);
            if *counter <= counters(&s)[k] { return Err(Ignored) }   // an old or repeated submission
            let replaced = submitted.contains(&mv.player);
            if mv.timeout && replaced { return Err(Reject(Illegal)) }
            if replaced && replacements(&s)[k] >= 20 { return Err(Reject(ReplaceLimit)) }
            if !sheet_fits(&s, k, orders) { return Err(Reject(Illegal)) }
            for o in orders {                                     // each against the same state
                if !node_lists(&s, o.action) { return Err(Reject(Illegal)) }
                if !valid_args(&s, &mut cx, o.action, mv.player, &o.args).legal { return Err(Reject(Illegal)) }
            }
            if replaced { replacements_mut(&mut s)[k] += 1 } else { s.move_count += 1 }
            counters_mut(&mut s)[k] = *counter;
            subs_mut(&mut s)[k] = Some(Submission { orders: orders.clone() });
            cx.emit(Submitted { player: mv.player, replaced, counter: *counter, orders: snap_orders(orders) });
            if subs(&s).iter().all(Option::is_some) {
                for (k, p) in participants.iter().enumerate() {
                    let sub = subs(&s)[k].as_ref().unwrap();
                    cx.emit(SubmissionShown { player: *p, orders: snap_orders(&sub.orders) });
                }
                set_sim(&mut s, Resolve, 0, 0);
            }
        }
        _ => return Err(Reject(WrongMove)),
    }
    if !open { advance(&mut s, &mut cx).map_err(Fault)? }
    if s.status == Running && s.move_count >= max_moves() {
        finish(&mut s, Outcome { clause: None, kind: Draw(MoveLimit) });
    }
    Ok((s, cx.records, cx.diagnostics))
}
```

- `push_body` pushes a frame for the action body with each parameter binder bound to its argument and the given current player.
- For an action with `after`, validation has already run the body in the trial, on the counter of the check. `apply` keeps the trial state and its records, so the body runs once ([SPEC.md section 9.4](SPEC.md#94-legality-after-the-move)), and the resolution goes on from the end of the body. A submission drops its trial when it is stored. Stage `Resolve` runs the trial again on the state of that moment and keeps it ([section 7.6](#76-simultaneous)).
- The step counter of `cx` starts when the move is accepted. It counts the effects, the triggers, and the flow up to the next decision. That is the resolution of [SPEC.md section 12.8](SPEC.md#128-step-limit). Each check of `valid_args` runs before it, on a counter of its own ([section 8.4](#84-validating-a-move)), so a check never adds to the resolution and never faults the match.
- `sheet_fits` checks the shape of a submission. Without `per`, it holds one order. With `per`, it holds one order for each element of `elems[k]`, in list order, and order `n` has a first argument equal to element `n`. Each order is then validated on its own against the same state, as one check with a budget of its own, and one order that is not legal rejects the whole submission with `Illegal` ([SPEC.md section 12.6](SPEC.md#126-simultaneous-resolution)).
- A submission that is not the last one only stores the move. `advance` then finds the `Collect` stage and returns at once.
- An answer of an `ask each` that is not the last one only stores the answer. The resolution stays suspended, so `apply` does not call `advance`. The last answer emits one `Answer` record for each answer that was not automatic, in the order of `S`, binds the map, and resumes. A second answer from a seat is `Reject(Stale)`, because that seat no longer has an open decision. A plain `ask` closes at its only answer and emits one `Answer`, as before.
- `Ignored` is not a rejection of the move as illegal. It means that the engine already accepted this submission or a newer one from that participant. The state does not change, and the move does not enter the history ([SPEC.md section 12.2](SPEC.md#122-decision-points)). The counter check comes before every other check of a submission, so it charges no step. A rejected submission does not move the counter.
- The move count includes every accepted act, answer, and first submission. A replacement does not count, and a participant may replace at most 20 times in one node ([SPEC.md section 12.6](SPEC.md#126-simultaneous-resolution)). The move limit ends the match in a draw at once, also while a resolution waits at an ask ([SPEC.md section 18](SPEC.md#18-limits)).
- The `timeout` mark is metadata of the history. It does not enter the state.

### 9.3 Init

```rust
fn init(ir: &Ir, options: &Options, seed: [u8; 32]) -> Result<(State, Vec<Record>, Diagnostics), Failure> {
    check_options(ir, options)?;                // player count in the header range, each option in its type, every lobby condition true
    let mut cx = Cx::new(max_steps());
    let mut s = State { format: 1, player_count, options: option_values(ir, options),
                        status: Running, rng: Rng { key: seed, position: 0 }, ..empty };
    let seat_sets = eval_seat_sets(ir, &s, &mut cx)?;    // each shown to set, once per owner seat, with `owner` bound
    create_zones(&mut s, &mut cx)?;             // canonical order, each cell field default evaluated once per instance, also for corners and sides, every store count 0
    for slot in variable_slots() {              // canonical variable slot order
        let v = eval(&slot.decl.init, no_current)?;
        s.vars.push(coerce(&slot.decl.t, v, &slot.decl.id, &mut cx)?);
        s.var_stores.push(0);
    }
    if let Some(setup) = &ir.rules.setup {
        s.exec.frames.push(frame(&setup.body, None));
        run_exec(&mut s, &mut cx)?;
        if s.exec.waiting.is_some() { return Err(Fault(SetupAsk)) }   // unreachable after E0402
    }
    s.cursor.push(Root { next: 0 });
    advance(&mut s, &mut cx)?;
    Ok((s, cx.records, cx.diagnostics))
}
```

- Options that the lobby does not give take their default. A per-player option takes its default for each seat that the lobby gives no value. A value outside its type, a player count outside the header range, or a `lobby` condition that is false or faults is an error of the call, not a rule fault. `check_options` evaluates the conditions with a step counter of its own.
- `eval_seat_sets` evaluates the sets in declaration order, after the options and before the variable initializers. Its steps count toward `init`, and a rule fault in it stops the match before it starts ([SPEC.md section 5.5](SPEC.md#55-setup)).
- Enum data values are constants of the IR, not part of the state ([section 9.4](#94-enum-data)). `init` does not evaluate them.
- A cell field default is evaluated once per zone instance and stored in every cell of it, through `coerce` once for each cell, so each cell charges the elements of the value.
- `init` is one resolution with its own step counter. A rule fault in an initializer or in `setup` stops the match before it starts ([SPEC.md section 5.5](SPEC.md#55-setup)). So does a fault in the rest of `init`, the flow up to the first decision ([Q33](#142-settled-by-the-second-answers)).
- `setup` drains the queue after each statement like any block ([section 6.2](#62-drain-points)). The end clauses are not checked after `setup`, because SPEC.md lists no end check there.

### 9.4 Enum data

The data values of enum members, `MemberDecl.values` ([ir-schema.md section 5](ir-schema.md#5-declarations)), are constants of the IR. The checker requires each to be a constant expression (`E0207`) and evaluates it ([CHECKER.md section 4.9](CHECKER.md#49-range-entry)).

- An engine evaluates every value once when it loads the IR, before any match. That evaluation charges no step and belongs to no call of `init` or `apply`. A fault there stops the load, so no match of that document starts.
- The values are not in the state record. They do not enter the canonical bytes or the state hash, and two matches of one document share them.
- A `Field` node on an enum member reads the loaded value. It costs the node charge of `Field` and of `obj`, like any field read.

## 10. Randomness

This section restates [SPEC.md section 12.7](SPEC.md#127-randomness) as one exact procedure.

### 10.1 The stream

- The stream is the ChaCha20 block function of RFC 8439, section 2.3.
- The key is the 32-byte seed, as given.
- The nonce is 12 zero bytes.
- Block `b` is the block function with block counter `b`. The counter is the 32-bit word 12 of the ChaCha20 state, and words 13 to 15 hold the nonce, so they are 0.
- Each block is 64 bytes, read as sixteen 32-bit words, little-endian, in order.
- `rng.position` counts the words consumed since the match started. The next word is word `position mod 16` of block `position / 16`. Reading it adds 1 to `position`.
- Reaching block 2³² is the fault `StreamEnd`. A match cannot reach it within the limits.

Engines may cache the current block. The cache is not part of the state.

### 10.2 Uniform, shuffle, roll, and random

```rust
fn uniform(s: &mut State, n: u64) -> Result<u64, Fault> {        // 1 <= n <= 2^32
    let limit: u64 = (1 << 32) - ((1 << 32) % n);
    let mut x = next_word(s)? as u64;
    while x >= limit { x = next_word(s)? as u64 }
    Ok(x % n)
}
```

- `uniform(n)` always takes at least one word, also for `n = 1`. When `n` is a power of 2, `limit` is 2³² and no word is rejected.
- `shuffle`: for `i` from `count - 1` down to 1, swap positions `i` and `uniform(i + 1)`. Position 0 is the bottom of a stack, the first arrival of a set, or slot 0 of `slots`. A zone with 0 or 1 entries takes no word.
- `roll N dK`: `1 + uniform(K)` for each die, in order.
- `random N from S`: copy the positions `0..m` of `S`, with `m = S.count`. For `i` from `m - 1` down to `max(m - N, 1)`, swap positions `i` and `uniform(i + 1)`. These are the first `N` steps of the shuffle, or all `m - 1` of them when `N = m`. The chosen positions are the last `N` entries of the copy. Return the elements at those positions in ascending position order, which is the order of `S`.

### 10.3 Test vectors

These values come from a Python implementation of the procedure above. Its ChaCha20 block function matches the RFC 8439 vectors of sections 2.3.2 and A.1, and its key stream for the seed below matches `openssl enc -chacha20` over 4 blocks.

Seed `00 01 02 ... 1f` (the bytes 0 to 31). Each line starts from a fresh stream at position 0.

| Operation | Result | Position after |
| --- | --- | --- |
| SHA-256 of the seed | `630dcd2966c4336691125448bbb25b4ff412a49c732db2c8abc1b8581bd710dd` | |
| The first 8 words | `7d2bfd39 6a19c5d9 7703bd8d 494adcb8 6fd8358a cc6adebc 4c7dccb2 9224ead8` | 8 |
| `uniform(6)`, 8 times | `1, 5, 5, 2, 2, 0, 4, 2` | 8 |
| `uniform(1431655766)`, 6 times | `668379107, 348418179, 565078071, 1229642936, 444784692, 1283312818` | 7 |
| `roll 3 d6` | `[2, 6, 6]` | 3 |
| `shuffle` of `[0, 1, ..., 9]`, bottom first | `[6, 1, 9, 7, 0, 2, 4, 5, 8, 3]` | 9 |
| `random 3 from [0, 1, ..., 9]` | `[3, 5, 8]` | 3 |

For `uniform(1431655766)`, `limit` is 2863311532. The sixth call rejects word 5 (`cc6adebc`, which is 3429556924) and returns word 6.

## 11. Projection

### 11.1 Viewers

A viewer is a seat or a spectator. A spectator sees a piece or a variable slot only when every seat sees it ([SPEC.md section 14.7](SPEC.md#147-spectators)). A full-information stream for delayed spectators sees every piece as an id, and is outside this section.

### 11.2 Visibility of a piece

```rust
fn sees(piece: &PieceSnap, viewer: Viewer) -> bool {
    let v = match viewer {
        Viewer::Seat(v) => v,
        Viewer::Spectator => return (0..player_count).all(|v| sees(piece, Viewer::Seat(v))),
    };
    let vis = zone_decl(piece.zone.zone).vis;
    if vis == CountOnly { return false }
    if piece.reveal.contains(&v) { return true }
    match vis {
        Public => true,
        Hidden => false,
        OwnerOnly => owner_seat(piece) == Some(v),
        ShownTo(k) => seat_set(k, owner_seat(piece)).contains(&v),
        CountOnly => unreachable!(),
    }
}
```

`owner_seat` is the zone owner of a per-player zone, and the `owner` field of the piece in a global zone, or none when the component has no such field. `seat_set(k, o)` is the set of declaration `k` from `seat_sets` for owner `o` ([section 2.4](#24-values-derived-from-the-state)). A spectator sees a piece only when every seat sees it, so the spectator stream never shows a face that some seat cannot see. A piece revealed to every player reaches spectators too.

A `count_only` zone shows only its count, reveals included ([SPEC.md section 14.1](SPEC.md#141-zone-visibility)).

A piece that the viewer sees appears as its id with every field. Any other piece appears as a handle with its component and its public fields, which are the fields with `public: true` ([ir-schema.md section 5](ir-schema.md#5-declarations)).

### 11.3 Handles

```
handle = "h:" + lowercase_hex(HMAC-SHA256(handle_key, message)[0..16])
message = "komaji-handle-v1"            16 ASCII bytes
        ‖ u32 piece id                  big-endian
        ‖ u8 viewer kind                0 for a seat, 1 for a spectator
        ‖ u32 seat                      big-endian, 0 for a spectator
        ‖ u32 epoch                     big-endian
```

`handle_key` is the per-match 32-byte key of the match host. It is not the seed.

The epoch of a piece starts at 0 when `put` creates it. It grows by 1 each time the piece enters a different container ([section 5.4](#54-moving-a-piece)) and each time its zone is shuffled. [SPEC.md section 14.3](SPEC.md#143-piece-identity-in-projections) renews a handle in three cases: the piece enters a container the viewer cannot see, its zone is shuffled, or its reveal for that viewer ends. A reveal ends only through a shuffle or a move that clears the reveal set ([section 5.4](#54-moving-a-piece)). So each case comes with a new epoch. A move between two `Hidden`, `OwnerOnly`, or `ShownTo` containers keeps the set and still raises the epoch. A viewer in the set sees the piece as its id before and after the move, so the new epoch renews the handle only for the viewers who cannot see the piece. While a piece stays in one container, its epoch stays, so its handle for each viewer stays. Handles for different viewers differ, because the viewer is part of the message.

Example: `handle_key` of 32 bytes `0x42`, piece 57, seat 1, epoch 3. The message is `6b6f6d616a692d68616e646c652d763100000039000000000100000003`, and the handle is `h:6055b7319373981028118b34822ef957`. This value comes from Python's `hmac` and `hashlib` modules.

### 11.4 Project

`project(state, viewer)` returns:

- `player_count`, the options, `turn_number`, `round_number`, `current_of(state)`, the status and outcome, and the seed hash,
- each variable slot that the viewer may see ([SPEC.md section 14.2](SPEC.md#142-variable-visibility)): a `public` slot for everyone, an `owner_only` slot for its owner, a `shown to` slot for each seat in its set and for spectators when the set holds every seat, and no `hidden` slot,
- each zone instance in canonical order. A `count_only` zone gives its count. Any other container zone gives its entries in zone order, each a piece view, with `None` for an empty slot. A spatial zone gives each cell with its pieces as piece views and its cell field values, which every viewer sees ([SPEC.md section 14.1](SPEC.md#141-zone-visibility)),
- the decision: the seats it waits for, which are the turn player, the asked players without an answer, or the participants without a submission. In a simultaneous node, every viewer also gets the seats that have submitted, and in an `ask each`, the seats that have answered. The deciding player alone gets the sequence number, the kind, the ask id and its own count for an ask, its own answer to an `ask each` before the close, its own submission and its last accepted counter in a simultaneous node, and the first page of its move tree ([SPEC.md section 14.5](SPEC.md#145-decisions-in-projections)).

The projection holds nothing from `rng`, `exec`, or the cursor beyond what this list names.

**Pieces in values.** A piece held in a variable slot, a field of a piece, or a cell field is projected by its own rule, not as a piece view ([SPEC.md section 14.3](SPEC.md#143-piece-identity-in-projections)). This holds at any depth inside a list, a set, or a map. If `sees` holds for the piece in its current container, the value is its id alone. Otherwise the value is a token. A piece in a `count_only` zone and a removed piece are always tokens.

```
token   = "t:" + lowercase_hex(HMAC-SHA256(handle_key, message)[0..16])
message = "komaji-token-v1"             15 ASCII bytes
        ‖ place                         below
        ‖ u32 piece id                  big-endian
        ‖ u8 viewer kind                0 for a seat, 1 for a spectator
        ‖ u32 seat                      big-endian, 0 for a spectator
        ‖ u32 stores                    big-endian, the store count of the place
```

| Place of the value | `place` bytes |
| --- | --- |
| A variable slot | `00`, then the slot index in canonical variable slot order as `u32` |
| A field of a piece | `01`, then the piece id and the field index as `u32` |
| A cell field | `02`, then the zone instance index in canonical order, the cell index, and the field index, each as `u32` |
| A value in a record ([section 11.5](#115-records-and-projected-events)) | `03` |

- A token starts with `t:` and a handle with `h:`, so a token never equals a zone handle. A token carries no component and no field.
- A token depends on the handle key, the viewer, the place, the piece, and the store count of the place ([section 4.6](#46-stores-and-clamping)). It does not depend on the epoch of the piece. So the token changes only when a `Set` writes the place. A move or a shuffle of the piece leaves it as it is, and a viewer cannot learn from the token when the piece moved or which handle it has. A `Set` that stores the same piece again gives a new token, so a viewer cannot tell whether the new value is the old piece. The place `03` of a record has the store count 0.
- The token links the variable to no zone position, because a token never equals a handle and never changes with the handles of the piece.
- Two tokens are equal only for one piece in one place with one store count. A view that compares two pieces sees two tokens as different when they come from different places.

Example: `handle_key` of 32 bytes `0x42`, the token of piece 57 in variable slot 2 for seat 1, after 3 stores into the slot. The message is `6b6f6d616a692d746f6b656e2d7631000000000200000039000000000100000003`, and the token is `t:7c4cfae4a1f3195ef84cc8665b1da944`. `tools/vectors/rng_vectors.py` computes this value.

### 11.5 Records and projected events

`init` and `apply` return a list of records in the order they were made. Projection turns each record into zero or one projected event per viewer. The `leave` and `enter` records carry piece snapshots, so `projectEvents` needs no state.

```rust
enum Record {
    Leave { piece: PieceSnap, removed: bool, count: u32 },
    Enter { piece: PieceSnap, created: bool, count: u32 },
    Shuffled { zone: ZoneInst, entries: Vec<Option<PieceSnap>> },
    Revealed { piece: PieceSnap, player: u32 },
    Rolled { total: i32, values: Vec<i32> },
    TurnStart { p: u32 },
    TurnEnd { p: u32 },
    RoundStart { n: i32 },
    RoundEnd { n: i32 },
    PhaseStart { name: String },
    PhaseEnd { name: String },
    ActionDone { action: u32, p: u32 },
    Act { player: u32, action: u32, args: Vec<SnapValue> },
    Answer { player: u32, ask: String, choice: SnapValue, auto: bool },
    Submitted { player: u32, replaced: bool, counter: u32, orders: Vec<OrderSnap> },
    SubmissionShown { player: u32, orders: Vec<OrderSnap> },
    Void { player: u32, action: u32, args: Vec<SnapValue> },
    NoLegalMove { p: u32 },
    LeftOut { p: u32 },
    Finished { outcome: Outcome },
    Answered { player: u32, ask: String, choice: SnapValue },
}

struct OrderSnap { action: u32, args: Vec<SnapValue> }
struct PieceSnap { id: u32, comp: u32, removed: bool, fields: Vec<Value>, zone: ZoneInst, cell: Option<u32>, reveal: Vec<u32>, epoch: u32 }
```

A snapshot is the piece as it was at one moment: before it left, for `Leave`, and after it entered, for `Enter`. The snapshot of a removed piece has `removed = true` and the zone instance and cell it last left. `count` is the piece count of the snapshot's zone instance once the statement step is done: after the whole `relocate` for a move ([section 5.4](#54-moving-a-piece)), after the new piece is placed for `put`, and after the piece is taken out for `remove`. `SnapValue` is `Value` with each `Piece(id)` replaced by the snapshot of that piece, taken when the record is made. It encodes as `Value` does, with tag `0x05` followed by the snapshot.

| Record | Viewers | Projected form |
| --- | --- | --- |
| `Leave` | All | The piece view, or only `count` when the zone is `count_only`. `removed: true` from `remove`. |
| `Enter` | All | As `Leave`, with `created: true` from `put`. |
| `Shuffled` | All | The zone and its entries after the shuffle, as piece views in zone order, with `null` for an empty slot. Only `count` when the zone is `count_only` ([ir-schema.md section 14.4](ir-schema.md#144-projected-events)). |
| `Revealed` | All | The piece view and the player. Only the player when the zone is `count_only` ([SPEC.md section 14.1](SPEC.md#141-zone-visibility)). |
| `Rolled` | All | `total` and `values`. |
| `TurnStart`, `TurnEnd`, `RoundStart`, `RoundEnd`, `PhaseStart`, `PhaseEnd`, `ActionDone` | All | As in [ir-schema.md section 14.4](ir-schema.md#144-projected-events). |
| `Act` | All | The action and the arguments as piece views. |
| `Answer` with `auto: false` | All | The player and the choice, with each chosen element projected for the viewer: an enum member, a number, or a player as itself, and a piece as a piece view. The answering seat also gets the ask id. Other viewers do not, because only the deciding player sees the ask name ([SPEC.md section 14.5](SPEC.md#145-decisions-in-projections)). |
| `Answer` with `auto: true` | The asked seat | The automatic answer ([SPEC.md section 7.1](SPEC.md#71-ask)). |
| `Submitted` with `replaced: false` | All | Every viewer sees that the seat submitted. The submitter also sees the counter and each order, with its action and arguments. |
| `Submitted` with `replaced: true` | The submitter | The counter and the new submission. Other viewers get nothing ([SPEC.md section 12.6](SPEC.md#126-simultaneous-resolution)). |
| `SubmissionShown` | All | One log entry per submission at the reveal, with every order of the sheet. |
| `Void` | All | One order of a submission was void. |
| `NoLegalMove`, `LeftOut` | All | The turn ended without a legal move, or the seat was left out. |
| `Finished` | All | The result. |
| `Answered` | All | An answer to an `ask each` before it closes. The answering seat gets the ask id and the choice. Other viewers get only that the seat answered ([SPEC.md section 14.5](SPEC.md#145-decisions-in-projections)). |

A piece view in an event follows [section 11.2](#112-visibility-of-a-piece) on its snapshot. So a card drawn from a hidden deck into the viewer's own hand leaves as a handle and enters as an id, and another viewer sees two unrelated handles ([ir-schema.md section 14.4](ir-schema.md#144-projected-events)). The same holds for the arguments of `Act`, of each order of `Submitted` and `SubmissionShown`, and of `Void`, and for the choice of `Answer`, so other players learn which handle was chosen and never a hidden face. A snapshot with `removed = true` projects as a token with the place `03` ([section 11.4](#114-project)).

The engine builds the log from projected events, so each viewer's log holds only what that viewer saw.

**Event numbers.** Each viewer has its own stream of projected events: one per seat, and one that every spectator shares. The match host numbers the events of each stream from 1, in record order, without gaps. A record that gives a viewer no event takes no number in that viewer's stream. So the numbering of one stream does not show that other viewers received events ([SPEC.md section 14.4](SPEC.md#144-events-and-log-in-projections)). The numbers are not part of the state. They follow from the history, so a host that replays the history gets the same numbers ([contracts.md section 4](../takuza/contracts.md#4-storage-and-recovery)).

### 11.6 Pieces in incoming moves

A client names a piece that it sees as an id by that id, and a piece that it sees as a handle by that handle. Before calling `apply`, the match host checks each piece in the move against the viewer's projection now.

- An id is accepted only when `sees` holds for that piece in its current container, for that viewer ([section 11.2](#112-visibility-of-a-piece)). An id of a piece that the viewer sees as a handle, of a piece in a `count_only` zone, of a removed piece, or of no piece at all is rejected ([SPEC.md section 14.3](SPEC.md#143-piece-identity-in-projections)).
- A handle is replaced with the id of the piece that has that handle for that viewer now. A handle that no piece has is rejected.
- A token is rejected, because it names no zone position.

The host makes these checks before `apply`, and before it looks at the sequence number. Every such rejection gives the reason `Illegal`, the same reason that `apply` gives for an illegal argument. So the answer to a move depends only on what the viewer already sees, and a client cannot probe for hidden pieces by id. Moves in the history hold ids only ([ir-schema.md section 14.1](ir-schema.md#141-values)).

## 12. Timeouts

`timeout_move(state, player)` gives the move that the match host applies when `player` runs out of time ([SPEC.md section 12.9](SPEC.md#129-timeouts)). The host keeps the clocks. The engine has no clock.

| Decision | Timeout move |
| --- | --- |
| Turn | `act` with the result of `first_legal` over the turn's actions. The search always finds one, because `Choose` created the decision only after it found one. |
| Ask, `Count::One` | `answer` with the first option of the seat's `Pending`. |
| Ask, `Count::Sizes { lo, hi }` | `answer` with the first `lo` options, in option order. |
| Ask, `Count::Order` | `answer` with every option, in option order. |
| Simultaneous | `submit` with the result of `first_legal` for that participant, and the participant's last accepted counter plus 1 ([section 8.5](#85-moves)). In a `per` node, a sheet with one order for each element `e` of the participant's list: the first action in declaration order that keeps `e` as at stage `Start` of [section 7.6](#76-simultaneous), with the arguments that its `search` with `args = [e]` finds ([section 8.2](#82-domains-and-the-canonical-search)). None for a participant who already has a submission. |

The host applies the timeout move with `timeout: true`. `apply` handles it like any move, and rejects a timeout submission from a participant who already has one. In a simultaneous node, the reveal happens when the last participant without a submission gets one, whether by a choice or by a timeout. In an `ask each`, each asked seat has its own clock and its own timeout answer, and the ask closes when the last seat answers in either way.

The search in `timeout_move` runs outside every resolution and charges nothing to one. `apply` validates the timeout move as any move, before the resolution and on counters of its own ([section 8.4](#84-validating-a-move)). So the check of a timeout move never faults the match either.

## 13. Conformance testing

### 13.1 Golden histories

A golden history is a JSON file that records one match together with what a conforming engine must produce. It extends the golden tests of [architecture.md section 7](../../docs/architecture.md#7-creator-tools).

This shape is for `tic_tac_toe.kmj`. The `init` entry is the vector of [section 3.3](#33-test-vector). The other hashes and counts are left out here.

```json
{
  "golden": 1,
  "package": "<sha256 of the game package>",
  "ir_version": "0.3",
  "state_format": 1,
  "player_count": 2,
  "options": {},
  "seed": "000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f",
  "handle_key": "<64 hex digits>",
  "init": {"result": "ok", "state_hash": "5206723f8afb91315ced0fcf4d0dfe91eeaaa8cff4f08cadd42734e2696de9bb", "steps": 19, "records": "<sha256>"},
  "moves": [
    {"move": {"seq": 1, "player": 0, "move": "act", "action": "act:place", "args": [{"cell": "zone:board", "at": [1, 1]}]},
     "result": "accepted", "state_hash": "<sha256>", "steps": "<int>", "records": "<sha256>"},
    {"move": {"seq": 1, "player": 1, "move": "act", "action": "act:place", "args": [{"cell": "zone:board", "at": [0, 0]}]},
     "result": "rejected"}
  ],
  "projections": [
    {"after": 1, "viewer": 1, "sha256": "<sha256>"}
  ]
}
```

The second move repeats a sequence number that is no longer open, so the engine rejects it as stale.

- `result` is `ok`, `accepted`, `rejected`, or `fault`. A rejected move leaves the state as it was, so it has no new hash. A fault ends the file.
- `state_hash` is the hash of [section 3.2](#32-state-hash) after the call.
- `steps` is the final step counter of the call.
- `records` is the SHA-256 of the records of the call, encoded by [section 3.1](#31-encoding-rules). A record list is a `Vec` of the record enum in the order of the table in [section 11.5](#115-records-and-projected-events), each with its fields in the order listed there.
- `projections` is optional. Each entry is the SHA-256 of the RFC 8785 canonical JSON of `project(state, viewer)` after move `after`, with values in the encoding of [ir-schema.md section 14.1](ir-schema.md#141-values).
- Moves use the JSON of [ir-schema.md section 14.2](ir-schema.md#142-move-records), with piece ids.

### 13.2 Comparing two engines

1. Run `init` and every move of the file through both engines.
2. At each call, compare `result`, `state_hash`, `steps`, and `records`, in that order. For a fault, compare the fault kind as well.
3. At the first difference, decode both canonical byte strings and compare them field by field. The first differing field names the part of the state where the engines diverged: a piece, a zone, a variable slot, a cursor frame, or `exec`.
4. A difference in `steps` with equal hashes points at a charge rule ([section 4.2](#42-steps)). It matters because it decides where a resolution faults.

Comparing after every call, not only at the end, finds the first move that diverges, as the match store does when a host restores a match ([contracts.md section 4](../takuza/contracts.md#4-storage-and-recovery)).

### 13.3 Corpus

The conformance corpus holds:

- every example in [examples/](../../examples/) at every allowed player count, with histories from the fuzzer of [architecture.md section 7](../../docs/architecture.md#7-creator-tools) under several seeds,
- a rejected move of each kind: a stale sequence number, a wrong player, an illegal argument, an answer that is not an option, a timeout submission after a submission, and an id of a piece that the mover sees as a handle,
- a submission with an old counter, which the engine ignores, after a newer one,
- a candidate fault in a `where` filter, in the canonical search and in validation, with the match going on,
- an action with `after`: a move whose `after` fails, a move whose trial faults, and an accepted move, whose trial records follow its act record,
- a `draw` from an empty stack whose refill zone is empty too,
- a history that ends in each fault kind of [section 4.7](#47-rule-faults) that a game can reach,
- a simultaneous node with replacements, a rejected 21st replacement, a void submission, and a participant left out,
- histories that reach the move limit, a `turns` node that ends after a full cycle without moves, and an ask in a `turn_start` trigger.

The same corpus runs on native builds and WebAssembly builds in CI ([tech-stack.md](../../docs/decisions/tech-stack.md)).

## 14. Questions for SPEC

The first draft of this document asked SPEC.md and ir-schema.md 31 questions. They now answer all of them, and the body of this document follows the answers. Two questions came up while the answers were applied, and SPEC.md settled both. One question came up with the answers to the independent review, and SPEC.md settled it too. No question is open.

### 14.1 Resolved

| # | Question | Answer | Where |
| --- | --- | --- | --- |
| Q1 | How does the IR hold options? | `rules.options` and `OptionRef`. | [ir-schema.md 1.2](ir-schema.md#12-rules) |
| Q2 | How does the IR hold graph edges? | `ZoneDecl.edges`. | [ir-schema.md 5](ir-schema.md#5-declarations) |
| Q3 | How does a pattern name an action? | `PValue` with an `ActionRef`. | [ir-schema.md 9](ir-schema.md#9-triggers-and-event-patterns) |
| Q4 | How does the engine know that an ask's options are public? | `Ask.public_options`. | [ir-schema.md 7.2](ir-schema.md#72-ask) |
| Q5 | What is `round_number` outside `rounds`? | 0. | [SPEC.md 6.4](SPEC.md#64-built-in-names) |
| Q6 | Does `turn_number` grow before or after `turn_start`? | Before. | [SPEC.md 8.3](SPEC.md#83-turns) |
| Q7 | Is a cell a container, and what does a move into the same container do? | A cell is a container. The move raises `leave` and `enter` and keeps the reveal set. | [SPEC.md 7](SPEC.md#7-effects), [14.1](SPEC.md#141-zone-visibility) |
| Q8 | What may a rule do with a removed piece? | Read its fields. Any other use is a rule fault. | [SPEC.md 7](SPEC.md#7-effects) |
| Q9 | Where is the piece when a `leave` or `enter` condition runs? | In its new place. | [SPEC.md 10.2](SPEC.md#102-patterns) |
| Q10 | Do statements inside `if` and `match` bodies drain the queue? | Yes, every simple statement at any depth. | [SPEC.md 12.4](SPEC.md#124-resolving-a-move) |
| Q11 | What does `end turn` do outside a turn action? | Outside a turn it is `E0305`. In a `turn_start` trigger it ends the turn before the first decision. | [SPEC.md 7](SPEC.md#7-effects) |
| Q12 | What happens when a trigger asks during `setup`? | The checker rejects it (`E0402`). | [SPEC.md 5.5](SPEC.md#55-setup) |
| Q13 | What does a rule fault in an initializer or in `setup` do? | The match does not start, and the platform reports it to the creator. [Q33](#142-settled-by-the-second-answers) covers the rest of `init`. | [SPEC.md 5.5](SPEC.md#55-setup) |
| Q14 | Which collection work costs steps? | Each item of a list literal, each element that a built-in, a range, or a filter visits, the nested elements of each value that a new collection takes in, and each element of a stored value, nested ones included. | [SPEC.md 12.8](SPEC.md#128-step-limit) |
| Q15 | May early evaluation change the step count, and what does a fault in the move tree do? | No. The canonical evaluation decides the count. A fault in the check of one candidate makes that candidate not legal, in the canonical search, in the move tree, and in validation alike. | [SPEC.md 13.2](SPEC.md#132-how-each-construct-becomes-finite) |
| Q16 | Does the piece limit count live or created pieces? | Created pieces. | [SPEC.md 18](SPEC.md#18-limits) |
| Q17 | What does `shuffle` do on `slots` and spatial zones? | `slots` shuffles every slot. A spatial zone is `E0201`. | [SPEC.md 7](SPEC.md#7-effects) |
| Q18 | In which order does `lines` list lines, and what does `n < 1` give? | The order of [section 4.4](#44-built-in-functions), and an empty list. SPEC.md leaves the procedure to this document. | [SPEC.md 6.5](SPEC.md#65-built-in-functions) |
| Q19 | What does an ask do with equal options? | It keeps the first of each. | [SPEC.md 7.1](SPEC.md#71-ask) |
| Q20 | What does `random N from S` do with `N < 0`? | A rule fault. | [SPEC.md 7](SPEC.md#7-effects) |
| Q21 | How are shared ranks numbered? | 1, 1, 3. | [SPEC.md 11](SPEC.md#11-end-conditions) |
| Q22 | What does `winner` with an empty collection do? | Every player loses. | [SPEC.md 11](SPEC.md#11-end-conditions) |
| Q23 | May `skip when` read `current`? | No. | [SPEC.md 6.4](SPEC.md#64-built-in-names) |
| Q24 | May a participant submit again after a first submission? | Yes, until the node reveals. | [SPEC.md 12.2](SPEC.md#122-decision-points), [12.6](SPEC.md#126-simultaneous-resolution) |
| Q25 | Do replacements count toward the move limit? | No. A participant may replace at most 20 times in one node. | [SPEC.md 12.6](SPEC.md#126-simultaneous-resolution) |
| Q26 | Is an out-of-range store a rule fault? | No, it clamps. The example in SPEC.md is fixed. | [SPEC.md 12.10](SPEC.md#1210-rule-faults) |
| Q27 | How does a client get the handles after a shuffle, and the component of a handle? | The projected `shuffled` event carries the new piece views, and every piece view carries its component. | [ir-schema.md 14.4](ir-schema.md#144-projected-events) |
| Q28 | Does a reveal show a piece in a `count_only` zone, and who sees cell fields? | No. Cell fields are visible wherever the zone is not `count_only`. | [SPEC.md 14.1](SPEC.md#141-zone-visibility) |
| Q29 | Who receives the record of an answer? | Every viewer, with each chosen element projected for that viewer. | [SPEC.md 14.5](SPEC.md#145-decisions-in-projections) |
| Q30 | What happens when the move limit is reached while an ask waits? | The match ends in a draw at once. | [SPEC.md 18](SPEC.md#18-limits) |
| Q31 | When is the end check after an answer to an ask in a flow event trigger? | When the resumed work finishes. | [SPEC.md 12.4](SPEC.md#124-resolving-a-move) |

### 14.2 Settled by the second answers

| # | Answer | SPEC.md |
| --- | --- | --- |
| Q32 | Moving, revealing, removing, writing a field of, or reading `.location` or `.position` of a removed piece faults. Comparing, testing, binding, and storing it do not. | [section 7](SPEC.md#7-effects) |
| Q33 | A fault anywhere in `init`, including the flow before the first decision, stops the match before it starts. | [section 5.5](SPEC.md#55-setup) |

### 14.3 Settled after the review

| # | Answer | SPEC.md |
| --- | --- | --- |
| Q34 | Each candidate check has a step budget of its own, equal to the step limit, and never wider than the budget of a check around it. Running past it makes the candidate not legal. Only a resolution that runs past its own limit is a rule fault ([section 8.2](#82-domains-and-the-canonical-search)). The check of a move is a candidate check before the resolution ([section 8.4](#84-validating-a-move)). | [section 13.2](SPEC.md#132-how-each-construct-becomes-finite) |
