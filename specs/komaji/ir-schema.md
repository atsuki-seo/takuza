# Komaji IR schema

Draft 0.3. Status: proposal. This document describes the typed IR of a Komaji game. The IR is a JSON AST. It is the canonical form of a game ([SPEC 1](SPEC.md#1-overview)). The surface syntax in [SPEC.md](SPEC.md) and [grammar.ebnf](grammar.ebnf) is one notation for it. A tool such as a visual editor may write IR directly.

The IR expresses every construct that SPEC.md defines. Where this document and SPEC.md disagree, SPEC.md decides.

## Contents

1. [Document shape](#1-document-shape)
2. [Node conventions](#2-node-conventions)
3. [Type encoding](#3-type-encoding)
4. [Name resolution](#4-name-resolution)
5. [Declarations](#5-declarations)
6. [Flow nodes](#6-flow-nodes)
7. [Statements](#7-statements)
8. [Expressions](#8-expressions)
9. [Triggers and event patterns](#9-triggers-and-event-patterns)
10. [End clauses](#10-end-clauses)
11. [Parts](#11-parts)
12. [Views](#12-views)
13. [Examples](#13-examples)
14. [Runtime artifacts](#14-runtime-artifacts)
15. [Versioning](#15-versioning)

## 1. Document shape

An IR document is one JSON object. It holds one game.

| Field | Type | Meaning |
| --- | --- | --- |
| `ir_version` | string | The IR schema version, such as `"0.3"` ([section 15](#15-versioning)). |
| `kind` | `"Game"` | The node kind. |
| `id` | string | `game:` followed by the game name. |
| `header` | object | The game header ([SPEC 2.2](SPEC.md#22-game-header)). |
| `rules` | object | The rules declarations ([SPEC 5](SPEC.md#5-rules-declarations)). |
| `parts` | `PartDecl[]` | The custom part declarations, in source order. |
| `views` | `ViewDecl[]` | The views, in source order. Source order decides view choice ([SPEC 15.10](SPEC.md#1510-views-for-screen-sizes)). |

### 1.1 Header

| Field | Type | Required | Meaning |
| --- | --- | --- | --- |
| `name` | string | yes | The game name. |
| `label` | label | no | The game label ([section 2.4](#24-labels)). |
| `version` | string | yes | The game version, in semantic versioning. |
| `players` | `{"min": int, "max": int}` | yes | The allowed player counts. `players: 2` becomes `{"min": 2, "max": 2}`. |
| `timeout` | int | no | Seconds per decision. |
| `max_moves` | int | no | The move limit. |
| `max_steps` | int | no | The step limit per resolution. |

### 1.2 Rules

Every array keeps source order. Source order is part of the meaning: enum order, action declaration order ([SPEC 13.3](SPEC.md#133-canonical-order)), trigger test order ([SPEC 12.4](SPEC.md#124-resolving-a-move)), end clause order ([SPEC 11](SPEC.md#11-end-conditions)), and variable initializer order ([SPEC 5.4](SPEC.md#54-variables)), option order ([SPEC 5.8](SPEC.md#58-options)), and edge order in a graph zone.

| Field | Type | Meaning |
| --- | --- | --- |
| `enums` | `EnumDecl[]` | Enums. |
| `components` | `ComponentDecl[]` | Components. |
| `zones` | `ZoneDecl[]` | Global and per-player zones. |
| `vars` | `VarDecl[]` | Global and per-player variables. |
| `options` | `OptionDecl[]` | Global and per-player options that the lobby chooses ([SPEC 5.8](SPEC.md#58-options)). |
| `lobby` | `LobbyDecl[]` | The `lobby` conditions ([SPEC 5.8](SPEC.md#58-options)). |
| `setup` | `SetupDecl` | The setup block. Omitted when the source has none. |
| `flow` | `FlowDecl` | The flow. |
| `actions` | `ActionDecl[]` | Turn actions and simultaneous actions. |
| `fns` | `FnDecl[]` | Functions. |
| `defs` | `DefDecl[]` | Procedures. |
| `triggers` | `TriggerDecl[]` | Triggers. |
| `ends` | `EndDecl[]` | End clauses. |

Per-player declarations have no array of their own. A zone or variable from a `per player:` block is a `ZoneDecl` or `VarDecl` with `"per_player": true`, kept in the same array as the global ones. A per-player option is an `OptionDecl` with `"per_player": true`. One array per kind keeps the source order of initializers across global and per-player variables.

### 1.3 Skeleton

This skeleton is the top level of `tic_tac_toe.kmj`. It leaves `options`, `lobby`, `actions`, `fns`, `ends`, and `views` empty. [Section 13.1](#131-tic-tac-toe-place-action) shows the `place` action.

```json
{
  "ir_version": "0.3",
  "kind": "Game",
  "id": "game:tic_tac_toe",
  "header": {"name": "tic_tac_toe", "label": [["en", "Tic-Tac-Toe"], ["ja", "三目並べ"]], "version": "0.1.0", "players": {"min": 2, "max": 2}},
  "rules": {
    "enums": [],
    "components": [
      {"kind": "ComponentDecl", "id": "comp:Mark", "name": "Mark", "fields": [
        {"kind": "FieldDecl", "id": "comp:Mark.owner", "name": "owner", "t": "player", "public": false, "var": false}]}],
    "zones": [
      {"kind": "ZoneDecl", "id": "zone:board", "name": "board", "per_player": false,
       "shape": {"k": "grid", "w": {"kind": "IntLit", "id": "z1", "t": "int", "v": 3}, "h": {"kind": "IntLit", "id": "z2", "t": "int", "v": 3}},
       "of": ["comp:Mark"], "vis": "public", "cell_fields": []}],
    "vars": [], "options": [], "lobby": [],
    "flow": {"kind": "FlowDecl", "id": "flow", "body": [
      {"kind": "Turns", "id": "f1",
       "from": {"kind": "Index", "id": "f2", "t": "player", "mode": "list",
                "obj": {"kind": "Name", "id": "f3", "t": {"list": "player"}, "name": "players"},
                "args": [{"kind": "IntLit", "id": "f4", "t": "int", "v": 0}]},
       "dir": "clockwise", "once": false,
       "actions": {"kind": "IntLit", "id": "f5", "t": "int", "v": 1}}]},
    "actions": [], "fns": [], "defs": [], "triggers": [], "ends": []
  },
  "parts": [],
  "views": []
}
```

## 2. Node conventions

### 2.1 Common fields

A node is a JSON object with a `kind` field. Every node has these fields.

| Field | Type | Required | Meaning |
| --- | --- | --- | --- |
| `kind` | string | yes | The node kind. The catalogs below list every kind. |
| `id` | string | yes | The node id ([section 2.2](#22-ids)). |
| `t` | type | expressions and binders | The checked type ([section 3](#3-type-encoding)). On a declaration with a declared type, `t` is that type. |
| `span` | object | no | The source location ([section 2.3](#23-spans)). |

A JSON object without `kind` is a plain record inside a node, such as a `Put` field entry or a `Match` case. A record has no `id`.

An optional field is omitted when it has no value. The IR never uses `null` for absence. The `NoneLit` node is the Komaji value `none`.

### 2.2 Ids

An id is unique within one document.

- A declaration has an id built from its qualified name, as listed below. These ids stay the same when the same source is compiled again.
- Every other node has an opaque id. The examples in this document use short ids such as `n12`.

| Prefix | Declaration | Example |
| --- | --- | --- |
| `game:` | The game | `game:gem_market` |
| `enum:` | An enum, and an enum member as `enum:E.m` | `enum:Color`, `enum:Color.ruby` |
| `enumfield:` | A data field of an enum | `enumfield:Building.vp` |
| `comp:` | A component, and a field as `comp:C.f` | `comp:Gem`, `comp:Gem.cost` |
| `zone:` | A zone, a cell field as `zone:Z.f`, and a field of its corners or sides as `zone:Z.corners.f` or `zone:Z.sides.f` | `zone:market`, `zone:board.blocked`, `zone:land.corners.harbor` |
| `var:` | A variable | `var:coins` |
| `opt:` | An option | `opt:goal` |
| `act:` | An action, and a parameter as `act:A.p` | `act:place`, `act:place.c` |
| `ask:` | An ask, by its full name ([SPEC 7.1](SPEC.md#71-ask)) | `ask:play.victim`, `ask:set_bonus.bonus` |
| `fn:` | A function, and a parameter as `fn:F.p` | `fn:score`, `fn:score.p` |
| `def:` | A procedure, and a parameter as `def:D.p` | `def:resolve`, `def:resolve.s` |
| `trig:` | A named trigger | `trig:set_bonus` |
| `trig#` | An unnamed trigger, by its index among triggers | `trig#0` |
| `part:` | A custom part | `part:BidDial` |
| `prop:` | A prop of a custom part | `prop:BidDial.coins` |
| `pevent:` | An event of a custom part, and its parameter as `pevent:P.e.x` | `pevent:BidDial.commit` |
| `builtin:` | A built-in part or look template, and its prop as `builtin:P.x` | `builtin:Table`, `builtin:CardFace.image` |
| `view:` | A named view | `view:desktop` |
| `view#` | An unnamed view, by its index among views | `view#0` |

The continuation of a suspended resolution refers to block ids ([section 14.3](#143-continuation-frames)). A published game version is immutable ([SPEC 2.2](SPEC.md#22-game-header)), so its IR document is immutable. Every id therefore stays valid for every match on that version.

### 2.3 Spans

A span points at the source text of a node.

```json
{"file": "gem_market.kmj", "from": [74, 11], "to": [74, 72]}
```

`from` and `to` are `[line, column]`. Lines and columns count from 1. Columns count Unicode scalar values of the NFC-normalized line. `to` is exclusive. IR written by a tool other than a parser has no spans.

### 2.4 Labels

A label is an array of `[language, text]` pairs, in source order. The order matters, because the client falls back to the first language ([SPEC 3.7](SPEC.md#37-labels-and-localized-text)). The language is the BCP 47 tag, so the source code `zh_Hant` becomes `"zh-Hant"`.

```json
[["en", "Rob whom?"], ["ja", "誰から奪う?"]]
```

These nodes accept `label`: the header, `MemberDecl`, `ComponentDecl`, `ZoneDecl`, `OptionDecl`, `Phase`, `ActionDecl`, `Ask`, and `PartDecl`.

## 3. Type encoding

A type is a JSON string for a type without parameters, or a JSON object with exactly one key for a type with parameters.

| Komaji type | Encoding | Example |
| --- | --- | --- |
| `bool` | `"bool"` | `"bool"` |
| `int` | `"int"` | `"int"` |
| `a..b` | `{"range": [a, b]}` | `{"range": [0, 99]}` |
| `strict a..b` | `{"strict": [a, b]}` | `{"strict": [0, 4500]}` |
| An enum `E` | `{"enum": E}` | `{"enum": "enum:Color"}` |
| A piece of one or more components | `{"comp": [C, ...]}` | `{"comp": ["comp:Stone", "comp:Rock"]}` |
| `Player` | `"player"` | `"player"` |
| `Cell`, `Cell of Z` | `"cell"` for a cell of no known zone, and `{"cell": Z}` for `Cell of Z` or when the checker knows the zone | `{"cell": "zone:board"}` |
| `Corner of Z`, `Side of Z` | `{"corner": Z}`, `{"side": Z}` | `{"corner": "zone:land"}` |
| `list of T` | `{"list": T}` | `{"list": "player"}` |
| `set of T` | `{"set": T}` | `{"set": {"enum": "enum:Color"}}` |
| `map K to V` | `{"map": [K, V]}` | `{"map": [{"enum": "enum:Resource"}, {"range": [0, 99]}]}` |
| `T?` | `{"opt": T}` | `{"opt": {"comp": ["comp:Stone"]}}` |
| A zone | `"zone"`, or `{"zone": Z}` when the checker knows the declaration | `{"zone": "zone:market"}` |
| The position from `bottom(z)` | `"position"` | `"position"` |
| A string in a view | `"string"` | `"string"` |
| A text value in a view | `"text"` | `"text"` |
| A color value in a view | `"color"` | `"color"` |
| The `timer` record | `"timer"` | `"timer"` |
| The `name` parameter of `phase_start` and `phase_end` | `"phase"` | `"phase"` |
| The `name` parameter of `action_done` | `"action"` | `"action"` |

Notes:

- A `{"zone": Z}` type for a per-player zone names the per-player declaration. `p.hand` has type `{"zone": "zone:hand"}` for every player `p`.
- A cell type with a zone lets the checker type cell fields and `.top`. `board where .empty` has type `{"list": {"cell": "zone:board"}}`.
- `"string"` and `"text"` are the types of the string and text literals in [SPEC 3.6](SPEC.md#36-literals). A plain string in a text position has type `"text"`, because a plain string is a text value ([SPEC 3.7](SPEC.md#37-labels-and-localized-text)).
- `none` and `[]` take the type that the context expects.
- `"color"` is the type of a seat color such as `p.color`, a theme color name, and a `"#rrggbb"` string in a color position ([SPEC 15.2](SPEC.md#152-view-scope)). A string literal in a color position has type `"color"`, as a string in a text position has type `"text"`.
- Subtyping needs no node. A range value flows into an `int`, and a `T` flows into a `T?`. A store into a range type clamps the value to the nearest bound at run time ([SPEC 4.1](SPEC.md#41-primitive-types)).

## 4. Name resolution

The checker resolves every name before it writes IR. The IR has no implicit subject and no unresolved names.

1. **References name their targets by id.** A reference to a declaration holds the declaration id. A reference to a local name is a `Local` node whose `ref` holds the id of a `Binder`. Two names keep their surface form. A `PhaseRef` names a phase by its name. A gesture binding names a part instance by its `as` name, because a child view resolves inherited bindings against its own layout ([SPEC 15.10](SPEC.md#1510-views-for-screen-sizes)).
2. **The implicit subject becomes a lambda.** Every expression evaluated once per element ([SPEC 6.3](SPEC.md#63-implicit-subject)) is a `Lambda` node with one `Binder` parameter. `.name` becomes an access node on a `Local` that refers to that binder. `it` becomes the `Local` itself. `rank by` keys, `skip when`, and the `per` set of `simultaneous` are lambdas over the player. A look has a `subject` binder.
3. **`as` names the lambda parameter.** `S as x` gives the binder of the next lambda the name `x`. The subject does not change, so a `.name` inside that lambda refers to the binder of an outer lambda ([section 13.7](#137-as-inside-rank-by)).
4. **Coercions become nodes.** A zone or cell used as a collection ([SPEC 4.8](SPEC.md#48-zones-as-collections)) is wrapped in an `Elements` node. A list used as a set ([SPEC 4.9](SPEC.md#49-subtyping-and-conversions)) is wrapped in a `ToSet` node. The single value that initializes a map variable ([SPEC 4.7](SPEC.md#47-collections)) is wrapped in a `MapFill` node.
5. **`where` becomes a filter.** `S where P` is a `Filter` node with the source and a predicate lambda. In `S as x where P`, the lambda's binder has the name `x`.
6. **Enum names resolve.** A bare member such as `cottage` becomes an `EnumRef` to `enum:Building.cottage`. An enum name used as an expression becomes an `EnumAll` node.
7. **Options resolve.** A name that names an option becomes an `OptionRef` ([section 8.2](#82-references)).
8. **Members resolve.** `p.hand` becomes `PlayerZone`, `p.coins` becomes `PlayerVar`, `p.role` for a per-player option becomes `PlayerOption`, `g.color` becomes `Field`, and `market.count` becomes `Member`. The checker applies the rule that zone members come before the collection coercion ([SPEC 4.8](SPEC.md#48-zones-as-collections)).
9. **Constant defaults are explicit.** `turns` without a direction has `"dir": "clockwise"`. `simultaneous` without `for` has a `for` of `players`. `put` and `roll` without a count have a count of `1`. A default that depends on other declarations stays absent. A `Turns` or `Turn` node without `allow` allows every turn action ([SPEC 8.3](SPEC.md#83-turns)).
10. **Narrowing is recorded on references.** Inside `if x != none:`, each `Local` that refers to `x` has type `T`, not `T?` ([SPEC 4.6](SPEC.md#46-optional-types)). Inside `if x is C:`, each `Local` that refers to `x` has the type of a piece of `C` ([SPEC 4.3](SPEC.md#43-components-and-pieces)). A `Filter` has the narrowed element type of its predicate.
11. **Layout slots resolve.** A name with children inside a container that declares that slot becomes a `Slot` node. Otherwise it becomes a `PartNode` with children ([SPEC 15.3](SPEC.md#153-layout)).

IR written directly by a tool must pass the same static checks ([SPEC 17](SPEC.md#17-static-checks-and-error-messages)). The checker runs on the IR, so a tool and the parser share one checker.

## 5. Declarations

| Kind | Fields | Source | SPEC |
| --- | --- | --- | --- |
| `EnumDecl` | `name`, `fields: EnumFieldDecl[]`, `members: MemberDecl[]` | `enum E(f: T): ...` | [4.2](SPEC.md#42-enums) |
| `EnumFieldDecl` | `name`, `t` | `wood: int` in an enum header | 4.2 |
| `MemberDecl` | `name`, `values: Expr[]` (one per enum field), `label`? | `cottage(2, 1, 0, 3) label ...` | 4.2 |
| `ComponentDecl` | `name`, `fields: FieldDecl[]`, `label`? | `component Card: ...` | [4.3](SPEC.md#43-components-and-pieces) |
| `FieldDecl` | `name`, `t`, `public: bool`, `var: bool`, `default: Expr`? | `public var tapped: bool = false` | 4.3, 5.3 |
| `ZoneDecl` | `name`, `per_player: bool`, `shape`, `of: comp id[]`, `vis`, `shown_to: Expr`?, `refill: zone id`?, `cell_fields: FieldDecl[]`, `edges: [member id, member id][]`?, `corners: CellSet`?, `sides: CellSet`?, `label`? | `zone NAME: KIND of TYPE, VIS` | [5.3](SPEC.md#53-zones) |
| `VarDecl` | `name`, `per_player: bool`, `t`, `init: Expr`, `vis`, `shown_to: Expr`? | `var NAME: T = E, VIS` | [5.4](SPEC.md#54-variables) |
| `OptionDecl` | `name`, `per_player`?, `t`, `init: Expr`, `label`? | `option NAME: T = E` | [5.8](SPEC.md#58-options) |
| `LobbyDecl` | `cond: Expr`, `label`? | `lobby E` | 5.8 |
| `SetupDecl` | `body: Block` | `setup:` | [5.5](SPEC.md#55-setup) |
| `FlowDecl` | `body: FlowNode[]` | `flow:` | [8](SPEC.md#8-flow) |
| `ActionDecl` | `name`, `simultaneous: bool`, `params: Binder[]`, `when: Expr`?, `after: Expr`?, `body: Block`, `label`? | `action NAME(x in D): ...`, with `after P` in `after` ([9.4](SPEC.md#94-legality-after-the-move)) | [9](SPEC.md#9-actions) |
| `FnDecl` | `name`, `params: Binder[]`, `ret: type`, `lets: Let[]`?, `body: Expr` | `fn NAME(P) -> T = E`, or a block of `let` lines and the result `E`. `lets` is absent for a body after `=`. | [5.6](SPEC.md#56-functions) |
| `DefDecl` | `name`, `params: Binder[]`, `body: Block` | `def NAME(P): ...` | [5.7](SPEC.md#57-procedures) |
| `TriggerDecl` | see [section 9](#9-triggers-and-event-patterns) | `on EVENT(...)` | [10](SPEC.md#10-triggers) |
| `EndDecl` | see [section 10](#10-end-clauses) | `end when ...` | [11](SPEC.md#11-end-conditions) |
| `Binder` | `name`?, `t`, `domain: Expr`? | a parameter or a local name | |

`Binder` is the one node for every name that a scope introduces: action, function, procedure, and part event parameters, `let` names, `for each` names, ask names, the player name of `ask each`, roll and random names, trigger pattern names, lambda parameters, look subjects, and gesture names. A binder made from the implicit subject has no `name`. Only an action parameter has `domain`.

A `FieldDecl` has one of four forms, from its two flags.

| `public` | `var` | Field kind |
| --- | --- | --- |
| `false` | `false` | Face field. |
| `true` | `false` | Public field. |
| `false` | `true` | Variable field, hidden whenever the piece is hidden. |
| `true` | `true` | Public variable field. |

A field named `owner` of type `"player"` decides visibility in a global `owner_only` zone ([SPEC 14.1](SPEC.md#141-zone-visibility)). The IR has no flag for it. The engine uses the field by name.

`ZoneDecl.vis` is one of `public`, `hidden`, `owner_only`, `count_only`, and `shown_to`. `VarDecl.vis` is one of `public`, `owner_only`, `hidden`, and `shown_to`. Both are always present. `shown_to` holds the seat set `S` of `shown to S` ([SPEC 14.1](SPEC.md#141-zone-visibility)), of type `{"list": "player"}`, and is present only when `vis` is `shown_to`. Inside it, the `Name` `owner` is the owner of the declaration.

```json
{"kind": "ZoneDecl", "id": "zone:hand", "name": "hand", "per_player": true, "shape": {"k": "stack"},
 "of": ["comp:Card"], "vis": "shown_to", "cell_fields": [],
 "shown_to": {"kind": "BCall", "id": "h1", "t": {"list": "player"}, "fn": "others", "args": [
  {"kind": "Name", "id": "h2", "t": "player", "name": "owner"}]}}
```

`OptionDecl.t` is `"bool"`, an enum type, or a range type, so the lobby can offer every value. `init` is the default. `per_player` is present and `true` only for an option inside `per player`, which has one value per seat. A read `p.role` of such an option is a `PlayerOption` ([section 8.2](#82-references)). An option has no `vis`, because every option is public.

```json
{"kind": "OptionDecl", "id": "opt:role", "name": "role", "per_player": true, "t": {"enum": "enum:Role"},
 "init": {"kind": "EnumRef", "id": "h3", "t": {"enum": "enum:Role"}, "member": "enum:Role.operative"}}
```

A `LobbyDecl` holds a condition of type `"bool"` that the lobby checks before the match starts, and its label is the message the lobby shows while the condition is false. Nothing in rules or views assigns an option, so `Set.target` is never an `OptionRef`.

`ZoneDecl.edges` is present only for a `graph` zone with at least one `edge` line. Each entry is a pair of member ids of the zone's enum, in source order, as `edge A, B` gives them. Edges are undirected, so the pair has no direction, and `["enum:City.kyoto", "enum:City.osaka"]` and its reverse are the same edge. An `edge A, B in E` line adds the edge set name as a third element: `["enum:Province.bay", "enum:Province.fjord", "by_sea"]`.

`ZoneDecl.corners` and `ZoneDecl.sides` are present only for a hex zone with a `corners of` or `sides of` line. Each is a record `{"of": comp id[], "cell_fields": FieldDecl[]}`. [Section 13.8](#138-graph-zone-with-edges) shows an example.

`ZoneDecl.shape` is a record with a `k` field.

| `k` | Other fields | Source |
| --- | --- | --- |
| `stack` | none | `stack` |
| `set` | none | `set` |
| `slots` | `n: Expr` | `slots N` |
| `grid` | `w: Expr`, `h: Expr` | `grid W by H` |
| `hex` | `radius: Expr` | `hex radius R` |
| `graph` | `enum: enum id` | `graph E` |

## 6. Flow nodes

`FlowDecl.body` and the `body` of each container node are arrays of flow nodes. The flow cursor ([SPEC 12.1](SPEC.md#121-state)) refers to flow nodes by id.

| Kind | Fields | Source | SPEC |
| --- | --- | --- | --- |
| `Phase` | `name`, `body: FlowNode[]`, `label`? | `phase NAME:` | [8.1](SPEC.md#81-nodes) |
| `Rounds` | `n: Expr`, `body` | `rounds N:` | 8.1 |
| `Repeat` | `n: Expr`, `body` | `repeat N:` | 8.1 |
| `RepeatUntil` | `until: Expr`, `body` | `repeat until C:` | 8.1 |
| `Turns` | `from: Expr`, `dir`, `once: bool`, `until: Expr`?, `skip: Lambda`?, `allow: act id[]`?, `actions: Expr`?, `free: act id[]`? | `turns from E ...:` | [8.2](SPEC.md#82-turn-order), [8.3](SPEC.md#83-turns) |
| `Turn` | `player: Expr`, `allow: act id[]`?, `actions: Expr`?, `free: act id[]`? | `turn E:` | [8.2](SPEC.md#82-turn-order), 8.3 |
| `Do` | `body: Block` | `do:` | 8.1 |
| `Simultaneous` | `actions: act id[]`, `per: Lambda`?, `for: Expr` | `simultaneous A, B per E for S` | 8.1, [9.3](SPEC.md#93-simultaneous-actions), [12.6](SPEC.md#126-simultaneous-resolution) |

`Turns.dir` is `clockwise` or `counterclockwise`. `Turns.skip` is a lambda over the player. `Simultaneous.per` is a lambda over the participant, and is absent without `per`. `Turns.allow` and `Turn.allow` are absent when the source has no `allow` line, and `free` when it has no `free` line.

`simultaneous hold_unit, move_unit, support_unit per units(it)`, with the default `for` made explicit:

```json
{"kind": "Simultaneous", "id": "f40", "actions": ["act:hold_unit", "act:move_unit", "act:support_unit"],
 "per": {"kind": "Lambda", "id": "f41", "param": {"kind": "Binder", "id": "f42", "t": "player"},
  "body": {"kind": "Call", "id": "f43", "t": {"list": {"comp": ["comp:Unit"]}}, "fn": "fn:units", "args": [
   {"kind": "Local", "id": "f44", "t": "player", "ref": "f42"}]}},
 "for": {"kind": "Name", "id": "f45", "t": {"list": "player"}, "name": "players"}}
```

## 7. Statements

A block is a `Block` node. Every statement list in the IR is a `Block`, so every continuation frame can name its block by id.

| Kind | Fields | Source | SPEC |
| --- | --- | --- | --- |
| `Block` | `stmts: Stmt[]` | an indented block | [12.5](SPEC.md#125-ask-suspension-and-resumption) |
| `Let` | `bind: Binder`, `value: Expr` | `let x = E` | [7](SPEC.md#7-effects) |
| `Set` | `target: Expr`, `op`, `value: Expr` | `set L = E`, `+=`, `-=` | 7 |
| `Move` | `item: Expr`, `to: Expr` | `move X to D` | 7 |
| `Put` | `comp: comp id`, `n: Expr`, `fields: {field, value}[]`, `to: Expr` | `put N T(f: E) to D` | 7 |
| `Draw` | `n: Expr`, `from: Expr`, `to: Expr` | `draw N from Z to D` | 7 |
| `Shuffle` | `zone: Expr` | `shuffle Z` | 7 |
| `Roll` | `bind: Binder`, `dice: Expr`, `sides: int` | `let x = roll N dK` | 7 |
| `Random` | `bind: Binder`, `n: Expr`, `from: Expr` | `let x = random N from S` | 7 |
| `Ask` | `bind: Binder`, `player: Expr`, `each`?, `pick`, `public_options: bool`?, `label`? | `let x = ask P: pick C from S`, `let x = ask each p in S: pick C from O` | [7.1](SPEC.md#71-ask), [7.2](SPEC.md#72-asks-to-several-players) |
| `Reveal` | `item: Expr`, `to: Expr` | `reveal X to P` | 7 |
| `Remove` | `item: Expr` | `remove X` | 7 |
| `EndTurn` | none | `end turn` | 7, 8.3 |
| `If` | `branches: {cond, body}[]`, `else: Block`? | `if`, `elif`, `else` | 7 |
| `ForEach` | `bind: Binder`, `src: Expr`, `body: Block` | `for each x in S:` | 7 |
| `Match` | `subject: Expr`, `cases: {members, body}[]`, `else: Block`? | `match E:` | 7 |
| `CallProc` | `proc: def id`, `args: Expr[]` | `name(args)` | [5.7](SPEC.md#57-procedures) |

Notes:

- `Move.to` and `Put.to` have a zone, cell, or `"position"` type. `Move.item` is a piece or a collection of pieces. A zone in `item` is wrapped in `Elements`, so `move lot to buyer.won` moves the pieces of `lot`.
- `Put.fields` lists the fields that the source gives. Each other field takes its `default`.
- The type of `Roll.bind` and `Random.bind` tells one value from a list.
- `Match` case `members` holds `enum:E.m` ids.
- `pass` has no node. A block that holds only `pass` is a `Block` whose `stmts` is empty.

### 7.1 Set operators

`Set.op` names the operation. The checker picks it from the target type and the value type.

| `op` | Target type | Value type | Source |
| --- | --- | --- | --- |
| `assign` | any | the target type | `set L = E` |
| `add` | int or range | int | `set L += E` |
| `sub` | int or range | int | `set L -= E` |
| `insert` | `set of T` | `T` | `set L += E` |
| `insert_all` | `set of T` | a collection of `T` | `set L += E` |
| `delete` | `set of T` | `T` | `set L -= E` |
| `delete_all` | `set of T` | a collection of `T` | `set L -= E` |
| `append` | `list of T` | `T` | `set L += E` |
| `append_all` | `list of T` | a collection of `T` | `set L += E` |

A store into a range-typed target clamps the result to the nearest bound ([SPEC 4.1](SPEC.md#41-primitive-types)). This holds for `assign`, `add`, and `sub`. A store into a `strict` target outside its bounds is a rule fault instead. The IR has no node for the clamp, and the engine records each clamp in the match diagnostics for the creator.

`Set.target` is a `VarRef`, a `PlayerVar`, a `Field` of a variable field or a cell field, or an `Index` with `"mode": "map"`.

### 7.2 Ask

The `id` of an `Ask` is `ask:` followed by its full name `OWNER.NAME` ([SPEC 7.1](SPEC.md#71-ask)). `OWNER` is the enclosing action, procedure, or named trigger. For an ask written directly in a flow `do` block, `OWNER` is the enclosing phase. A `PromptDecl` refers to the ask by this id.

`Ask.pick` is a record with `count` and `from`. `from` is the option collection. `count` is a record with a `mode` field.

| `mode` | Other fields | Source | Result type |
| --- | --- | --- | --- |
| `one` | none | `pick 1` | `T` |
| `exact` | `n: Expr` | `pick N` | `list of T` |
| `range` | `lo: Expr`, `hi: Expr` | `pick a..b` | `list of T` |
| `up_to` | `n: Expr` | `pick up to N` | `list of T` |
| `order` | none | `pick order` | `list of T` |

`each` is present only for `ask each p in S` ([SPEC 7.2](SPEC.md#72-asks-to-several-players)). It is a record `{binder: Binder, players: Expr}`. `binder` is the `Binder` of `p`, of type `"player"`. `players` is `S`, of type `{"list": "player"}`. When `S` is a `Filter`, its lambda binder is named `p` too, as for an action parameter ([CHECKER.md section 3.2](CHECKER.md#32-where-and-parameter-names)). `player` is then a `Local` that refers to `binder`, and the count and `from` may refer to it. The type of `bind` is `{"map": ["player", {"list": T}]}` for every count.

`public_options` is `true` when the checker proved that the option collection and the count read only public data ([SPEC 7.1](SPEC.md#71-ask)). Only then may the engine take the single possible answer without asking. The field is omitted otherwise. The checker writes it, also for IR that a tool wrote ([CHECKER.md section 9.8](CHECKER.md#98-public-options)).

## 8. Expressions

Every expression node has `t`.

### 8.1 Literals

| Kind | Fields | Source |
| --- | --- | --- |
| `IntLit` | `v: int` | `42` |
| `BoolLit` | `v: bool` | `true` |
| `NoneLit` | none | `none` |
| `ListLit` | `items: Expr[]` | `[1, 2]`, `[]` |
| `StrLit` | `v: string` | `"art/back.png"` (views only). Its `t` is `"string"`, `"text"`, or `"color"`, from the position it stands in. |
| `TextLit` | `entries: [lang, string or Interp][]` | `{en: "Pass", ja: "パス"}` (views only) |
| `Interp` | `mode`, `parts: (string or Expr)[]` | `"art/gem_{.color}.png"` (views only) |

`Interp.mode` is `asset` or `text`. In `asset` mode an enum value becomes its member name. In `text` mode it becomes its label in the viewer's language ([SPEC 3.6](SPEC.md#36-literals)). In both modes an integer becomes its decimal digits, a boolean becomes `true` or `false`, and `none` becomes the empty string. The checker sets the mode from the prop that receives the string. The escapes `\{` and `\}` are resolved, so `parts` holds plain characters.

### 8.2 References

| Kind | Fields | Source |
| --- | --- | --- |
| `Local` | `ref: binder id` | a local name, a parameter, `it`, or the subject in `.name` |
| `Name` | `name` | a built-in name (table below) |
| `ZoneRef` | `zone: zone id` | `market` |
| `VarRef` | `var: var id` | `first_player` |
| `OptionRef` | `option: opt id` | `goal`, in rules and in views |
| `PlayerZone` | `player: Expr`, `zone: zone id`, `opt`? | `p.hand` |
| `PlayerVar` | `player: Expr`, `var: var id`, `opt`? | `p.coins` |
| `PlayerOption` | `player: Expr`, `option: opt id`, `opt`? | `p.role`, for a per-player option |
| `EnumRef` | `member: enum member id` | `ruby`, `Building.cottage` |
| `EnumAll` | `enum: enum id` | `Building` as an expression |
| `PhaseRef` | `name` | a phase name in an event pattern. Its `t` is `"phase"`. |
| `ActionRef` | `action: act id` | an action name in an event pattern or as the first argument of `can_act`. Its `t` is `"action"`. |
| `PropRef` | `prop: prop id` | a prop inside a part's `fallback` |

`Name.name` is one of these built-in names ([SPEC 6.4](SPEC.md#64-built-in-names)).

| `name` | `t` | Available in |
| --- | --- | --- |
| `players` | `{"list": "player"}` | rules, view |
| `player_count` | `"int"` | rules, view |
| `current` | `"player"` in rules, `{"opt": "player"}` in a view | rules, view |
| `turn_number` | `"int"` | rules, view |
| `round_number` | `"int"` | rules, view |
| `flow_done` | `"bool"` | rules |
| `me` | `"player"` | view |
| `timer` | `"timer"` | view |
| `width`, `height` | `"int"` | view `when` |
| `owner` | `"player"` | a `shown_to` set, a `LobbyDecl` condition |

### 8.3 Member access

| Kind | Fields | Source |
| --- | --- | --- |
| `Field` | `obj: Expr`, `field: id`, `opt`? | a component field `g.color`, a cell field `c.blocked`, an enum data field `plan.vp` |
| `Member` | `obj: Expr`, `name`, `opt`? | a built-in member (table below) |
| `Index` | `obj: Expr`, `mode`, `args: Expr[]` | `x[i]`, `z[x, y]` |

`opt: true` marks `?.` access ([SPEC 4.6](SPEC.md#46-optional-types)). `obj` then has an optional type. The node yields `none` when `obj` is `none`. Its `t` is the optional form of the member type. `c.top?.owner` is a `Field` with `"opt": true` whose `obj` is a `Member` named `top`. Plain access on an optional `obj` is `E0201`, so a valid document never has one.

`Member.name` is one of these built-in members. The type of `obj` selects the meaning.

| `obj` type | `name` values | SPEC |
| --- | --- | --- |
| piece | `location`, `position` | [4.3](SPEC.md#43-components-and-pieces) |
| cell | `pieces`, `count`, `empty`, `top`, `location`, plus `x`, `y` (grid), `q`, `r` (hex), `node` (graph). A corner or side has the first five. | [4.5](SPEC.md#45-cells) |
| zone | `count`, `empty`, `pieces`, `cells` (spatial), `corners` and `sides` (hex), `top` (stack) | [4.8](SPEC.md#48-zones-as-collections) |
| list, set, map | `count` | [4.7](SPEC.md#47-collections) |
| player | `seat`, plus `color` (type `"color"`), `name`, `submitted`, `connected` (views only) | [4.4](SPEC.md#44-players), [15.2](SPEC.md#152-view-scope) |
| timer | `remaining_ms`, `total_ms`, `running` | [6.4](SPEC.md#64-built-in-names) |

`Index.mode` names the kind of indexing.

| `mode` | `obj` | `args` | Source |
| --- | --- | --- | --- |
| `list` | a list | one int | `players[0]` |
| `map` | a map | one key | `p.stock[grain]` |
| `slot` | a `slots` zone | one int | `market[2]` |
| `grid` | a `grid` zone | column, row | `board[1, 2]` |
| `hex` | a `hex` zone | `q`, `r` | `board[0, -1]` |
| `graph` | a `graph` zone | one enum member | `board[s]` |

### 8.4 Operators

| Kind | Fields | Source |
| --- | --- | --- |
| `Bin` | `op`, `l: Expr`, `r: Expr` | binary operators |
| `Not` | `v: Expr` | `not E` |
| `Neg` | `v: Expr` | `-E` |
| `Is` | `v: Expr`, `comp: comp id` | `x is Card` |
| `Range` | `lo: Expr`, `hi: Expr` | `a..b` as an expression, type `{"list": "int"}` |
| `Cond` | `cond: Expr`, `then: Expr`, `else: Expr` | `A if C else B` |

`Bin.op` is one of `or`, `and`, `==`, `!=`, `<`, `<=`, `>`, `>=`, `in`, `not_in`, `+`, `-`, `*`, `//`, and `%`. `and` and `or` stop early ([SPEC 6.1](SPEC.md#61-precedence)).

### 8.5 Collection nodes

| Kind | Fields | Meaning | SPEC |
| --- | --- | --- | --- |
| `Filter` | `src: Expr`, `pred: Lambda` | `S where P`, `S as x where P` | [6.3](SPEC.md#63-implicit-subject), [13.2](SPEC.md#132-how-each-construct-becomes-finite) |
| `Elements` | `src: Expr` | A zone or a cell used as a collection. A container zone gives its pieces in zone order, a spatial zone its cells in canonical order, a cell its pieces. | [4.8](SPEC.md#48-zones-as-collections) |
| `ToSet` | `src: Expr` | A list used as a set. Drops duplicates. | [4.9](SPEC.md#49-subtyping-and-conversions) |
| `MapFill` | `value: Expr` | A map with every key set to `value`. Appears only as a map initializer or default. | [4.7](SPEC.md#47-collections) |

### 8.6 Calls and lambdas

| Kind | Fields | Source |
| --- | --- | --- |
| `Call` | `fn: fn id`, `args: Expr[]` | `score(p)` |
| `BCall` | `fn`, `args: (Expr or Lambda)[]`, `default: Expr`?, `edge_set: string`? | a built-in function. `edge_set` is the `E` of `adjacent(c, E)`. |
| `Lambda` | `param: Binder`, `acc: Binder`?, `body: Expr` | a per-element argument, a predicate, a rank key, `skip when`, or the `per` set of `simultaneous`. `acc` is present only on the third argument of `reduce`, and binds the `as` name of its start value. |

A `Lambda` is not an expression and has no `t`. It appears only where this document names it.

`BCall.fn` is a built-in function from [SPEC 6.5](SPEC.md#65-built-in-functions). The per-element arguments are lambdas.

| `fn` | `args` | Lambda positions |
| --- | --- | --- |
| `count`, `any` | `S` or `S, P` | 2 |
| `all` | `S, P` | 2 |
| `sum` | `S, f` | 2 |
| `max_of`, `min_of` | `S, f`, plus `default` | 2 |
| `max_by`, `min_by`, `sort_by` | `S, f1, f2, ...` | 2 and later |
| `values` | `S, f` | 2 |
| `distinct` | `S` | none |
| `concat` | `a, b, ...` | none |
| `reduce` | `S, init, f` | 3, with `acc` |
| `first`, `last` | `S` | none |
| `subsets` | `S, a..b` (a `Range`) | none |
| `bags` | `S, a..b` (a `Range`) | none |
| `min`, `max` | `a, b` | none |
| `abs` | `a` | none |
| `can_act` | `A, p`, with `A` an `ActionRef` | none |
| `others`, `left_of`, `right_of` | `p` | none |
| `adjacent` | `c`, with `edge_set` for `adjacent(c, E)` | none |
| `corners`, `sides` | `x` | none |
| `lines` | `z, n` | none |
| `groups` | `S` | none |
| `connected` | `a, b, S` | none |
| `group_of` | `c, S` | none |
| `neighbors` | `S` | none |
| `between` | `a, b` | none |
| `distance` | `a, b` | none |
| `longest_trail` | `S, P` | 2 |
| `bottom` | `z` | none |

## 9. Triggers and event patterns

| Field of `TriggerDecl` | Type | Meaning |
| --- | --- | --- |
| `name` | string | The `as` name. Omitted for an unnamed trigger. |
| `event` | string | The event name. |
| `patterns` | `Pattern[]` | One pattern per event parameter. |
| `when` | `Expr` | The condition. Optional. |
| `body` | `Block` | The effects. |

`event` is one of these names ([SPEC 10.1](SPEC.md#101-events)).

| Event | Parameters and types |
| --- | --- |
| `enter`, `leave` | `piece: {"comp": [...]}`, `zone: {"zone": Z}` |
| `shuffled` | `zone` |
| `revealed` | `piece`, `player: "player"` |
| `rolled` | `total: "int"` |
| `turn_start`, `turn_end` | `p: "player"` |
| `round_start`, `round_end` | `n: "int"` |
| `phase_start`, `phase_end` | `name: "phase"` |
| `action_done` | `name: "action"`, `p: "player"` |

The piece binder of `enter` and `leave` ranges over the components that the pattern's zone can hold. With `PZone(Z)` or `PPlayerZone(Z, p)` in the zone position, `comp` lists the components of `Z`, in the order of the zone declaration. With `PAny` there, it lists every component that some zone can hold. The `piece` of `revealed` lists every component. So in `on enter(g, p.vault)` of `gem_market.kmj`, `g` is a `Gem`, because `vault` holds only gems.

Pattern nodes ([SPEC 10.2](SPEC.md#102-patterns)):

| Kind | Fields | Source | Matches |
| --- | --- | --- | --- |
| `PAny` | none | `_` | Anything. |
| `PBind` | `bind: Binder` | `g` | Anything, and binds it. |
| `PZone` | `zone: zone id` | `market` | That global zone. |
| `PPlayerZone` | `zone: zone id`, `bind: Binder` | `p.vault` | Any player's zone, and binds the player. |
| `PValue` | `value: EnumRef, PhaseRef, ActionRef, or IntLit` | `cash`, `placement`, `play`, `3` | That value. |

The type of `PValue.value` must equal the type of its event parameter. So a `PhaseRef` fits only the `name` of `phase_start` and `phase_end`, an `ActionRef` only the `name` of `action_done`, and an `IntLit` only `n` of `round_start` and `round_end` and `total` of `rolled`. No event in [SPEC 10.1](SPEC.md#101-events) has an enum parameter, so an `EnumRef` fits no event parameter. `on round_start(3)` matches the start of the third round.

## 10. End clauses

| Field of `EndDecl` | Type | Meaning |
| --- | --- | --- |
| `after` | string | The phase name of `end after P`. Omitted when the source has none. |
| `when` | `Expr` | The condition. |
| `reads_current` | bool | `true` when the condition or the outcome reads `current`, directly or through a function. Omitted otherwise. The checker writes it ([CHECKER.md section 7.4](CHECKER.md#74-checks)). |
| `outcome` | `Winner`, `Draw`, `Rank`, or `Score` | The result. |

| Kind | Fields | Source |
| --- | --- | --- |
| `Winner` | `who: Expr` (a player or a collection of players) | `winner E` |
| `Draw` | none | `draw` |
| `Rank` | `keys: Lambda[]` (each over the player) | `rank by K1, K2` |
| `Score` | `value: Expr` (an int) | `score E` |

## 11. Parts

| Kind | Fields | Source | SPEC |
| --- | --- | --- | --- |
| `PartDecl` | `name`, `module: string`, `props: PropDecl[]`, `events: PartEventDecl[]`, `fallback: PartNode`?, `label`? | `part P from "m.ts":` | [16.1](SPEC.md#161-declaration) |
| `PropDecl` | `name`, `t` | `coins: int`, `caption: text`, `tint: color` | 16.1 |
| `PartEventDecl` | `name`, `params: Binder[]` | `commit(amount: int)` | 16.1, [16.4](SPEC.md#164-events) |

`PropDecl.t` can be `"text"` or `"color"`, besides the types of [section 3](#3-type-encoding) ([SPEC 15.2](SPEC.md#152-view-scope)). The host resolves a `"text"` prop to a string in the viewer's language before it reaches the part ([parts-api.d.ts](parts-api.d.ts)).

`fallback` is a `PartNode` without children and without `as`. Its arguments read the props through `PropRef`.

## 12. Views

| Kind | Fields | Source | SPEC |
| --- | --- | --- | --- |
| `ViewDecl` | `name`?, `extends: view id`?, `when: Expr`?, `layout: LayoutNode`?, `looks: LookDecl[]`, `bindings: BindingDecl[]`, `prompts: PromptDecl[]` | `view NAME extends P when C:` | [15.1](SPEC.md#151-structure) |
| `PartNode` | `part: part or builtin id`, `args: Expr[]`, `props: {prop, value}[]`, `as`?, `children: LayoutNode[]`? | `Row(market, show_empty: true)` | [15.3](SPEC.md#153-layout) |
| `Slot` | `name`, `children: LayoutNode[]` | `top:` inside `Table` | 15.3 |
| `LForEach` | `bind: Binder`, `src: Expr`, `children` | `for each p in others(me):` | 15.3 |
| `LIf` | `cond: Expr`, `then: LayoutNode[]`, `else: LayoutNode[]`? | `if p.submitted:` | 15.3 |
| `LookDecl` | `target`, `template: part or builtin id`, `subject: Binder`, `args: Expr[]`, `props: {prop, value}[]` | `look T as Template(...)` | [15.4](SPEC.md#154-looks) |
| `BindingDecl` | `gesture`, `action: act id`, `args: Expr[]` | `on GESTURE -> action(args)` | [15.5](SPEC.md#155-gesture-bindings) |
| `PromptDecl` | `for: act or ask id`, `text: Expr` | `prompt for play.victim: TEXT` | [15.7](SPEC.md#157-prompts) |

Notes:

- `PartNode.args` holds the positional arguments in order. `PartNode.props` holds the named arguments, each resolved to a prop id. A look written as a block of `name: expr` lines has only `props`.
- `ViewDecl.extends` refers to the parent view. The client copies the parent's looks, bindings, and prompts into the child ([SPEC 15.10](SPEC.md#1510-views-for-screen-sizes)). The IR does not copy them.
- `BindingDecl.args` may be shorter than the action's parameter list. The arguments fill the first parameters, and the client prompts for the rest.

`LookDecl.target` is a record with a `k` field.

| `k` | Other fields | Source | Subject |
| --- | --- | --- | --- |
| `face` | `comp: comp id` | `look T as` | the piece |
| `back` | `comp: comp id` | `look T back as` | the piece, public fields only |
| `cell` | `zone: zone id` | `look Cell of Z as` | the cell |

Gesture nodes:

| Kind | Fields | Source |
| --- | --- | --- |
| `Tap` | `source` | `tap x in S` |
| `Drag` | `from: source`, `to: source` | `drag a in S to b in T` |
| `Select` | `source`, `confirm: Expr` | `select xs in S, confirm TEXT` |
| `Button` | `text: Expr` | `button TEXT` |
| `PartEvent` | `instance: string`, `event: pevent id`, `binds: Binder[]` | `inst.event(names)` |

A `source` is a record `{bind?, src}`. `bind` is a `Binder` and is omitted for `_` or when the source has no `name in`. `src` is the checked source expression. A zone used as its elements is wrapped in `Elements`.

`PartEvent.instance` is the `as` name of a `PartNode` in the layout of the active view. It is a name, not an id, because an inherited binding resolves against the child layout.

## 13. Examples

The examples are fragments. Ids are unique within each example.

### 13.1 Tic-tac-toe place action

Source, from `tic_tac_toe.kmj`:

```
action place(c in board where .empty):
  label en: "Place a mark", ja: "印を置く"
  do:
    put Mark(owner: current) to c
```

```json
{"kind": "ActionDecl", "id": "act:place", "name": "place", "simultaneous": false,
 "label": [["en", "Place a mark"], ["ja", "印を置く"]],
 "params": [
  {"kind": "Binder", "id": "act:place.c", "name": "c", "t": {"cell": "zone:board"},
   "domain": {"kind": "Filter", "id": "n1", "t": {"list": {"cell": "zone:board"}},
    "src": {"kind": "Elements", "id": "n2", "t": {"list": {"cell": "zone:board"}},
     "src": {"kind": "ZoneRef", "id": "n3", "t": {"zone": "zone:board"}, "zone": "zone:board"}},
    "pred": {"kind": "Lambda", "id": "n4",
     "param": {"kind": "Binder", "id": "n5", "t": {"cell": "zone:board"}},
     "body": {"kind": "Member", "id": "n6", "t": "bool", "name": "empty",
      "obj": {"kind": "Local", "id": "n7", "t": {"cell": "zone:board"}, "ref": "n5"}}}}}],
 "body": {"kind": "Block", "id": "n8", "stmts": [
  {"kind": "Put", "id": "n9", "comp": "comp:Mark",
   "n": {"kind": "IntLit", "id": "n10", "t": "int", "v": 1},
   "fields": [{"field": "comp:Mark.owner", "value": {"kind": "Name", "id": "n11", "t": "player", "name": "current"}}],
   "to": {"kind": "Local", "id": "n12", "t": {"cell": "zone:board"}, "ref": "act:place.c"}}]}}
```

### 13.2 Gem market thief asks

Source, the `thief` case of `play` in `gem_market.kmj`:

```
thief:
  let victim = ask current: pick 1 from others(current) where .vault.count > 0
    label en: "Rob whom?", ja: "誰から奪う?"
  let loot = ask victim: pick 1 from victim.vault
    label en: "Hand over a gem", ja: "渡す宝石を選ぶ"
  move loot to current.vault
```

The `Block` below is the body of that `Match` case. The second ask reads the binder of the first. [Section 14.3](#143-continuation-frames) shows the continuation while the second ask waits.

```json
{"kind": "Block", "id": "b_thief", "stmts": [
 {"kind": "Ask", "id": "ask:play.victim",
  "bind": {"kind": "Binder", "id": "n1", "name": "victim", "t": "player"},
  "player": {"kind": "Name", "id": "n2", "t": "player", "name": "current"},
  "pick": {"count": {"mode": "one"},
   "from": {"kind": "Filter", "id": "n3", "t": {"list": "player"},
    "src": {"kind": "BCall", "id": "n4", "t": {"list": "player"}, "fn": "others",
     "args": [{"kind": "Name", "id": "n5", "t": "player", "name": "current"}]},
    "pred": {"kind": "Lambda", "id": "n6",
     "param": {"kind": "Binder", "id": "n7", "t": "player"},
     "body": {"kind": "Bin", "id": "n8", "t": "bool", "op": ">",
      "l": {"kind": "Member", "id": "n9", "t": "int", "name": "count",
       "obj": {"kind": "PlayerZone", "id": "n10", "t": {"zone": "zone:vault"}, "zone": "zone:vault",
        "player": {"kind": "Local", "id": "n11", "t": "player", "ref": "n7"}}},
      "r": {"kind": "IntLit", "id": "n12", "t": "int", "v": 0}}}}},
  "label": [["en", "Rob whom?"], ["ja", "誰から奪う?"]]},
 {"kind": "Ask", "id": "ask:play.loot",
  "bind": {"kind": "Binder", "id": "n13", "name": "loot", "t": {"comp": ["comp:Gem"]}},
  "player": {"kind": "Local", "id": "n14", "t": "player", "ref": "n1"},
  "pick": {"count": {"mode": "one"},
   "from": {"kind": "Elements", "id": "n15", "t": {"list": {"comp": ["comp:Gem"]}},
    "src": {"kind": "PlayerZone", "id": "n16", "t": {"zone": "zone:vault"}, "zone": "zone:vault",
     "player": {"kind": "Local", "id": "n17", "t": "player", "ref": "n1"}}}},
  "label": [["en", "Hand over a gem"], ["ja", "渡す宝石を選ぶ"]]},
 {"kind": "Move", "id": "n18",
  "item": {"kind": "Local", "id": "n19", "t": {"comp": ["comp:Gem"]}, "ref": "n13"},
  "to": {"kind": "PlayerZone", "id": "n20", "t": {"zone": "zone:vault"}, "zone": "zone:vault",
   "player": {"kind": "Name", "id": "n21", "t": "player", "name": "current"}}}]}
```

### 13.3 Gem market set bonus trigger

Source, from `gem_market.kmj`:

```
on enter(g, p.vault) as set_bonus when g.color not in p.claimed and count(p.vault, .color == g.color) >= 3:
  set p.claimed += g.color
  let bonus = ask p: pick 1 from Bonus
    label en: "Choose a set bonus", ja: "セットのボーナスを選ぶ"
  match bonus:
    cash:
      set p.coins += 3
    order:
      draw 1 from order_deck to p.hand
```

```json
{"kind": "TriggerDecl", "id": "trig:set_bonus", "name": "set_bonus", "event": "enter",
 "patterns": [
  {"kind": "PBind", "id": "t1", "bind": {"kind": "Binder", "id": "t2", "name": "g", "t": {"comp": ["comp:Gem"]}}},
  {"kind": "PPlayerZone", "id": "t3", "zone": "zone:vault", "bind": {"kind": "Binder", "id": "t4", "name": "p", "t": "player"}}],
 "when": {"kind": "Bin", "id": "t5", "t": "bool", "op": "and",
  "l": {"kind": "Bin", "id": "t6", "t": "bool", "op": "not_in",
   "l": {"kind": "Field", "id": "t7", "t": {"enum": "enum:Color"}, "field": "comp:Gem.color",
    "obj": {"kind": "Local", "id": "t8", "t": {"comp": ["comp:Gem"]}, "ref": "t2"}},
   "r": {"kind": "PlayerVar", "id": "t9", "t": {"set": {"enum": "enum:Color"}}, "var": "var:claimed",
    "player": {"kind": "Local", "id": "t10", "t": "player", "ref": "t4"}}},
  "r": {"kind": "Bin", "id": "t11", "t": "bool", "op": ">=",
   "l": {"kind": "BCall", "id": "t12", "t": "int", "fn": "count", "args": [
    {"kind": "Elements", "id": "t13", "t": {"list": {"comp": ["comp:Gem"]}},
     "src": {"kind": "PlayerZone", "id": "t14", "t": {"zone": "zone:vault"}, "zone": "zone:vault",
      "player": {"kind": "Local", "id": "t15", "t": "player", "ref": "t4"}}},
    {"kind": "Lambda", "id": "t16",
     "param": {"kind": "Binder", "id": "t17", "t": {"comp": ["comp:Gem"]}},
     "body": {"kind": "Bin", "id": "t18", "t": "bool", "op": "==",
      "l": {"kind": "Field", "id": "t19", "t": {"enum": "enum:Color"}, "field": "comp:Gem.color",
       "obj": {"kind": "Local", "id": "t20", "t": {"comp": ["comp:Gem"]}, "ref": "t17"}},
      "r": {"kind": "Field", "id": "t21", "t": {"enum": "enum:Color"}, "field": "comp:Gem.color",
       "obj": {"kind": "Local", "id": "t22", "t": {"comp": ["comp:Gem"]}, "ref": "t2"}}}}]},
   "r": {"kind": "IntLit", "id": "t23", "t": "int", "v": 3}}},
 "body": {"kind": "Block", "id": "t24", "stmts": [
  {"kind": "Set", "id": "t25", "op": "insert",
   "target": {"kind": "PlayerVar", "id": "t26", "t": {"set": {"enum": "enum:Color"}}, "var": "var:claimed",
    "player": {"kind": "Local", "id": "t27", "t": "player", "ref": "t4"}},
   "value": {"kind": "Field", "id": "t28", "t": {"enum": "enum:Color"}, "field": "comp:Gem.color",
    "obj": {"kind": "Local", "id": "t29", "t": {"comp": ["comp:Gem"]}, "ref": "t2"}}},
  {"kind": "Ask", "id": "ask:set_bonus.bonus",
   "bind": {"kind": "Binder", "id": "t30", "name": "bonus", "t": {"enum": "enum:Bonus"}},
   "player": {"kind": "Local", "id": "t31", "t": "player", "ref": "t4"},
   "pick": {"count": {"mode": "one"},
    "from": {"kind": "EnumAll", "id": "t32", "t": {"list": {"enum": "enum:Bonus"}}, "enum": "enum:Bonus"}},
   "label": [["en", "Choose a set bonus"], ["ja", "セットのボーナスを選ぶ"]]},
  {"kind": "Match", "id": "t33",
   "subject": {"kind": "Local", "id": "t34", "t": {"enum": "enum:Bonus"}, "ref": "t30"},
   "cases": [
    {"members": ["enum:Bonus.cash"], "body": {"kind": "Block", "id": "t35", "stmts": [
     {"kind": "Set", "id": "t36", "op": "add",
      "target": {"kind": "PlayerVar", "id": "t37", "t": "int", "var": "var:coins",
       "player": {"kind": "Local", "id": "t38", "t": "player", "ref": "t4"}},
      "value": {"kind": "IntLit", "id": "t39", "t": "int", "v": 3}}]}},
    {"members": ["enum:Bonus.order"], "body": {"kind": "Block", "id": "t40", "stmts": [
     {"kind": "Draw", "id": "t41",
      "n": {"kind": "IntLit", "id": "t42", "t": "int", "v": 1},
      "from": {"kind": "ZoneRef", "id": "t43", "t": {"zone": "zone:order_deck"}, "zone": "zone:order_deck"},
      "to": {"kind": "PlayerZone", "id": "t44", "t": {"zone": "zone:hand"}, "zone": "zone:hand",
       "player": {"kind": "Local", "id": "t45", "t": "player", "ref": "t4"}}}]}}]}]}}
```

### 13.4 Harvest hall flow

Source, from `harvest_hall.kmj`:

```
flow:
  rounds 5:
    phase placement:
      turns from first_player clockwise until all(players, .pool.count == 0) or not any(board, .count < capacity(.node)) skip when .pool.count == 0:
        allow: place
        actions: 1
    phase harvest:
      do:
        for each s in Space:
          for each w in board[s]:
            resolve(s, w.owner)
    phase upkeep:
      do:
        for each w in board.pieces:
          move w to w.owner.pool
        for each p in players:
          feed(p)
```

`board[s]` is a cell of a graph zone. `for each w in board[s]` iterates its pieces, so the source is wrapped in `Elements`. `board.pieces` is a zone member and has no wrapper.

```json
{"kind": "FlowDecl", "id": "flow", "body": [
 {"kind": "Rounds", "id": "f1", "n": {"kind": "IntLit", "id": "f2", "t": "int", "v": 5}, "body": [
  {"kind": "Phase", "id": "f3", "name": "placement", "body": [
   {"kind": "Turns", "id": "f4",
    "from": {"kind": "VarRef", "id": "f5", "t": "player", "var": "var:first_player"},
    "dir": "clockwise", "once": false,
    "until": {"kind": "Bin", "id": "u59", "t": "bool", "op": "or",
     "l": {"kind": "BCall", "id": "f6", "t": "bool", "fn": "all", "args": [
     {"kind": "Name", "id": "f7", "t": {"list": "player"}, "name": "players"},
     {"kind": "Lambda", "id": "f8", "param": {"kind": "Binder", "id": "f9", "t": "player"},
      "body": {"kind": "Bin", "id": "f10", "t": "bool", "op": "==",
       "l": {"kind": "Member", "id": "f11", "t": "int", "name": "count",
        "obj": {"kind": "PlayerZone", "id": "f12", "t": {"zone": "zone:pool"}, "zone": "zone:pool",
         "player": {"kind": "Local", "id": "f13", "t": "player", "ref": "f9"}}},
       "r": {"kind": "IntLit", "id": "f14", "t": "int", "v": 0}}}]},
     "r": {"kind": "Not", "id": "u60", "t": "bool", "v": {"kind": "BCall", "id": "u61", "t": "bool", "fn": "any", "args": [
      {"kind": "Elements", "id": "u62", "t": {"list": {"cell": "zone:board"}},
       "src": {"kind": "ZoneRef", "id": "u63", "t": {"zone": "zone:board"}, "zone": "zone:board"}},
      {"kind": "Lambda", "id": "u64", "param": {"kind": "Binder", "id": "u65", "t": {"cell": "zone:board"}},
       "body": {"kind": "Bin", "id": "u66", "t": "bool", "op": "<",
        "l": {"kind": "Member", "id": "u67", "t": "int", "name": "count",
         "obj": {"kind": "Local", "id": "u68", "t": {"cell": "zone:board"}, "ref": "u65"}},
        "r": {"kind": "Call", "id": "u69", "t": "int", "fn": "fn:capacity", "args": [
         {"kind": "Member", "id": "u70", "t": {"enum": "enum:Space"}, "name": "node",
          "obj": {"kind": "Local", "id": "u71", "t": {"cell": "zone:board"}, "ref": "u65"}}]}}}]}}},
    "skip": {"kind": "Lambda", "id": "f15", "param": {"kind": "Binder", "id": "f16", "t": "player"},
     "body": {"kind": "Bin", "id": "f17", "t": "bool", "op": "==",
      "l": {"kind": "Member", "id": "f18", "t": "int", "name": "count",
       "obj": {"kind": "PlayerZone", "id": "f19", "t": {"zone": "zone:pool"}, "zone": "zone:pool",
        "player": {"kind": "Local", "id": "f20", "t": "player", "ref": "f16"}}},
      "r": {"kind": "IntLit", "id": "f21", "t": "int", "v": 0}}},
    "allow": ["act:place"],
    "actions": {"kind": "IntLit", "id": "f22", "t": "int", "v": 1}}]},
  {"kind": "Phase", "id": "f23", "name": "harvest", "body": [
   {"kind": "Do", "id": "f24", "body": {"kind": "Block", "id": "f25", "stmts": [
    {"kind": "ForEach", "id": "f26",
     "bind": {"kind": "Binder", "id": "f27", "name": "s", "t": {"enum": "enum:Space"}},
     "src": {"kind": "EnumAll", "id": "f28", "t": {"list": {"enum": "enum:Space"}}, "enum": "enum:Space"},
     "body": {"kind": "Block", "id": "f29", "stmts": [
      {"kind": "ForEach", "id": "f30",
       "bind": {"kind": "Binder", "id": "f31", "name": "w", "t": {"comp": ["comp:Worker"]}},
       "src": {"kind": "Elements", "id": "f32", "t": {"list": {"comp": ["comp:Worker"]}},
        "src": {"kind": "Index", "id": "f33", "t": {"cell": "zone:board"}, "mode": "graph",
         "obj": {"kind": "ZoneRef", "id": "f34", "t": {"zone": "zone:board"}, "zone": "zone:board"},
         "args": [{"kind": "Local", "id": "f35", "t": {"enum": "enum:Space"}, "ref": "f27"}]}},
       "body": {"kind": "Block", "id": "f36", "stmts": [
        {"kind": "CallProc", "id": "f37", "proc": "def:resolve", "args": [
         {"kind": "Local", "id": "f38", "t": {"enum": "enum:Space"}, "ref": "f27"},
         {"kind": "Field", "id": "f39", "t": "player", "field": "comp:Worker.owner",
          "obj": {"kind": "Local", "id": "f40", "t": {"comp": ["comp:Worker"]}, "ref": "f31"}}]}]}}]}}]}}]},
  {"kind": "Phase", "id": "f41", "name": "upkeep", "body": [
   {"kind": "Do", "id": "f42", "body": {"kind": "Block", "id": "f43", "stmts": [
    {"kind": "ForEach", "id": "f44",
     "bind": {"kind": "Binder", "id": "f45", "name": "w", "t": {"comp": ["comp:Worker"]}},
     "src": {"kind": "Member", "id": "f46", "t": {"list": {"comp": ["comp:Worker"]}}, "name": "pieces",
      "obj": {"kind": "ZoneRef", "id": "f47", "t": {"zone": "zone:board"}, "zone": "zone:board"}},
     "body": {"kind": "Block", "id": "f48", "stmts": [
      {"kind": "Move", "id": "f49",
       "item": {"kind": "Local", "id": "f50", "t": {"comp": ["comp:Worker"]}, "ref": "f45"},
       "to": {"kind": "PlayerZone", "id": "f51", "t": {"zone": "zone:pool"}, "zone": "zone:pool",
        "player": {"kind": "Field", "id": "f52", "t": "player", "field": "comp:Worker.owner",
         "obj": {"kind": "Local", "id": "f53", "t": {"comp": ["comp:Worker"]}, "ref": "f45"}}}}]}},
    {"kind": "ForEach", "id": "f54",
     "bind": {"kind": "Binder", "id": "f55", "name": "p", "t": "player"},
     "src": {"kind": "Name", "id": "f56", "t": {"list": "player"}, "name": "players"},
     "body": {"kind": "Block", "id": "f57", "stmts": [
      {"kind": "CallProc", "id": "f58", "proc": "def:feed", "args": [
       {"kind": "Local", "id": "f59", "t": "player", "ref": "f55"}]}]}}]}}]}]}]}
```

### 13.5 Sealed bids simultaneous action and part event binding

Source, from `sealed_bids.kmj`:

```
phase bidding:
  simultaneous bid

simultaneous action bid(amount in 0..current.coins):
  label en: "Seal a bid", ja: "入札額を封印する"
  do:
    set current.bid = amount
```

The flow node, with the default `for` made explicit:

```json
{"kind": "Simultaneous", "id": "s1", "actions": ["act:bid"],
 "for": {"kind": "Name", "id": "s2", "t": {"list": "player"}, "name": "players"}}
```

The action:

```json
{"kind": "ActionDecl", "id": "act:bid", "name": "bid", "simultaneous": true,
 "label": [["en", "Seal a bid"], ["ja", "入札額を封印する"]],
 "params": [
  {"kind": "Binder", "id": "act:bid.amount", "name": "amount", "t": "int",
   "domain": {"kind": "Range", "id": "s3", "t": {"list": "int"},
    "lo": {"kind": "IntLit", "id": "s4", "t": "int", "v": 0},
    "hi": {"kind": "PlayerVar", "id": "s5", "t": "int", "var": "var:coins",
     "player": {"kind": "Name", "id": "s6", "t": "player", "name": "current"}}}}],
 "body": {"kind": "Block", "id": "s7", "stmts": [
  {"kind": "Set", "id": "s8", "op": "assign",
   "target": {"kind": "PlayerVar", "id": "s9", "t": "int", "var": "var:bid",
    "player": {"kind": "Name", "id": "s10", "t": "player", "name": "current"}},
   "value": {"kind": "Local", "id": "s11", "t": "int", "ref": "act:bid.amount"}}]}}
```

The part declaration, the layout instance `BidDial(coins: me.coins, sealed: me.submitted) as dial`, and the binding `on dial.commit(n) -> bid(n)`:

```json
[
 {"kind": "PartDecl", "id": "part:BidDial", "name": "BidDial", "module": "parts/bid-dial.ts",
  "props": [
   {"kind": "PropDecl", "id": "prop:BidDial.coins", "name": "coins", "t": "int"},
   {"kind": "PropDecl", "id": "prop:BidDial.sealed", "name": "sealed", "t": "bool"}],
  "events": [
   {"kind": "PartEventDecl", "id": "pevent:BidDial.commit", "name": "commit",
    "params": [{"kind": "Binder", "id": "pevent:BidDial.commit.amount", "name": "amount", "t": "int"}]}],
  "fallback": {"kind": "PartNode", "id": "v1", "part": "builtin:Counter",
   "args": [{"kind": "PropRef", "id": "v2", "t": "int", "prop": "prop:BidDial.coins"}], "props": []}},
 {"kind": "PartNode", "id": "v3", "part": "part:BidDial", "as": "dial", "args": [],
  "props": [
   {"prop": "prop:BidDial.coins", "value": {"kind": "PlayerVar", "id": "v4", "t": "int", "var": "var:coins",
    "player": {"kind": "Name", "id": "v5", "t": "player", "name": "me"}}},
   {"prop": "prop:BidDial.sealed", "value": {"kind": "Member", "id": "v6", "t": "bool", "name": "submitted",
    "obj": {"kind": "Name", "id": "v7", "t": "player", "name": "me"}}}]},
 {"kind": "BindingDecl", "id": "v8",
  "gesture": {"kind": "PartEvent", "id": "v9", "instance": "dial", "event": "pevent:BidDial.commit",
   "binds": [{"kind": "Binder", "id": "v10", "name": "n", "t": "int"}]},
  "action": "act:bid",
  "args": [{"kind": "Local", "id": "v11", "t": "int", "ref": "v10"}]}
]
```

### 13.6 Look with an interpolated asset path

Source, from `gem_market.kmj`:

```
look Gem as CardFace(title: .color, corner: .cost, badge: .points, image: "art/gem_{.color}.png")
```

`image` is an asset path, so the `Interp` has `"mode": "asset"` and `.color` becomes the member name, such as `ruby`. `title` receives an enum value, and the client shows its label.

```json
{"kind": "LookDecl", "id": "l1", "target": {"k": "face", "comp": "comp:Gem"}, "template": "builtin:CardFace",
 "subject": {"kind": "Binder", "id": "l2", "t": {"comp": ["comp:Gem"]}},
 "args": [],
 "props": [
  {"prop": "builtin:CardFace.title", "value": {"kind": "Field", "id": "l3", "t": {"enum": "enum:Color"}, "field": "comp:Gem.color",
   "obj": {"kind": "Local", "id": "l4", "t": {"comp": ["comp:Gem"]}, "ref": "l2"}}},
  {"prop": "builtin:CardFace.corner", "value": {"kind": "Field", "id": "l5", "t": {"range": [1, 5]}, "field": "comp:Gem.cost",
   "obj": {"kind": "Local", "id": "l6", "t": {"comp": ["comp:Gem"]}, "ref": "l2"}}},
  {"prop": "builtin:CardFace.badge", "value": {"kind": "Field", "id": "l7", "t": {"range": [1, 3]}, "field": "comp:Gem.points",
   "obj": {"kind": "Local", "id": "l8", "t": {"comp": ["comp:Gem"]}, "ref": "l2"}}},
  {"prop": "builtin:CardFace.image", "value": {"kind": "Interp", "id": "l9", "t": "string", "mode": "asset",
   "parts": ["art/gem_",
    {"kind": "Field", "id": "l10", "t": {"enum": "enum:Color"}, "field": "comp:Gem.color",
     "obj": {"kind": "Local", "id": "l11", "t": {"comp": ["comp:Gem"]}, "ref": "l2"}},
    ".png"]}}]}
```

### 13.7 As inside rank by

Source, from `harvest_hall.kmj`:

```
end when flow_done: rank by .vp, sum(Resource as r, .stock[r])
```

Each key is a lambda over the player. In the second key, `as r` names the binder of the inner lambda. `.stock` still reads the player, so it refers to the outer binder `e9`.

```json
{"kind": "EndDecl", "id": "e1",
 "when": {"kind": "Name", "id": "e2", "t": "bool", "name": "flow_done"},
 "outcome": {"kind": "Rank", "id": "e3", "keys": [
  {"kind": "Lambda", "id": "e4", "param": {"kind": "Binder", "id": "e5", "t": "player"},
   "body": {"kind": "PlayerVar", "id": "e6", "t": "int", "var": "var:vp",
    "player": {"kind": "Local", "id": "e7", "t": "player", "ref": "e5"}}},
  {"kind": "Lambda", "id": "e8", "param": {"kind": "Binder", "id": "e9", "t": "player"},
   "body": {"kind": "BCall", "id": "e10", "t": "int", "fn": "sum", "args": [
    {"kind": "EnumAll", "id": "e11", "t": {"list": {"enum": "enum:Resource"}}, "enum": "enum:Resource"},
    {"kind": "Lambda", "id": "e12", "param": {"kind": "Binder", "id": "e13", "name": "r", "t": {"enum": "enum:Resource"}},
     "body": {"kind": "Index", "id": "e14", "t": "int", "mode": "map",
      "obj": {"kind": "PlayerVar", "id": "e15", "t": {"map": [{"enum": "enum:Resource"}, "int"]}, "var": "var:stock",
       "player": {"kind": "Local", "id": "e16", "t": "player", "ref": "e9"}},
      "args": [{"kind": "Local", "id": "e17", "t": {"enum": "enum:Resource"}, "ref": "e13"}]}}]}}]}}
```

### 13.8 Graph zone with edges

Source, from the `graph` example in [SPEC 5.3](SPEC.md#53-zones):

```
zone map: graph City of Train, public:
  edge kyoto, osaka
  edge osaka, kobe
```

```json
{"kind": "ZoneDecl", "id": "zone:map", "name": "map", "per_player": false,
 "shape": {"k": "graph", "enum": "enum:City"},
 "of": ["comp:Train"], "vis": "public", "cell_fields": [],
 "edges": [["enum:City.kyoto", "enum:City.osaka"], ["enum:City.osaka", "enum:City.kobe"]]}
```

### 13.9 Option and its use

Source, from `gem_market.kmj`:

```
option goal: 10..20 = 15
  label en: "Points to win", ja: "勝利に必要な点数"

end when any(players, score(it) >= goal): rank by score(it), .coins
```

The option and the first part of the end clause. `goal` is an `OptionRef` with the type of the option.

```json
{"kind": "OptionDecl", "id": "opt:goal", "name": "goal", "t": {"range": [10, 20]},
 "init": {"kind": "IntLit", "id": "o1", "t": "int", "v": 15},
 "label": [["en", "Points to win"], ["ja", "勝利に必要な点数"]]}
```

```json
{"kind": "BCall", "id": "o2", "t": "bool", "fn": "any", "args": [
 {"kind": "Name", "id": "o3", "t": {"list": "player"}, "name": "players"},
 {"kind": "Lambda", "id": "o4", "param": {"kind": "Binder", "id": "o5", "t": "player"},
  "body": {"kind": "Bin", "id": "o6", "t": "bool", "op": ">=",
   "l": {"kind": "Call", "id": "o7", "t": "int", "fn": "fn:score", "args": [
    {"kind": "Local", "id": "o8", "t": "player", "ref": "o5"}]},
   "r": {"kind": "OptionRef", "id": "o9", "t": {"range": [10, 20]}, "option": "opt:goal"}}}]}
```

## 14. Runtime artifacts

These formats belong to the engine and the client. They refer to IR ids. Each uses one value encoding.

### 14.1 Values

| Type | JSON |
| --- | --- |
| int, range | a number |
| bool | `true` or `false` |
| enum member | the member id, such as `"enum:Color.ruby"` |
| Player | `{"player": seat}` |
| piece | `{"piece": id}`, or `{"handle": string}` for a piece in a zone where the viewer cannot see it, or `{"token": string}` for a piece in a variable or a field that the viewer cannot see |
| cell | `{"cell": zone id, "at": coordinates}`, plus `"player": seat` for a per-player zone. `at` is `[x, y]` for a grid, `[q, r]` for a hex zone, and a member id for a graph. |
| zone | `{"zone": zone id}`, plus `"player": seat` for a per-player zone |
| list, set | an array, in collection order |
| `"phase"` | the phase name, such as `"scoring"` |
| `"action"` | the action id |
| `none` | `null` |

A piece id is an integer that the engine assigns. A handle and a token are opaque strings ([SPEC 14.3](SPEC.md#143-piece-identity-in-projections)). A handle starts with `h:` and a token with `t:`, so the two never match. Handles and tokens appear only in messages between the server and one viewer. Engine state, the history, and continuations hold piece ids only.

In a projection, a piece held in a variable, a field of a piece, or a cell field is `{"piece": id}` when the viewer can see it. Otherwise it is `{"token": string}`, made for that place and that viewer, and so is a piece in a `count_only` zone and a removed piece. A token carries no component and no field, and it never equals a zone handle ([SEMANTICS.md section 11.4](SEMANTICS.md#114-project)). A move names a piece by an id that the viewer sees or by a handle, never by a token ([SEMANTICS.md section 11.6](SEMANTICS.md#116-pieces-in-incoming-moves)).

### 14.2 Move records

A move answers one decision ([SPEC 12.2](SPEC.md#122-decision-points)). `seq` is the sequence number of that decision. The engine rejects a move whose `seq` is not the number of an open decision. All participants of a simultaneous decision answer the same `seq`. The decision stays open until the node reveals. The asked players of an `ask each` answer the same `seq` too, each once, and the decision stays open until the last answer ([SPEC 7.2](SPEC.md#72-asks-to-several-players)).

| Field | Meaning |
| --- | --- |
| `seq` | The decision sequence number. |
| `player` | The seat of the deciding player. |
| `move` | `act`, `answer`, or `submit`. |
| `action` | For `act` and `submit`, the action id. |
| `args` | For `act` and `submit`, one value per parameter, in parameter order. |
| `orders` | For `submit` in a node with `per`, in place of `action` and `args`: one `{action, args}` object for each element of the sheet, in list order ([SPEC 12.6](SPEC.md#126-simultaneous-resolution)). The first argument of each order is its element. |
| `ask` | For `answer`, the ask id. |
| `choice` | For `answer`, one value for `pick 1`, or an array in the order of the option collection. |
| `counter` | For `submit`, the submitter's own counter ([SPEC 12.2](SPEC.md#122-decision-points)). It starts at 1 in each simultaneous node and grows with each submission. |
| `timeout` | `true` when a timeout chose the move ([SPEC 12.9](SPEC.md#129-timeouts)). Omitted otherwise. |

The history ([SPEC 12.3](SPEC.md#123-the-history)) is an array of accepted move records.

A participant of a simultaneous decision can submit again before the reveal ([SPEC 12.6](SPEC.md#126-simultaneous-resolution)). Each `submit` has the same `seq` as the first. The engine accepts a `submit` only when its `counter` is above the counter of the player's last accepted `submit` in that node, and ignores any other. So a delayed copy of an old submission cannot replace a newer one. An ignored `submit` never enters the history. The newest accepted record of a player replaces the older ones for that player, and the reveal resolves only the newest. The history keeps every accepted record in the order the engine accepted them. A `submit` with `timeout` never follows another `submit` of the same player, because a timeout chooses a move only for a participant without a submission. Its `counter` is the player's last accepted counter plus 1. In the example below, player 2 submits 4 with counter 1 and then 7 with counter 2, so the reveal resolves 7. A copy of the first message that arrives late has counter 1, and the engine ignores it.

```json
[
 {"seq": 7, "player": 0, "move": "act", "action": "act:place", "args": [{"cell": "zone:board", "at": [1, 1]}]},
 {"seq": 30, "player": 0, "move": "act", "action": "act:play", "args": [{"piece": 12}]},
 {"seq": 31, "player": 0, "move": "answer", "ask": "ask:play.victim", "choice": {"player": 1}},
 {"seq": 32, "player": 1, "move": "answer", "ask": "ask:play.loot", "choice": {"piece": 31}},
 {"seq": 55, "player": 2, "move": "submit", "action": "act:bid", "args": [4], "counter": 1},
 {"seq": 55, "player": 2, "move": "submit", "action": "act:bid", "args": [7], "counter": 2},
 {"seq": 55, "player": 0, "move": "submit", "action": "act:bid", "args": [0], "counter": 1, "timeout": true}
]
```

In a `per` node, a `submit` carries the whole sheet. Here player 1 holds the unit with id 4 and moves the unit with id 5 to the moor:

```json
{"seq": 80, "player": 1, "move": "submit", "counter": 1, "orders": [
 {"action": "act:hold_unit", "args": [{"piece": 4}]},
 {"action": "act:move_unit", "args": [{"piece": 5}, "enum:Province.moor"]}]}
```

### 14.3 Continuation frames

A suspended resolution is saved as a continuation ([SPEC 12.5](SPEC.md#125-ask-suspension-and-resumption)). The continuation is server state. It never appears in a projection. Its JSON is a view of `Exec` in [SEMANTICS.md section 2.2](SEMANTICS.md#22-the-state-record), field by field, for logs and traces. The engine stores and hashes the state record itself.

| Field | Meaning |
| --- | --- |
| `frames` | The frame stack, bottom first. |
| `queue` | The pending trigger queue, first entry first. |
| `waiting` | The waiting ask. Omitted when no ask waits. |

Each frame describes one running block.

| Field | Meaning |
| --- | --- |
| `block` | The id of the `Block` node. |
| `next` | The index in `stmts` of the next statement to run. |
| `locals` | The local bindings of the block, keyed by binder id. |
| `current` | The seat of the current player of the block. Omitted when no player is current, as in a flow `do` block. |
| `trigger` | The trigger id, only on the frame of a trigger body run from the queue. |
| `each` | For the body block of a running `ForEach`, `{"stmt": ForEach id, "remaining": [values]}`. Omitted otherwise. |

Each queue entry is `{"trigger": trigger id, "bindings": {binder id: value}, "current": seat}`, with `current` omitted when the event was raised while no player was current.

The waiting ask is `{"ask": ask id, "seq": number, "each": bool, "asks": [pending]}`. `asks` holds one entry for a plain ask, and one per player of `S` in the order of `S` for an `ask each`. A pending entry is `{"player": seat, "options": [values], "count": count, "answer": value, "auto": bool}`. `answer` is omitted until that player answers, and `auto` is `true` for an automatic answer. `options` holds the evaluated options, without duplicates, in option order. `count` is `{"mode": "one"}` for `pick 1`, `{"mode": "order"}` for `pick order`, and `{"lo": number, "hi": number}` for the clipped sizes otherwise.

In the top frame, the statement at `next - 1` is the waiting ask. In a lower frame, the statement at `next - 1` is the `If`, `ForEach`, `Match`, or `CallProc` that runs the frame above it. The block id tells the engine which body it is: an action body, a procedure body, a trigger body, a flow `do` block, or a nested block.

This continuation waits for `loot` in [section 13.2](#132-gem-market-thief-asks). Player 0 played the thief order `12` and chose player 1, whose vault holds the gems `31` and `34`. `b_play` is the body of `play`. Its statement 1 is the `Match` whose `thief` case runs `b_thief`. Both frames have player 0 as current, and neither is a trigger body.

```json
{"frames": [
  {"block": "b_play", "next": 2, "locals": {"act:play.o": {"piece": 12}}, "current": 0},
  {"block": "b_thief", "next": 2, "locals": {"n1": {"player": 1}}, "current": 0}],
 "queue": [],
 "waiting": {"ask": "ask:play.loot", "seq": 32, "each": false, "asks": [
  {"player": 1, "options": [{"piece": 31}, {"piece": 34}], "count": {"mode": "one"}, "auto": false}]}}
```

When the answer arrives, the engine binds it to the ask's binder `n13` in the top frame and continues at `next`.

### 14.4 Projected events

The server sends each viewer the events in projected form ([SPEC 14.4](SPEC.md#144-events-and-log-in-projections)). Each viewer's stream numbers its own events without gaps ([contracts.md section 3](../takuza/contracts.md#3-client-protocol)). An event is an object with `event` and one field per parameter, named as in [SPEC 10.1](SPEC.md#101-events): `piece`, `zone`, `player`, `total`, `p`, `n`, and `name`. A projected `rolled` event also has `values`, the list of each die's value, for display. A projected `enter` from `put` has `created: true`, and a projected `leave` from `remove` has `removed: true`. Values use the encoding in [section 14.1](#141-values).

A piece appears in one of two forms. Both carry the component, so the client can choose the look or the `back` look ([SPEC 14.3](SPEC.md#143-piece-identity-in-projections)).

| Form | Fields | When |
| --- | --- | --- |
| Id | `piece`, `comp`, `fields` with every field | The viewer can see the piece. |
| Handle | `handle`, `comp`, `fields` with the public fields only | The viewer cannot see the piece. |

A move event never carries a token. A token appears only where a variable or a field holds a piece ([section 14.1](#141-values)), and for a removed piece in the record of a decision ([SEMANTICS.md section 11.5](SEMANTICS.md#115-records-and-projected-events)).

`comp` is the component id. `fields` is keyed by field id. A handle stays the same while the piece stays in one hidden container. The server makes a new handle when the piece enters a container the viewer cannot see, when its zone is shuffled, and when its reveal for that viewer ends ([SPEC 14.3](SPEC.md#143-piece-identity-in-projections)). In a spatial zone, each cell is a container ([SPEC 14.1](SPEC.md#141-zone-visibility)).

A projected `shuffled` event also has `pieces`, the zone's entries after the shuffle in zone order, each in one of the forms above. Hidden pieces arrive with their new handles, which have no relation to the old ones. In a `slots` zone, the shuffle moves empty slots too ([SPEC 7](SPEC.md#7-effects)), so `pieces` has one entry per slot and `null` for an empty slot.

A projected `revealed` event goes to every viewer, because every viewer learns that a reveal happened ([SPEC 14.1](SPEC.md#141-zone-visibility)). Its `piece` is an id for the players in the reveal set and follows the zone's visibility for everyone else, so another viewer of a hidden zone gets a handle.

Player 0 draws an order from `order_deck`, a `hidden` stack, into their `owner_only` hand. Player 0 receives a handle leaving the deck and an id entering the hand:

```json
[
 {"event": "leave", "piece": {"handle": "h:4kq9", "comp": "comp:Order", "fields": {}}, "zone": {"zone": "zone:order_deck"}},
 {"event": "enter", "piece": {"piece": 57, "comp": "comp:Order", "fields": {"comp:Order.effect": "enum:Effect.thief"}}, "zone": {"zone": "zone:hand", "player": 0}}
]
```

Player 1 receives two unrelated handles, because the piece entered a container that player 1 cannot see:

```json
[
 {"event": "leave", "piece": {"handle": "h:p2x7", "comp": "comp:Order", "fields": {}}, "zone": {"zone": "zone:order_deck"}},
 {"event": "enter", "piece": {"handle": "h:m81c", "comp": "comp:Order", "fields": {}}, "zone": {"zone": "zone:hand", "player": 0}}
]
```

A `count_only` zone takes part in events only as a count change. Such an event has `count`, the new piece count, in place of `piece`, also for `shuffled`. A reveal does not show a piece in a `count_only` zone, so a `revealed` event there has `player` and no `piece`. A card that moves from a public `played` slot into a `count_only` `won` stack in `lead_and_follow.kmj`:

```json
[
 {"event": "leave", "piece": {"piece": 88, "comp": "comp:Card", "fields": {"comp:Card.suit": "enum:Suit.moons", "comp:Card.rank": 7}}, "zone": {"zone": "zone:played", "player": 1}},
 {"event": "enter", "count": 5, "zone": {"zone": "zone:won", "player": 2}},
 {"event": "turn_start", "p": {"player": 2}},
 {"event": "phase_start", "name": "scoring"}
]
```

### 14.5 Match options

The options of a match ([SPEC 12.3](SPEC.md#123-the-history)) are one record. The match header stores it ([contracts.md section 4](../takuza/contracts.md#4-storage-and-recovery)).

| Field | Meaning |
| --- | --- |
| `player_count` | The number of seats. |
| `values` | An object from option id to value, with one entry for each `OptionDecl` of the game. Values use the encoding in [section 14.1](#141-values). A per-player option has an array with one value per seat, in seat order. |

```json
{"player_count": 3, "values": {"opt:goal": 15}}
```

```json
{"player_count": 4, "values": {"opt:team": ["enum:Team.red", "enum:Team.blue", "enum:Team.red", "enum:Team.blue"],
                               "opt:role": ["enum:Role.spymaster", "enum:Role.spymaster", "enum:Role.operative", "enum:Role.operative"]}}
```

## 15. Versioning

Two versions apply to a game.

| Version | Field | Meaning |
| --- | --- | --- |
| IR schema version | `ir_version` | The version of this schema. This document defines `"0.3"`. |
| Game version | `header.version` | The version of one game, in semantic versioning. A published game version is immutable. |

`ir_version` is `MAJOR.MINOR`. These rules apply:

- An engine or client runs a document only when it supports the document's `ir_version`. It rejects any other document before the match starts.
- From major version 1, a minor version adds only optional fields whose absence keeps the meaning of the earlier minor version. A reader that does not execute the document, such as a linter, may ignore fields it does not know. An engine supports every minor version up to its own within one major version.
- Under major version 0, each minor version may change the schema in incompatible ways. An engine lists the 0.x versions it supports.
- A match records its game version. Replay ([SPEC 12.3](SPEC.md#123-the-history)) loads the IR document of that game version, so the move records, continuations, and logs of the match resolve against the same ids.
- A new game version is a new document. Opaque node ids may differ between game versions. SPEC.md defines no move of a running match to another game version.
- A published game version is immutable, so its document keeps the `ir_version` it was published with. An engine that drops support for an `ir_version` can no longer run or replay the game versions published with it.
