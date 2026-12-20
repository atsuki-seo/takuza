# Komaji execution semantics

Draft 0.2. Status: proposal. This document defines how the Takuza engine runs the IR of a Komaji game. [SPEC.md](SPEC.md) says what each construct means. This document fixes each procedure step by step, so that two engines written independently from it produce the same state bytes, the same state hashes, and the same step counts for every history.

Where this document and SPEC.md disagree, SPEC.md decides, and the difference is a bug in this document. [Section 14](#14-questions-for-spec) lists the places where SPEC.md is silent or unclear.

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
- `?` passes a rule fault to the caller. `fault(kind)` raises one. A rule fault ends the whole `apply` or `init` call ([section 9.1](#91-rollback)).
- `charge(n)` adds `n` steps to the step counter of the running call ([section 4.2](#42-steps)).
- `emit(record)` appends a record to the output of the running call ([section 11.5](#115-records-and-projected-events)).
- `raise(event, current)` raises a trigger event ([section 6.1](#61-raising-an-event)). For the flow events and `action_done`, `raise` first emits the matching record. The statements emit the records of `enter`, `leave`, `shuffled`, `revealed`, and `rolled` themselves, because those records carry piece snapshots.
- `u8`, `u32`, `u64`, and `i32` are fixed-width integers. Engine counters that cannot overflow within the limits of [SPEC.md section 18](SPEC.md#18-limits) use plain arithmetic. Every arithmetic operation that a game can drive uses checked arithmetic and faults on overflow.

### 1.2 What this document decides

This document decides the representation of the state, its encoding, the order of evaluation, the step charges, the rollback method, and every procedure for which SPEC.md gives a result but no procedure.

Some procedures need an answer to a language question that SPEC.md leaves open. This document then takes a provisional answer so that engines agree, and marks it "Provisional" with the number of its entry in section 14, such as (Q7). A provisional answer changes when SPEC.md decides the question.

### 1.3 References to declarations and nodes

The state refers to declarations by index and to other IR nodes by id.

- A declaration is referred to by its index in its IR array ([ir-schema.md section 1.2](ir-schema.md#12-rules)): enums, components, zones, variables, actions, triggers, and end clauses. An enum member is referred to by its enum index and its member index. A component field is referred to by its index in `ComponentDecl.fields`. A cell field is referred to by its index in `ZoneDecl.cell_fields`.
- Options have no IR array in ir-schema.md. This document assumes an array `rules.options` of option declarations in source order, each with a name, a type, and a default. Provisional (Q1).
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

Adjacency is the adjacency of [SPEC.md section 5.3](SPEC.md#53-zones). Grid cell `(x, y)` is adjacent to `(x ± 1, y)` and `(x, y ± 1)`. Hex cell `(q, r)` is adjacent to `(q + 1, r)`, `(q - 1, r)`, `(q, r + 1)`, `(q, r - 1)`, `(q + 1, r - 1)`, and `(q - 1, r + 1)`. Only cells inside the zone count. A graph node is adjacent to the nodes that share an `edge` line with it. ir-schema.md has no field for graph edges. This document assumes `ZoneDecl.edges`, a list of member id pairs. Provisional (Q2). The adjacency list of a cell is sorted by cell index and has no duplicates.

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
    options: Vec<Value>,         // one per option, in rules.options order
    status: Status,
    rng: Rng,
    last_seq: u32,               // the sequence number of the newest decision, 0 before the first
    move_count: u32,             // accepted moves
    turn_number: i32,
    flow_done: bool,
    pieces: Vec<Piece>,          // index = piece id
    zones: Vec<Zone>,            // canonical zone instance order
    vars: Vec<Value>,            // canonical variable slot order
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
}
enum DrawReason { Clause, FlowFinished, MoveLimit }

struct Piece {
    comp: u32,
    removed: bool,
    fields: Vec<Value>,          // every field, in ComponentDecl.fields order
    reveal: Vec<u32>,            // the reveal set, seats ascending
    epoch: u32,                  // handle epoch, section 11.3
}

enum Zone {
    Stack(Vec<u32>),             // piece ids, bottom first
    Set(Vec<u32>),               // piece ids, arrival order
    Slots(Vec<Option<u32>>),     // exactly N entries, slot 0 first
    Spatial(Vec<Cell>),          // every cell, canonical order
}
struct Cell { pieces: Vec<u32>, fields: Vec<Value> }   // pieces bottom first, fields in cell_fields order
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
    Simultaneous { node: String, stage: SimStage, participants: Vec<u32>,
                   subs: Vec<Option<Submission>>, i: u32 },
}
enum PhaseStage { Start, Body, End }
enum LoopStage { Start, Next, Body }
enum UntilStage { Check, Body }
enum DoStage { Start, After }
enum TurnsStage { Start, Position, Started, Choose, Await { seq: u32 }, Body { action: u32 }, Done, End, Ended }
struct Turn { limit: Option<i32>, done: i32, end_turn: bool, moved: bool }
enum SimStage { Start, Collect { seq: u32 }, Resolve, Body, Done }
struct Submission { action: u32, args: Vec<Value> }
```

A new flow frame starts with stage `Start` (or `Check` for `RepeatUntil`), every number at 0, every list empty, and `turn` absent.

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

struct Waiting { ask: String, seq: u32, player: u32, options: Vec<Value>, count: Count }
enum Count { One, Sizes { lo: u32, hi: u32 } }
```

The continuation JSON of [ir-schema.md section 14.3](ir-schema.md#143-continuation-frames) is a view of `Exec` for logs and traces. The state record above is the form that engines store and hash.

### 2.3 Piece ids

Piece ids count from 0 in the order of creation. `put` creates pieces ([section 5.3](#53-statements)). Ids are never reused. A removed piece keeps its record with `removed = true`, its fields, and its epoch, and leaves its container. Its reveal set is cleared.

The piece limit of [SPEC.md section 18](SPEC.md#18-limits) counts created pieces: creating the piece with id 10,000 is a rule fault. Provisional (Q16).

### 2.4 Values derived from the state

These values are functions of the state. They are not stored.

- **The container of a piece** is the zone instance that lists its id, together with the cell for a spatial zone. Engines may keep an index from id to container. The index is not part of the state.
- **`current`** is `current_of(state)`: the `current` of the top frame of `exec` when a frame exists. Otherwise it is the seat of the running turn when the top cursor frame is a `Turns` frame with a turn. Otherwise it is absent.
- **`round_number`** is `i` of the innermost `Rounds` frame on the cursor. With no such frame it is 0. Provisional (Q5).
- **The decision** is `decision(state)` ([section 8.1](#81-the-current-decision)).
- **The seed hash** is the SHA-256 of `rng.key`.

### 2.5 Data outside the state

These belong to one call of `init` or `apply` and are not part of the state:

- the step counter,
- the output records ([section 11.5](#115-records-and-projected-events)),
- the diagnostics, such as clamp records ([section 4.6](#46-stores-and-clamping)),
- the flag `resumed`, which is true during an `apply` of an answer ([section 7.2](#72-advance)).

The handle key belongs to the match host and never enters the state ([PLATFORM.md section 3](PLATFORM.md#3-the-engine-library)).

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

Every list in the state has one defined order, given with its field in [section 2.2](#22-the-state-record). Engines must not use hash-ordered maps for any of them ([TECH_STACK.md](TECH_STACK.md)).

### 3.2 State hash

The state hash is the SHA-256 of the canonical bytes, written as 64 lowercase hex digits. The bytes start with the format version, so a change of format changes every hash.

The state holds the random stream key, so the hash depends on the seed. [SPEC.md section 12.1](SPEC.md#121-state) forbids sending a state hash to a client before the match ends.

### 3.3 Test vector

The initial state of `tic_tac_toe.kmj` for 2 players, with the IR ids of [ir-schema.md section 1.3](ir-schema.md#13-skeleton) and the seed `00 01 02 ... 1f`, is this record:

- `format` 1, `player_count` 2, no options, `Running`, the key, position 0,
- `last_seq` 1, `move_count` 0, `turn_number` 1, `flow_done` false, no pieces,
- one zone, `Spatial` with 9 empty cells without fields, no variables,
- cursor `[Root { next: 1 }, Turns { node: "f1", stage: Await { seq: 1 }, seat: 0, idle: 0, positions: 0, turn: Some(Turn { limit: Some(1), done: 0, end_turn: false, moved: false }) }]`,
- an empty `exec`.

Its canonical bytes are 213 bytes long, and its state hash is:

```
8146b010785bd240cbbc448b418d21e17de90f9242be77fae7121795def74d29
```

The bytes come from a Python encoder that follows [section 3.1](#31-encoding-rules) field by field. After the key, they read `0000000000000000` (position), `00000001` (`last_seq`), `00000000`, `00000001`, `00`, `00000000` (no pieces), `00000001 03 00000009` and nine empty cells of 8 zero bytes each, `00000000` (no variables), then the cursor `00000002 00 00000001 05 00000002 6631 04 00000001 00000000 00000000 00000000 01 01 00000001 00000000 00 00`, then `00000000 00000000 00` for `exec`.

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

Each call of `init` and `apply` has one step counter that starts at 0. It is one resolution of [SPEC.md section 12.8](SPEC.md#128-step-limit). The counter grows in three ways.

1. **Node charge.** 1 step each time the evaluator starts an expression node, and 1 step each time the statement machine starts a statement ([section 5.2](#52-the-statement-loop)). A `Lambda` is not an expression and costs nothing itself. Its body costs its nodes each time it runs. A `Block` costs nothing.
2. **Element charge.** The nodes and statements in the tables below charge for each element they produce, test, or process. This is how this document reads "each element a built-in visits" in SPEC.md: every operation over a collection that the engine provides is a built-in. Provisional (Q14).
3. **Search charge.** The search for a legal move and the validation of a move charge as [section 8.2](#82-domains-and-the-canonical-search) defines.

After every charge, if the counter exceeds the limit (the header's `max_steps`, or 100,000), the call raises the fault `StepLimit`. The engine adds an element charge before it builds the collection, so a huge range faults before it is built.

Element charges of expression nodes:

| Node | Extra steps |
| --- | --- |
| `Range` | The number of integers in the result. |
| `Elements` | The number of elements in the result. |
| `Filter` | The number of source elements tested. |
| `ToSet` | The number of source elements. |
| `MapFill` | The number of keys. |
| `Member` `pieces`, `cells` | The number of elements in the result. |
| `Bin` `in`, `not_in` | The number of elements compared ([section 4.3](#43-expression-nodes)). |
| `Bin` `==`, `!=` on lists, sets, or maps | The sum of the sizes of both operands. |
| `BCall` | The visits in [section 4.4](#44-built-in-functions). |

Element charges of statements are in [section 5.3](#53-statements). Raising an event and testing trigger patterns cost nothing. The nodes of a trigger's `when` condition cost their node charges.

### 4.3 Expression nodes

| Node | Evaluation |
| --- | --- |
| `IntLit`, `BoolLit`, `NoneLit` | The literal. |
| `ListLit` | Each item in order. The result is a `List`, or a `Set` built by adding each item in order when the node type is a set. |
| `Local` | The bound value ([section 4.1](#41-the-evaluator)). |
| `Name` | `players`: `List` of `Player(0)` to `Player(n - 1)`. `player_count`: `Int`. `current`: `current_of(state)`, and the fault `NoCurrent` when it is absent, which a checked document never reaches. `turn_number`, `round_number`, `flow_done`: the values of [section 2.4](#24-values-derived-from-the-state). |
| `ZoneRef` | `Zone` of the global instance. |
| `VarRef` | The value of the global variable slot. A reference to an option reads `options` (Q1). |
| `PlayerZone`, `PlayerVar` | Evaluate `player`. With `opt` and a `None` player, the result is `None`. Otherwise the zone instance or the variable slot of that seat. |
| `EnumRef` | `Enum` of the member. |
| `EnumAll` | `List` of every member in order. |
| `PhaseRef` | `Phase` of the name. |
| `Field` | Evaluate `obj`. With `opt` and `None`, the result is `None`. On a piece, the field value. On a cell, the cell field value. On an enum member, the member's data value ([section 9.3](#93-init)). |
| `Member` | See the member table below. |
| `Index` | Evaluate `obj`, then `args` in order. See the index table below. |
| `Bin` `and` | Evaluate `l`. If it is false, the result is false and `r` is not evaluated. Otherwise the result is `r`. |
| `Bin` `or` | Evaluate `l`. If it is true, the result is true and `r` is not evaluated. Otherwise the result is `r`. |
| `Bin` `==`, `!=` | Evaluate `l`, then `r`. Equality of [section 2.1](#21-values). |
| `Bin` `<`, `<=`, `>`, `>=` | Integer comparison. |
| `Bin` `in`, `not_in` | Evaluate `l`, then `r`. Compare `l` with each element of `r` in collection order and stop at the first equal one. The number of comparisons is the element charge. |
| `Bin` `+`, `-`, `*`, `//`, `%` | Checked `i32` arithmetic ([section 4.5](#45-integers)). |
| `Not` | Boolean negation. |
| `Neg` | Checked negation. |
| `Is` | True when the value is a piece of the component. `None` gives false. |
| `Range` | Evaluate `lo`, then `hi`. The `List` of integers from `lo` to `hi` ascending, empty when `hi < lo`. |
| `Cond` | Evaluate `cond`, then only the chosen branch. |
| `Filter` | Evaluate `src`. For each element in order, charge 1, bind the lambda parameter to it, and evaluate the body. The result is the `List` of the elements whose body gave true. |
| `Elements` | A container zone gives its pieces in zone order: a stack bottom first, a set in arrival order, slots in slot order without empty slots. A spatial zone gives its cells in canonical order. A cell gives its pieces bottom first. The result is a `List`. |
| `ToSet` | A `Set` built by adding each element in order. Duplicates after the first are dropped. |
| `MapFill` | Evaluate `value` once. A `Map` with that value at every key. |
| `Call` | Evaluate the arguments in order. Push one lambda binding per parameter, evaluate the body, and pop them. The current player stays the same. |
| `BCall` | [Section 4.4](#44-built-in-functions). |

Members:

| Object | Member | Result |
| --- | --- | --- |
| piece | `location` | `Zone` of its container. The fault `Removed` for a removed piece. Provisional (Q8). |
| piece | `position` | `Cell` when its container is a cell, otherwise `None`. The fault `Removed` for a removed piece (Q8). |
| cell | `pieces` | `List` of its pieces, bottom first. |
| cell | `count`, `empty`, `top` | The piece count, whether it is 0, and the top piece or `None`. |
| cell | `location` | `Zone` of its zone instance. |
| cell | `x`, `y`, `q`, `r`, `node` | The coordinates of [section 1.4](#14-seats-zone-instances-and-cells). `node` is an `Enum`. |
| zone | `count`, `empty` | The number of pieces, on all cells for a spatial zone, and whether it is 0. |
| zone | `pieces` | `List` of all pieces in zone order. For a spatial zone, the pieces of each cell in cell order. |
| zone | `cells` | `List` of all cells in canonical order. |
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

The collection argument of a built-in is evaluated first, in the enclosing scope. A lambda argument runs once per visited element, with its parameter bound to the element. Other arguments are evaluated in order before any element is visited. `default` of `max_of` and `min_of` is evaluated only when the collection is empty.

| Function | Result | Visits |
| --- | --- | --- |
| `count(S)`, `any(S)` | The count, or whether it is above 0. | 0 |
| `count(S, P)` | The number of elements for which `P` is true. | `S.count` |
| `any(S, P)` | Stops at the first element for which `P` is true. | Elements up to and including that one, or `S.count` |
| `all(S, P)` | Stops at the first element for which `P` is false. True for an empty `S`. | Elements up to and including that one, or `S.count` |
| `sum(S, f)` | Checked sum in order, starting at 0. Any overflow of a partial sum is the fault `Overflow`. | `S.count` |
| `max_of(S, f)`, `min_of(S, f)` | The largest or smallest `f`. Empty `S`: `default`, or the fault `Empty` without one. | `S.count` |
| `max_by(S, f)`, `min_by(S, f)` | The first element with the largest or smallest `f`. Empty `S`: the fault `Empty`. | `S.count` |
| `first(S)`, `last(S)` | The first or last element. Empty `S`: the fault `Empty`. | 0 |
| `sort_by(S, f)` | Evaluates `f` once per element in order, then sorts stably by ascending key. | `S.count` |
| `subsets(S, a..b)` | Every sub-list with a size from `max(a, 0)` to `min(b, S.count)`. By ascending size, then by the positions in `S` in lexicographic order. The second argument is a `Range` node. The engine evaluates its bounds and charges the node, but builds no list. | The sum of the sizes of the produced sub-lists |
| `min(a, b)`, `max(a, b)` | Integer minimum and maximum. | 0 |
| `abs(a)` | Checked absolute value. `abs` of `-2147483648` is the fault `Overflow`. | 0 |
| `others(p)` | Seats `p + 1` to `n - 1`, then `0` to `p - 1`. | `n - 1` |
| `left_of(p)`, `right_of(p)` | Seat `(p + 1) mod n` and seat `(p + n - 1) mod n`. | 0 |
| `adjacent(c)` | The adjacency list of `c` ([section 1.4](#14-seats-zone-instances-and-cells)). | The number of cells returned |
| `lines(z, n)` | See below. | `n` times the number of lines |
| `groups(S)` | See below. | `S.count` plus the sum of the adjacency list sizes of the cells of `S` |
| `connected(a, b, S)` | Whether `a` and `b` are in one group of `groups(S)`. The fault `CellArgs` when `a` or `b` is not in `S`. | As `groups(S)` |
| `distance(a, b)` | Grid: `abs(dx) + abs(dy)`. Hex: `(abs(dq) + abs(dr) + abs(dq + dr)) / 2`. The fault `CellArgs` when the cells are in different zone instances. | 0 |
| `bottom(z)` | `Bottom` of the zone instance. | 0 |

`lines(z, n)` lists lines by start cell in canonical order. For each start cell, it tries the directions in this order and emits the line when all `n` cells exist. Grid directions as `(dx, dy)`: `(1, 0)`, `(0, 1)`, `(1, 1)`, `(-1, 1)`. Hex directions as `(dq, dr)`: `(1, 0)`, `(0, 1)`, `(-1, 1)`. Each line lists its cells from the start cell along the direction. Each direction moves forward in canonical order, so every line appears once. `n < 1` gives an empty list. Provisional (Q18).

`groups(S)` drops duplicate cells, then splits the cells into groups that are connected through adjacent cells of `S`. Each group lists its cells by ascending index. Groups are ordered by the index of their first cell. Cells of more than one zone instance are the fault `CellArgs`.

### 4.5 Integers

`int` is `i32` ([SPEC.md section 4.1](SPEC.md#41-primitive-types)). `+`, `-`, `*`, and unary `-` fault with `Overflow` when the exact result is outside `i32`.

`a // b` is the floor of the exact quotient, and `a % b` is `a - b * (a // b)`, which takes the sign of `b`. `b == 0` is the fault `DivZero`. `-2147483648 // -1` is the fault `Overflow`, and `-2147483648 % -1` is 0.

### 4.6 Stores and clamping

A store writes a value into a place with a declared type. These are the stores:

- a `Set` statement, into a variable slot, a variable field of a piece, a cell field, or a map entry,
- a variable initializer,
- the field values and defaults of `put`,
- a cell field initializer.

Every store passes the value through `coerce` with the declared type of the place.

```rust
fn coerce(t: &Type, v: Value, node: &str, out: &mut Diagnostics) -> Value {
    match (t, v) {
        (Type::Range(a, b), Value::Int(x)) => {
            let y = x.clamp(*a, *b);
            if y != x { out.push(Clamp { node: node.into(), value: x, stored: y }) }
            Value::Int(y)
        }
        (Type::Opt(u), Value::None) => Value::None,
        (Type::Opt(u), v) => coerce(u, v, node, out),
        (Type::List(u), Value::List(xs)) => Value::List(xs.into_iter().map(|x| coerce(u, x, node, out)).collect()),
        (Type::Set(u), Value::Set(xs)) => set_from(xs.into_iter().map(|x| coerce(u, x, node, out))),
        (Type::Map(_, u), Value::Map(xs)) => Value::Map(xs.into_iter().map(|x| coerce(u, x, node, out)).collect()),
        (_, v) => v,
    }
}
```

`set_from` adds the elements in order and drops duplicates, because two elements can clamp to the same value. `node` is the id of the store node: the `Set` or `Put` statement, the `VarDecl`, or the `ZoneDecl`. The diagnostics are an output of the call ([section 2.5](#25-data-outside-the-state)). They do not change the state or its hash.

`set x += e` and `set x -= e` compute the new value with checked `i32` arithmetic first, then clamp. So `coins: 0..99` at 97 with `+= 5` computes 102 and stores 99. An `i32` overflow in that computation is still the fault `Overflow`.

Binding a local, passing an argument, and binding a lambda parameter are not stores.

A store never faults for being out of range. [SPEC.md section 12.10](SPEC.md#1210-rule-faults) still names an out-of-range assignment as a fault, which predates draft 0.2 (Q26).

### 4.7 Rule faults

A rule fault has a kind. These are all the kinds.

| Kind | Condition |
| --- | --- |
| `Overflow` | An `i32` result is out of range ([section 4.5](#45-integers)), in arithmetic, `abs`, `sum`, a `rolled` total, a `turn_number` or round counter. |
| `DivZero` | `//` or `%` by zero. |
| `Index` | A list index, slot number, grid or hex coordinate, or range-typed map key outside its collection. |
| `Empty` | `first`, `last`, `max_by`, `min_by` of an empty collection, or `max_of`, `min_of` of one without `default`. |
| `CellArgs` | `connected` with `a` or `b` outside `S`, `distance` or `groups` across zone instances. |
| `SlotsFull` | A piece enters a `slots` zone with no empty slot. |
| `NoAnswer` | An ask has no valid answer ([section 5.5](#55-asks)). |
| `RandomCount` | `random N from S` with `N > S.count`, or `N < 0` (Q20). |
| `StepLimit` | The step counter exceeds the limit. |
| `PieceLimit` | A `put` would create the piece with id 10,000 (Q16). |
| `Removed` | A removed piece is moved, revealed, removed again, written, or asked for its `location` or `position` (Q8). |
| `SetupAsk` | An ask is reached during `init` (Q12). |
| `Shuffle` | `shuffle` of a spatial zone (Q17). |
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

Each statement costs its node charge of 1 when it starts, plus the expression charges of what it evaluates, plus the element charge given here.

**`Let`.** Evaluate `value`. Bind it.

**`Set`.** Evaluate the target as a place, then `value`. A place is a global variable slot (`VarRef`), a per-player slot (`PlayerVar`, evaluating `player`), a piece field or cell field (`Field`, evaluating `obj`), or a map entry (`Index` with mode `map`, evaluating `obj` as a place and then the key). Then apply `op` ([ir-schema.md section 7.1](ir-schema.md#71-set-operators)).

| `op` | Effect | Element charge |
| --- | --- | --- |
| `assign` | Store the value. | 0 |
| `add`, `sub` | Store `old + v` or `old - v`, computed with checked arithmetic. | 0 |
| `insert` | Add the element at the end if the set does not hold it. | 0 |
| `insert_all` | `insert` each element in order. | Elements of the value |
| `delete` | Remove the element if the set holds it. Missing elements are no error. | 0 |
| `delete_all` | `delete` each element in order. | Elements of the value |
| `append` | Add the element at the end of the list. | 0 |

The new value goes through `coerce` ([section 4.6](#46-stores-and-clamping)). For `insert` and `append`, the element is coerced to the element type first. Writing a field of a removed piece is the fault `Removed` (Q8).

**`Move`.** Evaluate `item`, then `to`. If `item` is a piece, move it. If it is a collection, move each piece in collection order. Each piece is one `relocate` ([section 5.4](#54-moving-a-piece)). Element charge: the number of pieces.

**`Put`.** Evaluate `n`, then each given field value in `Put.fields` order, then the default of each other field in `ComponentDecl.fields` order, then `to`. Each value goes through `coerce` with the field type. Then create `max(n, 0)` pieces, one at a time. Creating the piece with id 10,000 is the fault `PieceLimit`. Each new piece takes the next id, `removed = false`, the field values, an empty reveal set, and epoch 0. It enters the destination as in [section 5.4](#54-moving-a-piece), without a leave. Then `emit(Enter { created: true, .. })` and `raise(enter(piece, zone))`. Element charge: the number of pieces.

**`Draw`.** Evaluate `n`, then `from`, then `to`.

```rust
for _ in 0..max(n, 0) {
    if zone_is_empty(z) {
        if let Some(r) = refill_zone(z) {             // the same player's zone when both are per-player
            for p in zone_pieces(r) {                 // a snapshot, in zone order
                relocate(s, cx, p, Dest::Zone(z))?;   // pushes onto the top of z
                cx.charge(1)?;
            }
            shuffle_zone(s, cx, z)?;                  // charges its own count
        }
        if zone_is_empty(z) { break }
    }
    relocate(s, cx, stack_top(z), d)?;
    cx.charge(1)?;
}
```

**`Shuffle`.** Evaluate `zone`. Run `shuffle_zone`.

```rust
fn shuffle_zone(s: &mut State, cx: &mut Cx, z: ZoneInst) -> Result<(), Fault> {
    let entries = match zone(z) {
        Zone::Stack(v) | Zone::Set(v) => v,      // position 0 is the bottom or the first arrival
        Zone::Slots(v) => v,                     // all N entries, empty ones included (Q17)
        Zone::Spatial(_) => return fault(Shuffle),
    };
    cx.charge(entries.len())?;
    for i in (1..entries.len()).rev() {
        let j = uniform(s, i as u64 + 1)?;
        entries.swap(i, j as usize);
    }
    for p in pieces_of(z) { piece(p).reveal.clear(); piece(p).epoch += 1 }
    emit(Shuffled { zone: z, pieces: snaps_in_zone_order(z) });
    raise(shuffled(z), current);
    Ok(())
}
```

**`Roll`.** Evaluate `dice`. Let `k = sides`. Draw `1 + uniform(k)` for each of `max(dice, 0)` dice, in order. The total is the checked sum. When the binder type is `int`, bind the first value. Otherwise bind the `List` of values. Then `emit(Rolled { total, values })` and `raise(rolled(total))`. Element charge: the number of dice.

**`Random`.** Evaluate `n`, then `from`. Run [section 10.2](#102-uniform-shuffle-roll-and-random). When the binder type is a list, bind the `List` of chosen elements. Otherwise bind the one element. No record and no event. Element charge: `from.count`.

**`Ask`.** [Section 5.5](#55-asks).

**`Reveal`.** Evaluate `item`, then `to`. For each piece in order, and for each player in order: add the seat to the reveal set, keeping it ascending and without duplicates, then `emit(Revealed { .. })` and `raise(revealed(piece, player))`. The event is raised even when the seat was already in the set. Element charge: the number of piece and player pairs.

**`Remove`.** Evaluate `item`. For each piece in order: take its snapshot, take it out of its container, clear its reveal set, set `removed = true`, then `emit(Leave { removed: true, .. })` and `raise(leave(piece, zone))`. Element charge: the number of pieces.

**`EndTurn`.** If the top cursor frame is a `Turns` frame with a turn, set `end_turn = true`. Otherwise do nothing. Provisional (Q11).

**`If`.** Evaluate each branch condition in order until one is true, and push a frame for its body. If none is true and `else` exists, push a frame for it.

**`ForEach`.** Evaluate `src`. This list is the snapshot. If it is empty, the statement is done. Otherwise push a frame for the body with the first element bound and `each = Some(Each { stmt, remaining })` holding the rest.

**`Match`.** Evaluate `subject`. Push a frame for the first case whose members hold it, or for `else`.

**`CallProc`.** Evaluate the arguments in order. Push a frame for the procedure body with each parameter bound.

### 5.4 Moving a piece

`relocate` moves one existing piece. `Move`, `Draw`, and the refill in `Draw` use it.

```rust
fn relocate(s: &mut State, cx: &mut Cx, id: u32, dest: Dest) -> Result<(), Fault> {
    if piece(id).removed { return fault(Removed) }        // Q8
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
        piece(id).reveal.clear();
        piece(id).epoch += 1;
    }
    let enter_snap = snap(id, to);
    emit(Leave { piece: leave_snap, removed: false, .. });
    raise(leave(id, from.zone), current);
    emit(Enter { piece: enter_snap, created: false, .. });
    raise(enter(id, to.zone), current);
    Ok(())
}
```

- The container of a piece in a container zone is the zone instance. The container of a piece in a spatial zone is its cell. Provisional (Q7).
- A move into the same container still takes the piece out and puts it back. A stack receives it on top again, a set at the end, and `slots` in the lowest empty slot. The reveal set and the epoch stay.
- The piece reaches its destination before either event is raised. Both `when` conditions see the piece in the destination. Provisional (Q9).
- The `zone` parameter of `leave` and `enter` is the zone instance, also for a spatial zone.

### 5.5 Asks

```rust
fn exec_ask(s: &mut State, cx: &mut Cx, a: &Ask) -> Result<(), Fault> {
    let player = eval(&a.player)?;
    let (lo, hi) = match a.pick.count {                 // evaluated in field order
        One => (1, 1),
        Exact(n) => { let n = eval(n)?; (n, n) }
        Range(lo, hi) => (eval(lo)?, eval(hi)?),
        UpTo(n) => (0, eval(n)?),
    };
    let options = dedupe(eval(&a.pick.from)?);          // keep the first of equal elements (Q19)
    cx.charge(options.len())?;
    let m = options.len() as i64;
    let (lo, hi) = (max(lo as i64, 0), min(hi as i64, m));
    if lo > hi { return fault(NoAnswer) }               // for pick 1 this means m == 0
    let count = if a.pick.count == One { Count::One } else { Count::Sizes { lo, hi } };
    let unique = match count {
        Count::One => m == 1,
        Count::Sizes { lo, hi } => lo == hi && (lo == 0 || lo == m),
    };
    if unique && a.public_options {                     // Q4
        let choice = only_answer(&options, count);      // the element, [], or every option
        bind(&a.bind, choice.clone());
        emit(Answer { player, ask: a.id.clone(), choice, auto: true });
        return Ok(());
    }
    let seq = new_seq(s);
    s.exec.waiting = Some(Waiting { ask: a.id.clone(), seq, player, options, count });
    Ok(())
}
```

- The number of valid answers is `m` for `pick 1`, and the sum of `C(m, k)` for `k` from `lo` to `hi` otherwise. It is exactly 1 in the cases `unique` names.
- `public_options` is the checker's proof that the option set and the count read only public data ([SPEC.md section 7.1](SPEC.md#71-ask)). ir-schema.md has no field for it. Provisional (Q4).
- The waiting ask keeps the evaluated options, so the answer is checked against them without evaluating anything again. Nothing runs between the suspension and the answer, so the state they were computed from does not change.
- An ask reached during `init` is the fault `SetupAsk` (Q12).

When the answer arrives, [section 9.2](#92-the-procedure) binds it to `a.bind` in the top frame, clears `waiting`, and continues the statement loop. The top frame's `next` already points past the ask.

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
| `PValue` | A value equal to the `EnumRef` or `PhaseRef`. An action name has no pattern node in ir-schema.md (Q3). |

The `when` condition is evaluated at the raise, with the pattern bindings and the `current` of the raise. Its node charges count. A fault in it is a rule fault.

The `current` of an event is the `current` of the frame whose statement raised it. Flow events take the `current` that [section 7](#7-flow) gives them.

### 6.2 Drain points

The queue drains by one rule in the statement loop: **before every statement, and before the loop returns, if no trigger is running and the queue is not empty, the first entry starts.** An entry starts by popping it from the front of the queue and pushing a frame for the trigger body, with its bindings and its `current`. The body runs to completion, and its own events join the end of the queue. When its frame is popped, no trigger is running, so the next entry starts.

This rule gives every drain point of SPEC.md section 12.4:

- After each statement of an action body, a `do` block, `setup`, or a procedure called from them, at every nesting depth. Statements inside `if` and `match` bodies drain like statements inside loop bodies. Provisional (Q10).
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

**End check after an answer.** [SPEC.md section 12.4](SPEC.md#124-resolving-a-move) checks the end clauses after every move resolves. For an answer, the resolution is done when the resumed work empties `exec`. If the next stage of the flow is itself an end check, or is an action body that will raise `action_done` and then check, the extra check is skipped. `next_step_checks(s)` is true when the top cursor frame is `Turns` at stage `Body` or `Ended`, `Simultaneous` at stage `Body`, or `Do` at stage `After`. In the other cases, such as an ask in a `turn_start` or `phase_start` trigger, the engine checks the end clauses at once (Q31).

### 7.3 Container nodes

**Root.** If `step_body` pushes a child, continue. Otherwise pop the frame. The flow is finished when the cursor is empty ([section 7.2](#72-advance)).

**Phase.**

| Stage | Step |
| --- | --- |
| `Start` | Set stage `Body`. `raise(phase_start(name), None)`. |
| `Body` | `step_body`. When the body is finished, set stage `End` and `raise(phase_end(name), None)`. |
| `End` | Pop. |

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
| `Position` | 1. If `once` and `positions == n`, pop. 2. If `until` exists, evaluate it with no current player. If true, pop. 3. If `skip` exists, apply it to `Player(seat)` with no current player (Q23). If true, `idle += 1`, `positions += 1`, `seat = step(seat)`, and if `idle == n`, pop. Stay at `Position`. 4. Otherwise start a turn: `turn = Some(Turn::default())`, checked `turn_number += 1`, stage `Started`, and `raise(turn_start(seat), Some(seat))`. |
| `Started` | If `actions` exists, evaluate it with current `seat` and set `limit`. Set stage `Choose`. |
| `Choose` | If `end_turn` is set, or `limit` is set and `done >= limit`, set stage `End`. Otherwise search for the first legal move of the turn ([section 8.2](#82-domains-and-the-canonical-search)). If none exists, `emit(NoLegalMove { p: seat })` and set stage `End`. Otherwise set stage `Await { seq: new_seq(s) }` and return `Stop::Decision`. |
| `Await` | Only `apply` leaves this stage ([section 9.2](#92-the-procedure)). |
| `Body { action }` | The action body has finished. Set stage `Done`. `raise(action_done(action, seat), Some(seat))`. |
| `Done` | `done += 1`, `moved = true`. `end_check`. Set stage `Choose`. |
| `End` | Set stage `Ended`. `raise(turn_end(seat), Some(seat))`. |
| `Ended` | `end_check`. If `moved`, `idle = 0`, otherwise `idle += 1`. `positions += 1`, `seat = step(seat)`, `turn = None`, stage `Position`. If `idle == n`, pop. |

- `turn_number` grows before `turn_start` is raised, so triggers on `turn_start` read 1 during the first turn. SPEC.md lists the event first. Provisional (Q6).
- `until` is evaluated before `skip` at every position, also for a player who will be skipped.
- A turn with a move is a turn in which at least one move was applied. `idle` counts consecutive positions whose player was skipped or made no move. When it reaches `n`, a full cycle passed without a move, and the node finishes ([SPEC.md section 8.2](SPEC.md#82-turn-order)).
- With `once`, the node visits exactly `n` positions, skipped ones included.
- The current player is `seat` from the raise of `turn_start` until the frame leaves `Ended`.
- A turn without `actions` lasts until `end turn` or until the player has no legal move ([SPEC.md section 8.3](SPEC.md#83-turns)).
- Without `allow`, the turn offers every action that is not simultaneous, in declaration order.

### 7.6 Simultaneous

| Stage | Step |
| --- | --- |
| `Start` | Evaluate `for` with no current player. Drop duplicate players and sort by seat. For each player in seat order, search for a first legal move among the actions of the node in declaration order, with that player current. A player with none is left out: `emit(LeftOut { p })`. If nobody is left, pop. Otherwise set `participants`, set `subs` to one `None` per participant, set stage `Collect { seq: new_seq(s) }`, and return `Stop::Decision`. |
| `Collect` | Only `apply` leaves this stage. |
| `Resolve` | If `i == participants.len()`, pop. Otherwise validate `subs[i]` against the state now, with `participants[i]` current ([section 8.4](#84-validating-a-move)). If it is not legal, `emit(Void { .. })` and `i += 1`. If it is legal, push a frame for the action body with the parameters bound and current `participants[i]`, and set stage `Body`. |
| `Body` | Set stage `Done`. `raise(action_done(action, p), Some(p))` for the submission at `i`. |
| `Done` | `end_check`. `i += 1`. Set stage `Resolve`. |

`apply` stores each submission at stage `Collect`. Every participant may submit again until the reveal, and the new submission replaces the old one (Q24). When every participant has one, `apply` emits one `SubmissionShown` record per participant in seat order, sets `i = 0`, and sets stage `Resolve` ([section 9.2](#92-the-procedure)). Resolution therefore runs in seat order from seat 0 ([SPEC.md section 12.6](SPEC.md#126-simultaneous-resolution)). A void submission raises no `action_done` and gets no end check.

### 7.7 End checks

```rust
fn end_check(s: &mut State, cx: &mut Cx) -> Result<(), Fault> {
    for (k, e) in ends().enumerate() {
        if eval(&e.when, no_current)?.as_bool() {
            let kind = match &e.outcome {
                Winner(who) => Winners(sorted_unique_seats(eval(who, no_current)?)),
                Draw => Draw(Clause),
                Rank(keys) => Ranks(rank(keys)?),
            };
            finish(s, Outcome { clause: Some(k), kind });
            return Ok(());
        }
    }
    Ok(())
}
```

`rank` evaluates every key for seat 0, then every key for seat 1, and so on. Key tuples compare lexicographically, larger first. The rank of a seat is 1 plus the number of seats with a strictly larger tuple, so equal tuples share a rank and the next rank skips: 1, 1, 3. Provisional (Q21). `winner` with an empty collection gives `Winners([])` (Q22).

`finish` sets `status = Finished(outcome)` and emits `Finished`. The cursor and `exec` keep whatever they hold. `exec` is always empty at an end check.

End checks happen at exactly these points: `Turns` stages `Done` and `Ended`, `Simultaneous` stage `Done`, `Do` stage `After`, the finished flow, and the end check after an answer ([section 7.2](#72-advance)).

## 8. Decisions and moves

### 8.1 The current decision

```rust
fn decision(s: &State) -> DecisionOrResult {
    if let Finished(o) = &s.status { return Result(o) }
    if let Some(w) = &s.exec.waiting { return Ask { seq: w.seq, player: w.player, ask: w.ask } }
    match s.cursor.last() {
        Some(Turns { stage: Await { seq }, seat, .. }) => Turn { seq, player: seat },
        Some(Simultaneous { stage: Collect { seq }, participants, subs, .. }) =>
            Simultaneous { seq, participants, submitted: seats_with_some(subs) },
        _ => unreachable!(),
    }
}
```

After `init` or `apply` returns a running state, exactly one of these cases holds.

`new_seq(s)` adds 1 to `last_seq` and returns it. The first decision of a match has sequence number 1. Every turn decision and every suspended ask gets a new number. A simultaneous node gets one number for its whole collection, and every submission and replacement answers that number ([ir-schema.md section 14.2](ir-schema.md#142-move-records)). An automatic answer gets no number.

### 8.2 Domains and the canonical search

The domain of an action parameter is split into a source and a filter. If `Binder.domain` is a `Filter` node, the source is its `src` and the filter is its `pred`. Otherwise the source is the whole domain and there is no filter. While the filter runs, the parameter's own binder is bound to the candidate as well, because a parameter's name refers to the candidate inside its own domain ([SPEC.md section 9](SPEC.md#9-actions)).

Two kinds of source produce their elements lazily during a search:

- a `Range` node: charge 1 for the node, evaluate `lo` and `hi`, then produce the integers in order, charging 1 for each,
- a `BCall` of `subsets`: charge 1 for the `BCall` and 1 for its `Range` argument, evaluate the collection and the bounds, then produce the sub-lists in canonical order, charging the size of each.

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
        return Ok(match &action(a).when { Some(w) => eval(w, args, p)?.as_bool(), None => true });
    }
    let (src, pred) = split_domain(&params[args.len()]);
    if pred.is_some() { cx.charge(1)? }                   // the Filter node
    for v in candidates(src, args, p, cx)? {              // lazy for Range and subsets
        if let Some(f) = pred {
            cx.charge(1)?;                                // the element charge of Filter
            if !eval_lambda(f, &v, args, p)?.as_bool() { continue }
        }
        args.push(v);
        if search(s, cx, a, p, args)? { return Ok(true) }
        args.pop();
    }
    Ok(false)
}
```

The search runs with `p` as the current player. During a resolution, every search this document calls for charges its steps to the resolution, and a fault inside it is a rule fault of the resolution. Engines must follow this procedure during a resolution, including the order of `where` and `when`. SPEC.md lets an implementation evaluate conditions early when it builds the move tree. Inside a resolution, that freedom would change the step count, so this document does not allow it there. Provisional (Q15).

### 8.3 The move tree

`legal(state, player, path, start, limit)` returns one page of the move tree of [SPEC.md section 13.1](SPEC.md#131-the-move-tree). It changes nothing and charges nothing to any resolution.

- For a turn or a simultaneous decision, the children of the root are the actions with a legal move, in declaration order. The children of an action, or of a parameter value, are the legal values of the next parameter in domain order. A child is listed only when the canonical search below it finds a leaf.
- For an ask, the children of the root are the valid answers: each option for `pick 1`, and each selection by ascending size and then by positions in lexicographic order otherwise.
- `start` and `limit` select a run of children. The page reports whether more children follow. The host picks `limit` to stay within the move budget of [SPEC.md section 18](SPEC.md#18-limits).
- Values in the page are projected for the player ([section 11.4](#114-project)).

Building the tree outside a resolution may use any order of evaluation, as long as the children are the same. A rule fault met while building the tree is returned to the host, which stops the match as faulted. Provisional (Q15).

### 8.4 Validating a move

Validation decides whether a move is in the legal set of the current decision. It runs inside `apply` and charges its steps to the resolution.

```rust
fn valid_args(s: &State, cx: &mut Cx, a: u32, p: u32, args: &[Value]) -> Result<bool, Fault> {
    let params = &action(a).params;
    if args.len() != params.len() { return Ok(false) }
    let mut bound = vec![];
    for (k, v) in args.iter().enumerate() {
        let (src, pred) = split_domain(&params[k]);
        let member = match src {
            Range(lo, hi) => { cx.charge(1)?; let (l, h) = (eval(lo)?, eval(hi)?); is_int_in(v, l, h) }
            Subsets(coll, lo, hi) => { cx.charge(2)?; let c = eval(coll)?; let (l, h) = (eval(lo)?, eval(hi)?);
                                      cx.charge(c.len())?; is_sublist_in_order(v, &c) && size_in(v, l, h, c.len()) }
            other => { let c = eval(other, &bound, p)?; contains_charging(&c, v, cx)? }
        };
        if !member { return Ok(false) }
        if let Some(f) = pred {
            cx.charge(2)?;                                // the Filter node and its one tested element
            if !eval_lambda(f, v, &bound, p)?.as_bool() { return Ok(false) }
        }
        bound.push(v.clone());
    }
    Ok(match &action(a).when { Some(w) => eval(w, &bound, p)?.as_bool(), None => true })
}
```

Validation tests a lazy source directly. A `Range` source costs its node and its bounds, with no element charge. A `subsets` source costs its two nodes, its arguments, and one step per element of the collection. This is the direct check of a full selection that [SPEC.md section 13.4](SPEC.md#134-budget) asks for.

`contains_charging` compares `v` with each element in order, charges 1 per comparison, and stops at the first equal element. `is_sublist_in_order` is true when `v` is a list of distinct positions of `c` in increasing order, compared by equality.

An answer is valid when it matches the waiting ask. For `Count::One`, the choice equals one of the options. For `Count::Sizes { lo, hi }`, the choice is a list whose size is in `lo..=hi`, whose elements equal options at strictly increasing positions. Validation of an answer charges 1 per option compared.

### 8.5 Moves

A move is the record of [ir-schema.md section 14.2](ir-schema.md#142-move-records) with piece ids, never handles ([section 11.6](#116-handles-in-incoming-moves)).

```rust
struct Move { seq: u32, player: u32, kind: MoveKind, timeout: bool }
enum MoveKind { Act { action: u32, args: Vec<Value> }, Answer { ask: String, choice: Value },
                Submit { action: u32, args: Vec<Value> } }
```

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
    let mut cx = Cx::new(max_steps());                    // step counter, records, diagnostics
    if s.status != Running { return Err(Reject(Finished)) }
    let d = decision(&s);
    if mv.seq != d.seq() { return Err(Reject(Stale)) }
    match (&mv.kind, d) {
        (Act { action, args }, Turn { player, .. }) if mv.player == player => {
            if !turn_allows(&s, *action) { return Err(Reject(Illegal)) }
            if !valid_args(&s, &mut cx, *action, player, args).map_err(Fault)? { return Err(Reject(Illegal)) }
            s.move_count += 1;
            cx.emit(Act { player, action: *action, args: snaps(args) });
            push_body(&mut s, *action, args, Some(player));
            set_turns_stage(&mut s, Body { action: *action });
        }
        (Answer { ask, choice }, Ask { player, .. }) if mv.player == player => {
            let w = s.exec.waiting.as_ref().unwrap();
            if *ask != w.ask || !valid_answer(&mut cx, w, choice).map_err(Fault)? { return Err(Reject(Illegal)) }
            s.move_count += 1;
            cx.emit(Answer { player, ask: ask.clone(), choice: snap(choice), auto: false });
            bind_in_top_frame(&mut s, ask_binder(ask), choice.clone());
            s.exec.waiting = None;
            cx.resumed = true;
        }
        (Submit { action, args }, Simultaneous { participants, submitted, .. }) if participants.contains(&mv.player) => {
            let k = index_of(&participants, mv.player);
            if mv.timeout && submitted.contains(&mv.player) { return Err(Reject(Illegal)) }
            if !node_lists(&s, *action) { return Err(Reject(Illegal)) }
            if !valid_args(&s, &mut cx, *action, mv.player, args).map_err(Fault)? { return Err(Reject(Illegal)) }
            s.move_count += 1;
            let replaced = subs(&s)[k].is_some();
            subs_mut(&mut s)[k] = Some(Submission { action: *action, args: args.clone() });
            cx.emit(Submitted { player: mv.player, replaced, action: *action, args: snaps(args) });
            if subs(&s).iter().all(Option::is_some) {
                for (k, p) in participants.iter().enumerate() {
                    let sub = subs(&s)[k].as_ref().unwrap();
                    cx.emit(SubmissionShown { player: *p, action: sub.action, args: snaps(&sub.args) });
                }
                set_sim(&mut s, Resolve, 0);
            }
        }
        _ => return Err(Reject(WrongMove)),
    }
    advance(&mut s, &mut cx).map_err(Fault)?;
    if s.status == Running && s.move_count >= max_moves() {
        finish(&mut s, Outcome { clause: None, kind: Draw(MoveLimit) });
    }
    Ok((s, cx.records, cx.diagnostics))
}
```

- `push_body` pushes a frame for the action body with each parameter binder bound to its argument and the given current player.
- The step counter covers validation, the effects, the triggers, and the flow up to the next decision. That is the resolution of [SPEC.md section 12.8](SPEC.md#128-step-limit).
- A submission that is not the last one only stores the move. `advance` then finds the `Collect` stage and returns at once.
- The move count includes every accepted move: acts, answers, submissions, and replacements (Q25). The move limit can end the match while a resolution waits at an ask (Q30).
- The `timeout` mark is metadata of the history. It does not enter the state.

### 9.3 Init

```rust
fn init(ir: &Ir, options: &Options, seed: [u8; 32]) -> Result<(State, Vec<Record>, Diagnostics), Failure> {
    check_options(ir, options)?;                // player count in the header range, each option in its type
    let mut cx = Cx::new(max_steps());
    let mut s = State { format: 1, player_count, options: option_values(ir, options),
                        status: Running, rng: Rng { key: seed, position: 0 }, ..empty };
    eval_enum_data(&mut s, &mut cx)?;           // MemberDecl.values, in declaration order
    create_zones(&mut s, &mut cx)?;             // canonical order, each cell field default evaluated once per instance
    for slot in variable_slots() {              // canonical variable slot order
        let v = eval(&slot.decl.init, no_current)?;
        s.vars.push(coerce(&slot.decl.t, v, &slot.decl.id, &mut cx.diagnostics));
    }
    if let Some(setup) = &ir.rules.setup {
        s.exec.frames.push(frame(&setup.body, None));
        run_exec(&mut s, &mut cx)?;
        if s.exec.waiting.is_some() { return Err(Fault(SetupAsk)) }   // Q12
    }
    s.cursor.push(Root { next: 0 });
    advance(&mut s, &mut cx)?;
    Ok((s, cx.records, cx.diagnostics))
}
```

- Options that the lobby does not give take their default. A value outside its type, or a player count outside the header range, is an error of the call, not a rule fault.
- The enum data values are constants. Evaluating them first lets every later expression read them.
- A cell field default is evaluated once per zone instance and stored in every cell of it, through `coerce`.
- `init` is one resolution with its own step counter. A rule fault in `init` means the match cannot start (Q13).
- `setup` drains the queue after each statement like any block ([section 6.2](#62-drain-points)). The end clauses are not checked after `setup`, because SPEC.md lists no end check there.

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

A viewer is a seat or a spectator. A spectator sees what a player who owns nothing would see ([SPEC.md section 14.7](SPEC.md#147-spectators)). A full-information stream for delayed spectators sees every piece as an id, and is outside this section.

### 11.2 Visibility of a piece

```rust
fn sees(piece: &PieceSnap, viewer: Viewer) -> bool {
    let vis = zone_decl(piece.zone.zone).vis;
    if vis == CountOnly { return false }
    if let Viewer::Seat(v) = viewer { if piece.reveal.contains(&v) { return true } }
    match vis {
        Public => true,
        Hidden => false,
        OwnerOnly => match (piece.zone.owner, viewer) {
            (Some(o), Viewer::Seat(v)) => o == v,
            (None, Viewer::Seat(v)) => piece.fields[owner_field(piece.comp)] == Value::Player(v),
            (_, Viewer::Spectator) => false,
        },
        CountOnly => unreachable!(),
    }
}
```

A `count_only` zone shows only its count, reveals included. Provisional (Q28).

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

The epoch of a piece starts at 0 when `put` creates it. It grows by 1 each time the piece enters a different container ([section 5.4](#54-moving-a-piece)) and each time its zone is shuffled. [SPEC.md section 14.3](SPEC.md#143-piece-identity-in-projections) renews a handle in three cases: the piece enters a container the viewer cannot see, its zone is shuffled, or its reveal for that viewer ends. A reveal ends only through a move to another container or a shuffle. So each case comes with a new epoch. While a piece stays in one container, its epoch stays, so its handle for each viewer stays. Handles for different viewers differ, because the viewer is part of the message.

Example: `handle_key` of 32 bytes `0x42`, piece 57, seat 1, epoch 3. The message is `6b6f6d616a692d68616e646c652d763100000039000000000100000003`, and the handle is `h:6055b7319373981028118b34822ef957`. This value comes from Python's `hmac` and `hashlib` modules.

### 11.4 Project

`project(state, viewer)` returns:

- `player_count`, the options, `turn_number`, `round_number`, `current_of(state)`, the status and outcome, and the seed hash,
- each variable slot that the viewer may see ([SPEC.md section 14.2](SPEC.md#142-variable-visibility)): a `public` slot for everyone, an `owner_only` slot for its owner, and no `hidden` slot,
- each zone instance in canonical order. A `count_only` zone gives its count. Any other container zone gives its entries in zone order, each a piece view, with `None` for an empty slot. A spatial zone gives each cell with its pieces as piece views and its cell field values. Provisional for cell fields (Q28),
- the decision: the seats it waits for, which are the turn player, the asked player, or the participants without a submission. In a simultaneous node, every viewer also gets the seats that have submitted. The deciding player alone gets the sequence number, the kind, the ask id and count for an ask, its own submission in a simultaneous node, and the first page of its move tree ([SPEC.md section 14.5](SPEC.md#145-decisions-in-projections)).

Every piece inside a projected value, such as a variable that holds a piece, appears as a piece view by its current container. The projection holds nothing from `rng`, `exec`, or the cursor beyond what this list names.

### 11.5 Records and projected events

`init` and `apply` return a list of records in the order they were made. Projection turns each record into zero or one projected event per viewer. The `leave` and `enter` records carry piece snapshots, so `projectEvents` needs no state.

```rust
enum Record {
    Leave { piece: PieceSnap, removed: bool, count: u32 },
    Enter { piece: PieceSnap, created: bool, count: u32 },
    Shuffled { zone: ZoneInst, pieces: Vec<PieceSnap> },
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
    Submitted { player: u32, replaced: bool, action: u32, args: Vec<SnapValue> },
    SubmissionShown { player: u32, action: u32, args: Vec<SnapValue> },
    Void { player: u32, action: u32, args: Vec<SnapValue> },
    NoLegalMove { p: u32 },
    LeftOut { p: u32 },
    Finished { outcome: Outcome },
}

struct PieceSnap { id: u32, comp: u32, fields: Vec<Value>, zone: ZoneInst, cell: Option<u32>, reveal: Vec<u32>, epoch: u32 }
```

A snapshot is the piece as it was at one moment: before it left, for `Leave`, and after it entered, for `Enter`. `count` is the piece count of the snapshot's zone instance after the event. `SnapValue` is `Value` with each `Piece(id)` replaced by the snapshot of that piece, taken when the record is made. It encodes as `Value` does, with tag `0x05` followed by the snapshot.

| Record | Viewers | Projected form |
| --- | --- | --- |
| `Leave` | All | The piece view, or only `count` when the zone is `count_only`. `removed: true` from `remove`. |
| `Enter` | All | As `Leave`, with `created: true` from `put`. |
| `Shuffled` | All | The zone, and its new piece views in zone order (Q27). |
| `Revealed` | All | The piece view and the player. |
| `Rolled` | All | `total` and `values`. |
| `TurnStart`, `TurnEnd`, `RoundStart`, `RoundEnd`, `PhaseStart`, `PhaseEnd`, `ActionDone` | All | As in [ir-schema.md section 14.4](ir-schema.md#144-projected-events). |
| `Act` | All | The action and the arguments as piece views. |
| `Answer` with `auto: false` | The answering seat | The ask and the choice (Q29). |
| `Answer` with `auto: true` | The asked seat | The automatic answer ([SPEC.md section 7.1](SPEC.md#71-ask)). |
| `Submitted` with `replaced: false` | All | Every viewer sees that the seat submitted. The submitter also sees the action and arguments. |
| `Submitted` with `replaced: true` | The submitter | The new submission. Other viewers get nothing ([SPEC.md section 12.6](SPEC.md#126-simultaneous-resolution)). |
| `SubmissionShown` | All | One log entry per submission at the reveal. |
| `Void` | All | The submission was void. |
| `NoLegalMove`, `LeftOut` | All | The turn ended without a legal move, or the seat was left out. |
| `Finished` | All | The result. |

A piece view in an event follows [section 11.2](#112-visibility-of-a-piece) on its snapshot. So a card drawn from a hidden deck into the viewer's own hand leaves as a handle and enters as an id, and another viewer sees two unrelated handles ([ir-schema.md section 14.4](ir-schema.md#144-projected-events)).

The engine builds the log from projected events, so each viewer's log holds only what that viewer saw.

### 11.6 Handles in incoming moves

A client names a piece it cannot see by its handle. Before calling `apply`, the match host replaces each handle in the move with the id of the piece that has that handle for that viewer now, and rejects the move when no piece has it. Moves in the history hold ids only ([ir-schema.md section 14.1](ir-schema.md#141-values)).

## 12. Timeouts

`timeout_move(state, player)` gives the move that the match host applies when `player` runs out of time ([SPEC.md section 12.9](SPEC.md#129-timeouts)). The host keeps the clocks. The engine has no clock.

| Decision | Timeout move |
| --- | --- |
| Turn | `act` with the result of `first_legal` over the turn's actions. The search always finds one, because `Choose` created the decision only after it found one. |
| Ask, `Count::One` | `answer` with the first option. |
| Ask, `Count::Sizes { lo, hi }` | `answer` with the first `lo` options, in option order. |
| Simultaneous | `submit` with the result of `first_legal` for that participant. None for a participant who already has a submission. |

The host applies the timeout move with `timeout: true`. `apply` handles it like any move, and rejects a timeout submission from a participant who already has one. In a simultaneous node, the reveal happens when the last participant without a submission gets one, whether by a choice or by a timeout.

The search in `timeout_move` runs outside a resolution and charges nothing. `apply` validates the move and charges the validation as usual.

## 13. Conformance testing

### 13.1 Golden histories

A golden history is a JSON file that records one match together with what a conforming engine must produce. It extends the golden tests of [PLATFORM.md section 11](PLATFORM.md#11-creator-tools).

This shape is for `tic_tac_toe.kmj`. The `init` entry is the vector of [section 3.3](#33-test-vector). The other hashes and counts are left out here.

```json
{
  "golden": 1,
  "package": "<sha256 of the game package>",
  "ir_version": "0.1",
  "state_format": 1,
  "player_count": 2,
  "options": {},
  "seed": "000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f",
  "handle_key": "<64 hex digits>",
  "init": {"result": "ok", "state_hash": "8146b010785bd240cbbc448b418d21e17de90f9242be77fae7121795def74d29", "steps": 19, "records": "<sha256>"},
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

Comparing after every call, not only at the end, finds the first move that diverges, as the match store does when a host restores a match ([PLATFORM.md section 7](PLATFORM.md#7-storage-and-recovery)).

### 13.3 Corpus

The conformance corpus holds:

- every example in [examples/](../examples/) at every allowed player count, with histories from the fuzzer of [PLATFORM.md section 11](PLATFORM.md#11-creator-tools) under several seeds,
- a rejected move of each kind: a stale sequence number, a wrong player, an illegal argument, an answer that is not an option, and a timeout submission after a submission,
- a history that ends in each fault kind of [section 4.7](#47-rule-faults) that a game can reach,
- a simultaneous node with replacements, a void submission, and a participant left out,
- histories that reach the move limit, a `turns` node that ends after a full cycle without moves, and an ask in a `turn_start` trigger.

The same corpus runs on native builds and WebAssembly builds in CI ([TECH_STACK.md](TECH_STACK.md)).

## 14. Questions for SPEC

Each entry names a place where SPEC.md or ir-schema.md is silent, unclear, or in conflict with itself. The provisional answer is the one this document uses until SPEC.md decides.

| # | Question | Where | Provisional answer |
| --- | --- | --- | --- |
| Q1 | ir-schema.md has no declaration array for options and no node that refers to an option. | [SPEC.md section 5.8](SPEC.md#58-options), [ir-schema.md section 1.2](ir-schema.md#12-rules) | `rules.options` in source order. A reference reads `State.options`. |
| Q2 | `ZoneDecl` has no field for graph edges, which draft 0.2 added. | [SPEC.md section 5.3](SPEC.md#53-zones), [ir-schema.md section 5](ir-schema.md#5-declarations) | `ZoneDecl.edges`, a list of member id pairs. |
| Q3 | SPEC.md allows an action name as an event pattern for `action_done`, but `PValue` holds only an `EnumRef` or a `PhaseRef`. | [SPEC.md section 10.2](SPEC.md#102-patterns), [ir-schema.md section 9](ir-schema.md#9-triggers-and-event-patterns) | None. The engine cannot match an action name until the IR has a node for it. |
| Q4 | The engine must know whether the checker proved an ask's options public, but `Ask` has no field for it. | [SPEC.md section 7.1](SPEC.md#71-ask), [ir-schema.md section 7.2](ir-schema.md#72-ask) | `Ask.public_options: bool`, written by the checker. |
| Q5 | `round_number` has no value when no `rounds` node is running. | [SPEC.md section 6.4](SPEC.md#64-built-in-names) | 0. |
| Q6 | Section 8.3 raises `turn_start` and then increments `turn_number`, but `turn_number` is "1 during the first turn" and triggers on `turn_start` run during the turn. | [SPEC.md section 8.3](SPEC.md#83-turns) | Increment first, then raise. |
| Q7 | "Container" decides when a reveal ends and when a handle changes. It is unclear whether one cell of a spatial zone is a container, or the whole zone. A move into the same container is also unspecified. | [SPEC.md section 7](SPEC.md#7-effects), [SPEC.md section 14.1](SPEC.md#141-zone-visibility), [SPEC.md section 14.3](SPEC.md#143-piece-identity-in-projections) | A cell is a container. A move into the same container keeps the reveal set and the handle, and still raises `leave` and `enter`. |
| Q8 | SPEC.md does not say what reading or acting on a removed piece does: its fields, `location`, `position`, `move`, `reveal`, `set`, or `remove` again. | [SPEC.md section 7](SPEC.md#7-effects) | Fields stay readable, so triggers on the `leave` of `remove` can read them. Every other use is the fault `Removed`. |
| Q9 | The state that `when` conditions of `leave` and `enter` see during a move is unspecified. | [SPEC.md section 10.1](SPEC.md#101-events), [SPEC.md section 10.2](SPEC.md#102-patterns) | The piece is already in its destination for both events. |
| Q10 | Section 12.4 says an `if`, `for each`, or `match` counts as one statement only after it completes, and that triggers inside a loop body run after each statement. It does not say the same for `if` and `match` bodies. | [SPEC.md section 12.4](SPEC.md#124-resolving-a-move) | Statements inside `if` and `match` bodies drain like loop body statements. |
| Q11 | `end turn` outside a turn action has no meaning yet: in a `turn_start` trigger, a `do` block, or a simultaneous action. | [SPEC.md section 7](SPEC.md#7-effects), [SPEC.md section 8.3](SPEC.md#83-turns) | It marks the running turn if one exists, which ends a turn before its first decision when a `turn_start` trigger runs it. Otherwise it does nothing. |
| Q12 | `E0402` forbids `ask` in `setup`, but a named trigger with an `ask` can run during `setup`. | [SPEC.md section 5.5](SPEC.md#55-setup), [SPEC.md section 17](SPEC.md#17-static-checks-and-error-messages) | The fault `SetupAsk`. A checker error would be better. |
| Q13 | SPEC.md defines rule faults for moves only. A fault in variable initializers or `setup` has no defined result. | [SPEC.md section 12.10](SPEC.md#1210-rule-faults), [PLATFORM.md section 3](PLATFORM.md#3-the-engine-library) | `init` returns the fault and the match does not start. |
| Q14 | Section 12.8 charges expression nodes, statements, and elements that built-ins visit. Without charges for other collection work, `0..2147483647` or `set s += big_list` costs one step and unbounded memory. | [SPEC.md section 12.8](SPEC.md#128-step-limit) | Element charges for collection nodes and statements, in [section 4.2](#42-steps) and [section 5.3](#53-statements). |
| Q15 | Section 13.2 lets an engine evaluate `where` and `when` conjuncts early. Inside a resolution, that changes the step count and which faults happen. A fault met while building the move tree outside a resolution has no defined result. | [SPEC.md section 13.2](SPEC.md#132-how-each-construct-becomes-finite), [SPEC.md section 12.10](SPEC.md#1210-rule-faults) | The canonical search inside resolutions. Outside, the host stops the match as faulted. |
| Q16 | The piece limit does not say whether it counts live pieces or every piece created. | [SPEC.md section 18](SPEC.md#18-limits) | Every piece created. |
| Q17 | `shuffle` of a `slots` zone or a spatial zone is unspecified. | [SPEC.md section 7](SPEC.md#7-effects) | `slots` shuffles all N entries, empty ones included. A spatial zone is the fault `Shuffle`. |
| Q18 | `lines` gives no order and no rule for `n < 1`. | [SPEC.md section 6.5](SPEC.md#65-built-in-functions) | The order of [section 4.4](#44-built-in-functions). `n < 1` gives an empty list. |
| Q19 | An ask over a list with equal elements, such as `pick 1 from [2, 2]`, has no rule. "Distinct elements" could mean distinct positions or distinct values. | [SPEC.md section 7.1](SPEC.md#71-ask) | Duplicates are dropped before the ask, keeping the first. |
| Q20 | `random N from S` with `N < 0` is unspecified. | [SPEC.md section 7](SPEC.md#7-effects) | The fault `RandomCount`. |
| Q21 | "Players with equal keys share a rank" does not say how the next rank is numbered. | [SPEC.md section 11](SPEC.md#11-end-conditions) | Competition ranking: 1, 1, 3. |
| Q22 | `winner E` with an empty collection is unspecified. | [SPEC.md section 11](SPEC.md#11-end-conditions) | No winner, and every player loses. |
| Q23 | `E0301` does not say whether `skip when` may read `current`. | [SPEC.md section 8.2](SPEC.md#82-turn-order) | No current player during `skip when`. |
| Q24 | The decision table says a simultaneous decision belongs to "every participant who has not submitted", but participants may submit again until the reveal. | [SPEC.md section 12.2](SPEC.md#122-decision-points), [SPEC.md section 12.6](SPEC.md#126-simultaneous-resolution) | Every participant may submit or replace until the reveal. |
| Q25 | Replacements are accepted moves, so they count toward the move limit. A player could replace a submission until the match ends in a draw. | [SPEC.md section 12.6](SPEC.md#126-simultaneous-resolution), [SPEC.md section 18](SPEC.md#18-limits) | Every accepted move counts. SPEC.md should exclude replacements or cap them. |
| Q26 | Section 12.10 still names "an out-of-range assignment" as an example of a rule fault, but draft 0.2 clamps such a store. | [SPEC.md section 12.10](SPEC.md#1210-rule-faults), [SPEC.md section 4.1](SPEC.md#41-primitive-types) | Clamp, as section 4.1 says. |
| Q27 | After a shuffle, a client needs the new handles of the zone, but the projected `shuffled` event has only the zone. The projected piece forms of ir-schema.md also lack the component type that SPEC.md says a handle carries. | [SPEC.md section 14.3](SPEC.md#143-piece-identity-in-projections), [ir-schema.md section 14.4](ir-schema.md#144-projected-events) | `shuffled` carries the zone's new piece views. Piece views carry the component. |
| Q28 | SPEC.md does not say whether a reveal shows a piece in a `count_only` zone, or who sees cell fields. | [SPEC.md section 14.1](SPEC.md#141-zone-visibility) | `count_only` shows only the count. Cell fields are visible wherever the zone is not `count_only`. |
| Q29 | SPEC.md hides the ask name from other players but does not say who receives the record of an answer. | [SPEC.md section 14.5](SPEC.md#145-decisions-in-projections) | The answering player only. Others see the effects through events. |
| Q30 | The move limit can be reached by a move that suspends at an ask, which ends the match in the middle of an effect. Section 12.4 says a game never ends there by end checks, but says nothing about the move limit. | [SPEC.md section 12.4](SPEC.md#124-resolving-a-move), [SPEC.md section 18](SPEC.md#18-limits) | The match ends in a draw at once. |
| Q31 | After an answer to an ask in a `turn_start`, `phase_start`, or `round_start` trigger, step 5 of section 12.4 asks for an end check, but section 12.4's list of end check points does not include that moment. | [SPEC.md section 12.4](SPEC.md#124-resolving-a-move) | Check when the resumed work finishes, unless the next flow step checks or is an action body ([section 7.2](#72-advance)). |
