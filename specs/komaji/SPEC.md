# Komaji language specification

Draft 0.3. Status: proposal. Komaji is the language that creators use to write games for the Takuza platform. "Write it in Komaji, play it on Takuza."

This document is reference. It says what each construct means. [open-questions.md](../../docs/decisions/open-questions.md) records the choices that this draft made provisionally, with the alternatives. [architecture.md](../../docs/architecture.md) describes the services that run a Komaji game, and [contracts.md](../takuza/contracts.md) defines their interfaces.

## Contents

1. [Overview](#1-overview)
2. [File structure](#2-file-structure)
3. [Lexical structure](#3-lexical-structure)
4. [Types](#4-types)
5. [Rules declarations](#5-rules-declarations)
6. [Expressions](#6-expressions)
7. [Effects](#7-effects)
8. [Flow](#8-flow)
9. [Actions](#9-actions)
10. [Triggers](#10-triggers)
11. [End conditions](#11-end-conditions)
12. [Execution model](#12-execution-model)
13. [Legal move enumeration](#13-legal-move-enumeration)
14. [Visibility and per-player projection](#14-visibility-and-per-player-projection)
15. [Views](#15-views)
16. [Custom parts](#16-custom-parts)
17. [Static checks and error messages](#17-static-checks-and-error-messages)
18. [Limits](#18-limits)
19. [Reference examples](#19-reference-examples)

## 1. Overview

A Komaji game is a typed program with two halves.

- The `rules` section defines the game state, the moves, and what the moves do. The Takuza engine runs the rules on the server. The rules are the only source of truth.
- Each `view` section defines how one player's screen shows the state and which gestures map to which moves. The Takuza client runs views. A view never changes state. It reads the part of the state that its player may see and asks the engine to perform actions.

The canonical form of a game is the typed IR, a JSON AST described in [ir-schema.md](ir-schema.md). The surface syntax in this document is one notation for writing that IR. Tools, such as a visual editor, may produce IR directly.

The language guarantees these properties. The section that enforces each property is in parentheses.

| Property | Guarantee |
| --- | --- |
| Enumerable moves | At every decision point the engine can list every legal move, because every argument comes from a finite collection ([section 13](#13-legal-move-enumeration)). |
| Determinism and replay | The state is a function of the setup options, the seed, and the move history ([section 12.7](#127-randomness)). |
| Termination and isolation | Komaji has no `while`, no recursion, and `for each` runs over finite collections only. Step and move limits bound every computation ([section 18](#18-limits)). |
| Hidden information | Zones, variables, and fields declare their visibility. The server sends each player only what that player may see ([section 14](#14-visibility-and-per-player-projection)). |
| Suspendable effects | `ask` suspends an effect to wait for a player and resumes it later ([section 12.5](#125-ask-suspension-and-resumption)). |
| Static analysis | Types, finiteness, visibility, and reachability are checked before a game is published ([section 17](#17-static-checks-and-error-messages)). |

Komaji covers 2D games with turns, with perfect or hidden information, and games where every player chooses in secret at the same time. Komaji has no real-time rules. The engine runs no AI during a game. Bots are players outside the engine that choose among legal moves (see architecture.md).

## 2. File structure

A game is one source file with the extension `.kmj`. The file has these top-level sections, in this order:

1. One `game` header.
2. One `rules` section.
3. Zero or more `part` declarations and `view` sections, in any order.

```
game tic_tac_toe:
  label en: "Tic-Tac-Toe", ja: "三目並べ"
  version: "0.1.0"
  players: 2

rules:
  ...

view:
  ...
```

### 2.1 Reference boundary

Names flow in one direction.

- `rules` sees only names declared in `rules` and the built-in rules names. It cannot name a view, a part, a view instance, `me`, `timer`, or `width`. The checker reports `E0101` for such a reference.
- A `view` sees the names declared in `rules`, the declared parts, and the built-in view names. A view reads state only through the per-player projection ([section 14](#14-visibility-and-per-player-projection)). A view invokes behavior only by binding gestures to actions ([section 15.5](#155-gesture-bindings)).
- A `part` declaration is visible to every view and to nothing in `rules`.

### 2.2 Game header

The header holds `label` lines and `key: value` items.

| Key | Type | Required | Meaning |
| --- | --- | --- | --- |
| `version` | string | yes | The game version, in semantic versioning. A published version is immutable. |
| `players` | int or range | yes | The allowed player counts, such as `2` or `2..4`. |
| `timeout` | int | no | Seconds a player has for each decision. Without it, decisions have no time limit. [Section 12.9](#129-timeouts) defines what happens when time runs out. |
| `max_moves` | int | no | Overrides the move limit in [section 18](#18-limits). |
| `max_steps` | int | no | Overrides the step limit per resolution in [section 18](#18-limits). |

## 3. Lexical structure

### 3.1 Encoding and lines

Source files are UTF-8. The lexer normalizes the text to Unicode NFC before it reads tokens. A line ends at LF or CR LF.

### 3.2 Indentation

Blocks use indentation, as in Python.

- Indentation is spaces only. A tab in indentation is an error.
- A line that ends with `:` and then a line break opens a block. The next non-blank line must be indented deeper.
- Every line in a block has the same indentation.
- Inside `( )`, `[ ]`, and `{ }`, line breaks and indentation are ignored, so a long expression can span lines inside brackets.
- Blank lines and lines that hold only a comment do not affect indentation.

### 3.3 Comments

`#` starts a comment that runs to the end of the line. Komaji has no block comments.

### 3.4 Identifiers

An identifier starts with `_` or a character with the Unicode property `XID_Start`, followed by characters with `XID_Continue`. So `得点` is a valid identifier. Identifiers are compared after NFC normalization.

The checker warns (`W0106`) when one identifier mixes scripts, such as Latin and Cyrillic, because such names can look identical to other names. Keywords are ASCII.

Conventions, which the checker does not enforce:

- `snake_case` for games, zones, variables, fields, actions, functions, enum members, and phases.
- `PascalCase` for enums, components, and parts.

### 3.5 Keywords

Komaji has two kinds of keywords.

**Reserved keywords** are the words that can appear inside an expression or at the start of a statement. They are never names of variables, zones, enums, enum members, components, actions, functions, procedures, parameters, or locals (`E0107`). One word that starts a statement is not reserved: `pass` is the empty statement only when it stands alone on its line ([section 7](#7-effects)), so `action pass` and the call `pass()` stay valid.

```
and as ask draw elif else end false for if in is let match move none not or
put random remove reveal roll set shuffle true until where
```

**Contextual keywords** are keywords only in the place where the grammar uses them. Everywhere else they are ordinary names, so `rank`, `turn`, `label`, and `phase` can be field or variable names.

```
action actions after allow back button by cell clockwise component confirm
corners count_only counterclockwise def do drag each edge enum events extends
fallback flow fn free from game graph grid hex hidden label layout list lobby look map
of on once option owner_only part pass per phase pick player prompt props public
radius rank refill repeat rounds rules score select setup shown sides simultaneous skip slots
stack strict tap to turn turns up var view when winner zone
```

Some names are never read as bare names in an expression, so even a reserved keyword is allowed there: field names, member names after `.` and `?.`, named-argument names, the prop names of built-in parts, phase names, trigger names, event names, and language codes. `phase reveal:` and `.set` are valid. A custom part prop is read as a bare name in `fallback:`, so its name can be neither a reserved keyword (`E0107`) nor a built-in name (`E0103`).

In a view, `tap`, `drag`, `select`, and `button` cannot name a part instance, because `on tap.x()` would read two ways.

The lexer does not know which words are keywords. The parser decides from the position. [grammar.ebnf](grammar.ebnf) marks each position with `name`, which accepts contextual keywords, or `any_name`, which accepts every word.

Built-in names such as `players`, `current`, `me`, `it`, `count`, `Player`, and `int` are not keywords. They are ordinary names that the checker resolves. A declaration may not shadow a built-in name (`E0103`).

### 3.6 Literals

| Literal | Examples | Notes |
| --- | --- | --- |
| Integer | `0`, `42` | Decimal digits. A leading `-` is the unary minus operator. |
| Boolean | `true`, `false` | |
| None | `none` | The value of an empty optional ([section 4.6](#46-optional-types)). |
| String | `"art/back.png"` | Escapes: `\"`, `\\`, `\n`, `\t`, `\{`, `\}`. |
| List | `[1, 2, 3]`, `[]` | Also written for sets. The expected type decides. Where a player or a collection of players is expected, as in `winner []`, a list literal is a `list of Player`. |
| Text | `{en: "Pass", ja: "パス"}` | A localized text value ([section 3.7](#37-labels-and-localized-text)). |

Strings appear only in the header, in labels, in text, and in views. Rules state never holds a string.

Inside a string in a view, `{expr}` interpolates an expression of type `int`, `bool`, or an enum, or an optional of one of them. An integer interpolates in decimal, with a leading `-` when it is negative. A boolean interpolates as `true` or `false`. In an asset path, an enum value interpolates as its member name, so `"art/gem_{.color}.png"` becomes `"art/gem_ruby.png"`. In displayed text, an enum value interpolates as its label in the player's language. `none` interpolates as nothing, so `"art/back_{.clue}.png"` becomes `"art/back_.png"` when `clue` is `none`. Write `\{` for a literal brace.

### 3.7 Labels and localized text

Anything a player reads on screen can carry text in several languages.

A `label` line attaches names to a declaration:

```
label en: "Place a mark", ja: "印を置く"
```

Each entry is a language code and a string. A language code is a lowercase BCP 47 primary subtag, such as `en` or `ja`. Write a script or region subtag with an underscore, such as `zh_Hant`, which stands for `zh-Hant`.

In a view, a text value is either a plain string or a localized text literal such as `{en: "Swap", ja: "入れ替える"}`. A plain string shows the same text in every language.

The client picks the text in this order:

1. The player's language.
2. The first language of the same label or text literal.
3. A name derived from the identifier, with underscores turned into spaces and the first letter capitalized. `order_discard` becomes "Order discard".

These declarations accept `label`: the game header, enum members, components, zones, phases, actions, asks, and parts.

## 4. Types

Komaji is statically typed. Function parameters and variables declare their types. The checker infers the types of `let` bindings.

### 4.1 Primitive types

| Type | Values |
| --- | --- |
| `bool` | `true`, `false` |
| `int` | Signed 32-bit integers. Overflow is a rule fault ([section 12.10](#1210-rule-faults)). Komaji has no floating-point numbers. |
| `a..b` | A range type: the integers from `a` to `b`, both included. `a` and `b` are integer literals. A range type is a subtype of `int`. Storing a value outside the range clamps it to the nearest bound, so `set coins += 5` with `coins: 0..99` at 97 stores 99. Every store into a range-typed place clamps: `set`, a field value in `put`, and an initializer. A literal outside the range is an error (`E0204`). The engine records each clamp in the match diagnostics for the creator. The checker warns (`W0205`) where a store can clamp. |
| `strict a..b` | A strict range type: the same integers as `a..b`. A store outside the range is a rule fault instead of a clamp ([section 12.10](#1210-rule-faults)). The checker uses the bounds as they are and gives no `W0205` for the place. Declare a place `strict` when the rules keep it in range, such as chips that only move between players: `var chips: strict 0..4500 = 200`. |

Division is `//`, which rounds toward negative infinity. `%` is the matching remainder, so `(a // b) * b + a % b == a`. Division by zero is a rule fault.

### 4.2 Enums

An enum is a closed set of named members, in declaration order.

```
enum Suit: stars, moons, suns, clouds

enum Color:
  ruby label en: "Ruby", ja: "ルビー"
  emerald label en: "Emerald", ja: "エメラルド"
```

An enum can carry constant data. Each member then passes one value for each field:

```
enum Building(wood: int, stone: int, grain: int, vp: int):
  cottage(2, 1, 0, 3) label en: "Cottage", ja: "小屋"
```

`plan.vp` reads a field of a member. The enum name used as an expression, such as `Building`, is the list of all its members in declaration order. A bare member name, such as `cottage`, resolves to the member when exactly one enum declares that name. Otherwise write `Building.cottage` (`E0104` reports the ambiguity).

### 4.3 Components and pieces

A `component` declares a type of piece. A piece is one physical object in the game, such as a card, a token, or a worker. Every piece has an identity that lasts for the whole game.

```
component Card:
  suit: Suit
  value: 1..10
```

A field is one of three kinds.

| Declaration | Kind | Meaning |
| --- | --- | --- |
| `suit: Suit` | Face field | Fixed when the piece is created. Hidden whenever the piece is hidden. |
| `public deck_color: Color` | Public field | Fixed when the piece is created. Visible wherever the piece appears as a handle, in `hidden` zones and in other players' `owner_only` zones, as the back of a card is. A `count_only` zone shows no fields. |
| `var tapped: bool = false` | Variable field | Changes with `set`. Hidden whenever the piece is hidden, unless declared `public var`. |

A field named `owner` of type `Player` has one extra meaning: it decides visibility in some zones ([section 14.1](#141-zone-visibility)).

Each piece also has these built-in members:

| Member | Type | Meaning |
| --- | --- | --- |
| `.location` | zone | The zone that holds the piece. |
| `.position` | `Cell of Z?` or `Cell?` | The cell that holds the piece, if the zone is spatial. The type is `Cell of Z?` when `Z` is the only spatial zone that can hold a piece of this type, and `Cell?` otherwise ([section 4.5](#45-cells)). |

`x is Card` tests whether a piece is of a component type. Where the test is true, a local name `x` has the type `Card`, as `x != none` narrows an optional ([section 4.6](#46-optional-types)). So `if s is Settlement: move s to supply` is valid when `supply` holds only `Settlement`. In `S where it is Card`, every element is a `Card`, so the result is a `list of Card`. A zone that holds several component types uses `or`, as in `of Stone or Rock`.

### 4.4 Players

`Player` is the type of a seat at the table. Players are ordered by seat. `players` is the list of all players in seat order, starting at seat 0. `p.seat` is the seat number. Per-player zones, variables, and options are members of a player: `p.hand`, `p.coins`, `p.team`.

### 4.5 Cells

A spatial zone (`grid`, `hex`, `graph`) is made of cells. A cell holds any number of pieces in a stack.

`Cell of Z` is the type of a cell of spatial zone `Z`. It can stand wherever a type is written, as in `fn mine(p: Player) -> list of Cell of board`. A plain `Cell` is the type of a cell of no known zone. It allows only the members that every cell has: `.pieces`, `.count`, `.empty`, `.top`, and `.location`. The cell fields, the coordinates, `.node`, and the spatial built-ins need `Cell of Z` ([section 6.5](#65-built-in-functions)).

| Member | Zone kinds | Meaning |
| --- | --- | --- |
| `.pieces` | all | The pieces on the cell, bottom first. |
| `.count` | all | The number of pieces on the cell. |
| `.empty` | all | `true` when the cell holds no piece. |
| `.top` | all | The top piece, or `none` when the cell is empty. Its type is `T?`. |
| `.x`, `.y` | `grid` | The column and the row. `(0, 0)` is the top-left cell. |
| `.q`, `.r` | `hex` | Axial coordinates. `(0, 0)` is the center cell. |
| `.node` | `graph` | The enum member that names this node. |
| `.location` | all | The zone the cell belongs to. |

A zone can declare variable fields on its cells, such as `cell var blocked: bool = false`.

A `hex` zone can also have cells on the corners and on the sides of its hexes, when its block declares them:

```
zone land: hex radius 2 of Robber, public:
  cell var terrain: Terrain = desert
  corners of Settlement or City:
    cell var harbor: Harbor = no_harbor
  sides of Road
```

A corner lies where three hex positions meet, and a side where two meet. Positions outside the zone count, so the corners and sides along the border exist too. `land.corners` and `land.sides` are these cells, in canonical order. A corner or side holds pieces of the components that its line names, and has the cell fields of its own block. `Corner of Z` and `Side of Z` are their types. They have the members that every cell has and no coordinates. Two corners are adjacent when one side joins them, and two sides are adjacent when they share a corner. `corners(x)` and `sides(x)` lead from one kind to another ([section 6.5](#65-built-in-functions)), and [SEMANTICS.md](SEMANTICS.md) fixes the order of each.

### 4.6 Optional types

`T?` is the type of a value that is either a `T` or `none`. Use `?.` to read a member of an optional value: `c.top?.owner` is `none` when `c.top` is `none`. Plain `.` on a `T?` is a type error (`E0201`). The comparison `x == none` tests for `none`.

After `if x != none:`, the checker treats `x` as `T` inside the block. In the same way, `S where it != none` is a `list of T`. Optional types do not nest: `a?.b` where `b` is already `U?` has type `U?`.

### 4.7 Collections

| Type | Meaning |
| --- | --- |
| `list of T` | An ordered sequence. Indexing starts at 0. |
| `set of T` | A set without duplicates. It iterates in the order in which elements were added. |
| `map K to V` | A total map from every value of `K` to a `V`. `K` must be `bool`, an enum, a range type, or `Player`. The initializer sets every key, so `var stock: map Resource to 0..99 = 0` starts every resource at 0. |

All collections are finite, because every value the engine creates is finite. `s.count` is the number of elements in any collection. An index outside a list, or a coordinate outside a grid or hex zone, is a rule fault.

### 4.8 Zones as collections

A zone is a place that holds pieces. A zone value is a reference to a zone, such as `deck` or `p.hand`. Where an expression needs a collection, a zone stands for its elements:

- A container zone (`stack`, `set`, `slots`) stands for its pieces, in zone order.
- A spatial zone (`grid`, `hex`, `graph`) stands for its cells, in canonical order ([section 5.3](#53-zones)). A hex zone stands for its hex cells, without its corners and sides.
- A cell stands for its pieces.

So `pick 1 from market` picks a piece and `place(c in board where .empty)` ranges over cells. Members of the zone itself come before this rule: `market.count` is the number of pieces in `market`, and `board.count` is the number of pieces on all cells of `board`.

| Zone member | Kinds | Meaning |
| --- | --- | --- |
| `.count` | all | The number of pieces. |
| `.empty` | all | `true` when the zone holds no piece. |
| `.pieces` | all | All pieces, in zone order. On a spatial zone, the pieces of every cell in cell order, corners and sides included. |
| `.cells` | spatial | All cells, in canonical order. On a hex zone, the hex cells. |
| `.corners`, `.sides` | `hex` | The corner cells or the side cells, in canonical order, when the zone declares them ([section 4.5](#45-cells)). |
| `.top` | `stack` | The top piece, or `none`. |
| `z[i]` | `slots` | The piece in slot `i`, or `none`. |
| `z[x, y]` | `grid` | The cell at column `x`, row `y`. |
| `z[q, r]` | `hex` | The cell at axial `(q, r)`. |
| `z[m]` | `graph` | The cell of node `m`. |

### 4.9 Subtyping and conversions

- A range type is a subtype of `int` and of any range that contains it. `strict a..b` and `a..b` have the same values, and either is a subtype of the other. They differ only where a store goes out of range.
- `T` is a subtype of `T?`.
- `Cell of Z`, `Corner of Z`, and `Side of Z` are subtypes of `Cell`.
- `list of T` converts to `set of T` where a set is expected. The conversion drops duplicates.
- Komaji has no other implicit conversions. `int` never converts to `bool`, and `int` converts to a range type only through a store, which clamps ([section 4.1](#41-primitive-types)). An argument passed to a range-typed parameter, a function result of a range type, and an element of a list of a range type must already have that type (`E0201`).
- `x == none` needs an optional `x` (`E0201`).

## 5. Rules declarations

`rules` holds at most one `setup` and exactly one `flow`. All other declarations may appear in any order and any number.

All names declared directly in `rules` share one namespace: enums, components, global zones, global variables, options, phases, actions, functions, procedures, and named triggers. Two declarations with one name are `E0105`. Per-player zones, variables, and options are members of `Player` and have their own namespace, so `var bid` inside `per player` and `action bid` do not clash. Enum members live in their enum, and a bare member name must not equal a name in that namespace (`E0104`). Ask names are unique within their owner.

### 5.1 Enums

See [section 4.2](#42-enums).

### 5.2 Components

See [section 4.3](#43-components-and-pieces). A component with no fields is written `component Rock`.

### 5.3 Zones

```
zone NAME: KIND of TYPE, VISIBILITY [, refill from ZONE]
```

| Kind | Elements | Order |
| --- | --- | --- |
| `stack` | Pieces | Bottom to top. `draw` takes from the top. |
| `set` | Pieces | No player-visible order. Rules iterate in arrival order. |
| `slots N` | Pieces in `N` numbered slots, at most one piece per slot | By slot number. A piece moved into the zone takes the lowest empty slot. |
| `grid W by H` | `W × H` cells | Row-major: `y` first, then `x`. |
| `hex radius R` | The cells within distance `R` of the center, a hexagon of `3R² + 3R + 1` cells | By `r`, then by `q`. |
| `graph E` | One cell per member of enum `E` | Enum order. |

Spatial zones define adjacency for `adjacent`, `groups`, and `connected`. Grid cells are adjacent when they share an edge. Hex cells are adjacent when they share an edge. Graph nodes are adjacent when the zone block declares an edge between them with `edge A, B`. Edges are undirected. A graph without edges gives an empty `adjacent` list. A line `edge A, B in E` also puts the edge in the edge set `E`, a name of this zone. `adjacent(c)` follows every edge, and `adjacent(c, E)` only the edges of `E`, so one map can hold two move relations, such as roads for armies and sea lanes for fleets. A hex zone defines adjacency for its corners and sides too ([section 4.5](#45-cells)). Where the nodes appear on screen is a view matter ([builtin-parts.md](builtin-parts.md), `Graph`).

```
zone map: graph City of Train, public:
  edge kyoto, osaka
  edge osaka, kobe
```

`refill from Z` applies to a `stack`. When a `draw` finds the stack empty, the engine moves every piece of `Z` into the stack and shuffles it, then continues the draw. When `Z` is empty too, the draw stops without a shuffle.

Every zone declares exactly one visibility: `public`, `hidden`, `owner_only`, `count_only`, or `shown to S` ([section 14.1](#141-zone-visibility)). The sizes `N`, `W`, `H`, and `R` are integer literals, so the shape of every zone is known before the game starts.

A zone declared inside `per player` exists once for each player. In a per-player zone, `refill from Z` names a zone of the same player when `Z` is also declared inside `per player`.

A spatial zone can declare cell fields in a block:

```
zone board: hex radius 3 of Stone, public:
  cell var blocked: bool = false
```

### 5.4 Variables

```
var NAME: TYPE = EXPR [, VISIBILITY]
```

A variable at the top level of `rules` is global. A variable inside `per player` exists once for each player. The initializer runs before `setup`. It may read `players`, the options, the zones, and the variables declared above it. Zones are empty before `setup`, so a zone read there holds no pieces.

Variable visibility is `public` (the default), `owner_only` (per-player variables only: the owning player sees it), `hidden` (no player sees it), or `shown to S` (the players of the seat set `S` see it, [section 14.2](#142-variable-visibility)).

### 5.5 Setup

`setup:` holds effects that run once, after the variables are initialized and before the flow starts. Setup cannot `ask` (`E0402`), because no player can be asked before the game starts. A trigger with an `ask` that an event of `setup` can start is also `E0402`. Setup can use randomness. A rule fault in an initializer, in `setup`, or in the flow before the first decision stops the match before it starts, and the platform reports it to the creator.

### 5.6 Functions

```
fn NAME(PARAMS) -> TYPE = EXPR

fn NAME(PARAMS) -> TYPE:
  let NAME = EXPR
  EXPR
```

A function is a named pure expression. It reads state and returns a value. It has no effects. A function may read `current` when every call site has a current player.

The body is one expression after `=`, or a block after `:`. A block holds zero or more `let` lines and ends with one line that holds the result expression. Each `let` is evaluated once, in order, and its name is visible in the lines below it. A block holds no other statement, so the body stays pure. A `let` line costs the steps of its expression and nothing more ([section 12.8](#128-step-limit)).

```
fn spread(h: list of Card) -> int:
  let hi = max_of(h, .rank)
  let lo = min_of(h, .rank)
  hi - lo
```

### 5.7 Procedures

```
def NAME(PARAMS):
  EFFECTS
```

A procedure is a named block of effects. A procedure may `ask`. Call it as a statement: `resolve(s, w.owner)`.

Functions and procedures cannot call themselves, directly or through others. The checker builds the call graph and reports a cycle as `E0501`. The domains and `when` of an action count as one node of that graph when `can_act` names the action ([section 6.5](#65-built-in-functions)). This rule, together with finite `for each`, makes every evaluation terminate.

### 5.8 Options

```
option variant: Variant = basic
  label en: "Variant", ja: "バリアント"
```

An option is a value that the lobby chooses before the match starts, such as a rule variant. Its type is `bool`, an enum, or a range type, so the lobby can offer every value. The initializer is the default. Rules and views read an option like a public global variable, and no effect can change it. The chosen values are part of the match options ([section 12.3](#123-the-history)).

An `option` inside `per player` is a per-player option. It has one value for each seat, and the lobby sets each value before the match starts. Its type and its default follow the rules above. Rules and views read it as a member of the player, such as `p.role`. It is public, and no effect can change it. Its values are part of the match options.

```
per player:
  option team: Team = red
    label en: "Team", ja: "チーム"
  option role: Role = operative

lobby all(Team as t, count(players, .team == t and .role == spymaster) == 1)
  label en: "Each team needs one spymaster", ja: "各チームにスパイマスターが1人必要"
```

A `lobby` line holds a condition of type `bool` that the lobby checks before the match starts. It may read only the values that the lobby fixes, as a seat set does ([section 14.1](#141-zone-visibility)), except `owner`, because a condition has no owner (`E0806`). The lobby does not start a match while a condition is false or faults, and it shows the label of that condition as the reason. So the lobby cannot start a match that the rules cannot play, such as a Codenames table without a spymaster.

## 6. Expressions

### 6.1 Precedence

From lowest to highest:

| Level | Operators | Associativity |
| --- | --- | --- |
| 1 | `A if C else B` | right |
| 2 | `S where P` and `S as x where P`, which return a list in the order of `S` | none |
| 3 | `or` | left |
| 4 | `and` | left |
| 5 | `not` | prefix |
| 6 | `==` `!=` `<` `<=` `>` `>=` `in` `not in` `is` | none |
| 7 | `a..b` | none |
| 8 | `+` `-` | left |
| 9 | `*` `//` `%` | left |
| 10 | unary `-` | prefix |
| 11 | `.m` `?.m` `x[i]` `f(args)` | left |

`and` and `or` evaluate left to right and stop early. Comparisons do not chain.

`==` and `!=` compare two values of one scalar type: `bool`, `int`, an enum, `Player`, a piece, a cell, or a zone. Either side may be optional, so `x == none` works. They also compare two lists whose element type `==` compares. Two lists are equal when they have the same length and equal elements in order. So a list of position keys can test a repeated position: `count(history, it == key)`. `<`, `<=`, `>`, and `>=` compare integers only. `?.` on a value that is not optional is a type error (`E0201`).

### 6.2 Ranges

`a..b` as an expression is the list of integers from `a` to `b`, ascending. When `b < a`, the list is empty. The bounds are evaluated at run time, so `0..current.coins` is a valid action domain.

### 6.3 Implicit subject

Many built-ins take a collection and an expression about each element. Inside that expression, the element is the implicit subject:

- `.name` reads a member of the subject. `.cost` means "the cost of this element".
- `it` is the subject itself.

```
market where .cost <= current.coins
any(lines(board, 3), all(it, .top?.owner == p))
```

In the second line, `it` is a line, because the first argument of `all` belongs to the outer scope. Inside `all`, the subject changes to each cell of that line.

The subject scope rules:

1. The collection argument of a built-in is evaluated in the enclosing scope.
2. Every later argument is evaluated once per element, with the subject set to that element. The start value of `reduce` is evaluated once, in the enclosing scope.
3. `S where P` evaluates `P` with each element of `S` as the subject.
4. `look` bodies have the piece or cell as the subject. `rank by`, `skip when`, and the `per` set of a `simultaneous` node have the player as the subject.
5. `S as x` names the element `x` and leaves the subject unchanged. `sum(Resource as r, .stock[r])` inside `rank by` sums over resources while `.stock` still reads the player. `S as x where P` names the element of a filter in the same way, so `P` can name it inside a nested built-in: `Resource as r where any(bank, .kind == r)` keeps the resources that the bank holds. `init as a` names the accumulator of `reduce`. The name is required, and it is a local name inside the last argument only. `as` is allowed only on the collection argument of a built-in that takes per-element arguments, on the source of a `where`, and on the start value of `reduce` (`E0206`). An action parameter already names the element of its domain, so `as` on the filter of a domain is also `E0206`.
6. A named argument, such as `default:`, is evaluated once, in the enclosing scope.

A local name (a parameter, a `let`, a `for each` name, or an `as` name) cannot hide another local name, a name declared in `rules`, or an enum member (`E0110`).

Using `.name` or `it` where no subject exists is `E0202`.

### 6.4 Built-in names

| Name | Type | Available in | Meaning |
| --- | --- | --- | --- |
| `players` | `list of Player` | rules, view | All players, in seat order. |
| `player_count` | `int` | rules, view | The number of players. |
| `current` | `Player` | rules, view | The player whose turn it is, or the actor of a simultaneous action ([section 9.3](#93-simultaneous-actions)). The checker reports `E0301` where no current player exists: in `setup`, in a flow `do` block, in a variable initializer, in every flow expression (`skip when`, `until`, `rounds N`, `turns from E`, `turn E`, `for S`, `per E`), in functions that a view calls, and in procedures called from those. An end clause may read it ([section 11](#11-end-conditions)). In a view, `current` has type `Player?`. |
| `turn_number` | `int` | rules, view | The number of turns started since the game began. It is 1 during the first turn. |
| `round_number` | `int` | rules, view | The iteration count of the innermost running `rounds` node, starting at 1. It is 0 outside every `rounds` node. |
| `flow_done` | `bool` | rules | `true` after the flow has finished. |
| `me` | `Player` | view | The player looking at the screen. [Section 15.2](#152-view-scope) covers spectators. |
| `timer` | record | view | The current decision clock: `.remaining_ms`, `.total_ms`, `.running`. Without a `timeout` in the header, or while no decision is pending, all three are `0`, `0`, and `false`. |
| `width`, `height` | `int` | view `when` | The game viewport size in CSS pixels. |
| `owner` | `Player` | a `shown to` set, a `lobby` condition | The player who has the per-player zone or variable, or the `owner` field of a piece in a global zone ([section 14.1](#141-zone-visibility)). |

### 6.5 Built-in functions

`S` is a collection, `f` and `P` are per-element expressions ([section 6.3](#63-implicit-subject)), `c` is a cell of type `Cell of Z` ([section 4.5](#45-cells)), and `A` is the name of an action.

| Function | Returns | Meaning |
| --- | --- | --- |
| `count(S)`, `count(S, P)` | `int` | The number of elements, or of elements for which `P` holds. |
| `any(S)`, `any(S, P)` | `bool` | Whether `S` has an element, or an element for which `P` holds. |
| `all(S, P)` | `bool` | Whether `P` holds for every element. `true` for an empty `S`. |
| `sum(S, f)` | `int` | The sum of `f` over `S`. |
| `max_of(S, f)`, `min_of(S, f)` | `int` | The largest or smallest `f`. Takes an optional `default:`. An empty `S` without a default is a rule fault. |
| `max_by(S, f1, f2, ...)`, `min_by(S, f1, f2, ...)` | `T` | The first element with the largest or smallest keys. Keys compare as `rank by` does: the first key, then each next key breaks ties. An empty `S` is a rule fault. |
| `first(S)`, `last(S)` | `T` | The first or last element. An empty `S` is a rule fault. |
| `sort_by(S, f1, f2, ...)` | `list of T` | `S` sorted by the keys ascending, compared as for `max_by`. The sort is stable. |
| `values(S, f)` | `list of R` | The value of `f` for each element, in the order of `S`. |
| `distinct(S)` | `set of T` | The elements of `S` without repeats, in order of first appearance. `T` must be a type that `==` compares. |
| `concat(a, b, ...)` | `list of T` | The elements of each argument in turn. It takes two or more arguments. `concat([p], others(p))` lists every player in seat order from `p`. |
| `reduce(S, init as a, f)` | the type of `init` | `a` starts as `init`. For each element of `S` in order, `f` is evaluated and its value becomes `a`. The result is the last `a`, or `init` when `S` is empty. |
| `subsets(S, a..b)` | `list of list of T` | Every sub-list of `S` with a size from `a` to `b`, by size, then in order of first position in `S`. |
| `bags(S, a..b)` | `list of list of T` | Every multiset of elements of `S` with a size from `a` to `b`, each as a list in the order of `S`, by size, then in order of positions in `S`. Repeated elements of `S` count once. `bags(Resource, 1..2)` holds `[brick]`, `[lumber]`, and the others of size 1, then `[brick, brick]`, `[brick, lumber]`, and so on. |
| `min(a, b)`, `max(a, b)`, `abs(a)` | `int` | Integer arithmetic. |
| `can_act(A, p)` | `bool` | Whether action `A` has at least one legal move with `p` as the current player ([section 9](#9-actions)). Only rules may call it ([section 15.2](#152-view-scope)). The engine decides it with the canonical search ([section 13.3](#133-canonical-order)) and counts every step of that search. It does not test whether a turn allows `A`. |
| `others(p)` | `list of Player` | Every player except `p`, in seat order starting after `p`. |
| `left_of(p)`, `right_of(p)` | `Player` | The next player clockwise or counterclockwise. |
| `adjacent(c)` | `list of Cell of Z` | The cells adjacent to `c`, in canonical order. A corner gives corners, and a side gives sides. `adjacent(c, E)` on a graph zone follows only the edges of edge set `E` ([section 5.3](#53-zones)). |
| `corners(x)` | `list of Corner of Z` | The six corners of hex cell `x`, or the two ends of side `x`. |
| `sides(x)` | `list of Side of Z` | The six sides of hex cell `x`, or the sides that end at corner `x`. |
| `lines(z, n)` | `list of list of Cell of Z` | Every straight run of `n` consecutive cells in grid or hex zone `z`. Grids include rows, columns, and both diagonals. Hex zones include the three axes. [SEMANTICS.md](SEMANTICS.md) fixes the order. `n` below 1 gives an empty list. |
| `groups(S)` | `list of list of Cell of Z` | `S` split into connected groups, using the adjacency of their zone. Every cell of `S` is a cell of one zone `Z`. Groups are ordered by their first cell. |
| `connected(a, b, S)` | `bool` | Whether a path of adjacent cells from `S` joins cell `a` to cell `b`. `a` and `b` must be in `S`. |
| `group_of(c, S)` | `list of Cell of Z` | The group of `groups(S)` that holds `c`. `c` must be in `S`. |
| `neighbors(S)` | `list of Cell of Z` | The cells adjacent to some cell of `S` that are not in `S`, in canonical order. |
| `between(a, b)` | `list of Cell of Z` | The cells strictly between `a` and `b` on one row, column, or diagonal of a grid zone, or on one axis of a hex zone, in order from `a`. Empty when no such line holds both cells. |
| `distance(a, b)` | `int` | The number of adjacency steps between two cells of one zone, ignoring contents. On a graph zone, and between two corners or two sides, it is the number of steps of a shortest path, and two cells that no path joins are a rule fault. |
| `longest_trail(S, P)` | `int` | The number of cells of the longest trail in `S`. A trail is a sequence of cells of `S`, each at most once and each adjacent to the next. It passes through each cell between its two ends only where `P` holds for that cell. 0 when `S` is empty. On the sides of a hex zone, two sides of a trail meet at the corner they share, the trail leaves each side by its other end, and `P` holds for each corner that the trail passes through instead. |
| `bottom(z)` | position | The bottom of stack `z`, as a destination for `move`. |

The accumulator of `reduce` is a `bool`, an `int` or a range, an enum, a `Player`, a piece, a cell, or an optional of one of these. It is never a collection (`E0201`). So `values` and `concat` are the only built-ins that build a list from computed values, and the size of every list stays bounded by its sources.

Every built-in runs in time bounded by the sizes of its arguments, and the engine charges its work against the step limit ([section 12.8](#128-step-limit)). `longest_trail` can try every trail, so its cost grows fast with `S`, and the step limit bounds it. Keep `S` small, such as the roads of one player. New needs are met by adding built-ins. Rules never run creator-supplied code.

## 7. Effects

Effects are the statements in `setup`, `do` blocks, procedures, and triggers. Each effect that changes state raises events ([section 10.1](#101-events)).

| Effect | Meaning |
| --- | --- |
| `pass` | Does nothing. It fills a block that needs no effect, such as a `match` case for a member without an effect. A line that holds only `pass` is this statement, and `pass` anywhere else is an ordinary name ([section 3.5](#35-keywords)). |
| `let x = E` | Binds a local name. Locals cannot be reassigned. |
| `set L = E`, `set L += E`, `set L -= E` | Assigns a variable, a per-player variable, a variable field of a piece, a cell field, or a map entry. On `int`, `+=` and `-=` add and subtract. On a set, they add and remove an element or each element of a collection. On a list, `+=` appends an element or each element of a collection, and `-=` is a type error. A store into a range-typed place clamps ([section 4.1](#41-primitive-types)). |
| `move X to D` | Moves a piece, or each piece of a collection in order, to destination `D`. `D` is a container zone, a cell, or `bottom(z)`. A stack receives the piece on top. A `slots` zone puts it in the lowest empty slot. A full `slots` zone is a rule fault. A spatial zone is not a destination. Name a cell. A move into the container the piece is already in still raises `leave` and `enter`, puts a stack piece on top, and keeps the reveal set. |
| `put [N] T(fields) to D` | Creates `N` new pieces (default 1) of component `T` and places them like `move`. Every field without a default must be given. `N` is a `primary` of [grammar.ebnf](grammar.ebnf), such as a literal, a name, or an expression in parentheses. A member access or a call needs parentheses, as in `put (k.copies) Card(kind: k) to deck`. |
| `draw N from Z to D` | Moves the top piece of stack `Z` to `D`, `N` times. When `Z` is empty, `refill` applies if declared. Otherwise the draw stops early. `N` at or below 0 draws nothing. |
| `shuffle Z` | Puts the pieces of `Z` in a uniformly random order. On a `slots` zone, the shuffle covers every slot, so empty slots move too. A spatial zone cannot be shuffled (`E0201`). |
| `let x = roll [N] dK` | Rolls `N` dice (default 1) with `K` sides. `N` is a `primary`, as for `put`. A member access or a call needs parentheses, as in `roll (p.dice) d6`. With no count or the literal `1`, the result is an `int` from 1 to `K`. Any other count gives a `list of int`. Every player sees the result. |
| `let x = random N from S` | Chooses `N` distinct elements of `S` uniformly at random. `N` given as the literal `1` returns one element. Any other `N` returns a list in the order of `S`. `N` larger than `S.count`, or below 0, is a rule fault. The choice is not announced. |
| `reveal X to P` | Shows piece `X` (or each piece of a collection) to player `P` (or each player of a collection). The reveal lasts until the piece's zone is shuffled, or the piece moves to another container and one of the two containers is neither `hidden`, `owner_only`, nor `shown to` ([section 14.1](#141-zone-visibility)). A move between two such containers keeps the set and adds the players who saw the piece in the old container. |
| `remove X` | Destroys a piece, or each piece of a collection. The fields of a removed piece stay readable, so a trigger on its `leave` can read them. Moving, revealing, setting a field of, removing, or reading `.location` or `.position` of a removed piece is a rule fault. Comparing it, binding it to a name, and storing it are not. |
| `end turn` | Ends the turn once the current action finishes ([section 8.3](#83-turns)). The rest of the action still runs. In a `turn_start` trigger it ends the turn before the first decision. Where no turn can be running, such as in `setup` or a flow `do` block, it is an error (`E0305`). |
| `let x = ask P: pick ...` | Asks player `P` to choose ([section 7.1](#71-ask)). |
| `let x = ask each p in S: pick ...` | Asks every player of `S` at once ([section 7.2](#72-asks-to-several-players)). |
| `if C: ... elif C: ... else: ...` | Conditional. |
| `for each x in S: ...` | Runs the block once per element of `S`. The engine takes a snapshot of `S` before the first iteration, so changes inside the loop do not change which elements it visits. |
| `match E: ...` | Branches on an enum value. Each case lists one or more members. The cases must cover every member, or end with `else` (`E0203`). |
| `name(args)` | Calls a procedure. |

### 7.1 Ask

```
let target = ask P: pick COUNT from S
  label en: "Rob whom?", ja: "誰から奪う?"
```

An ask is the only way an effect can wait for a player. It suspends the effect until player `P` answers ([section 12.5](#125-ask-suspension-and-resumption)).

| COUNT | The player chooses | Result type |
| --- | --- | --- |
| `1` | exactly one element | `T` |
| `N` | exactly `N` distinct elements | `list of T` |
| `a..b` | from `a` to `b` distinct elements | `list of T` |
| `up to N` | from 0 to `N` distinct elements | `list of T` |
| `order` | every element once, in an order of their choice | `list of T` |

`pick order from S` asks for an ordering of `S`, such as the order in which cards go back on a deck. The answer holds each element of `S` once. The count `order` is the bare word, which the checker reads as this form. So a local or variable named `order` cannot be a count by itself.

`S` is any finite collection of values that `==` compares ([section 6.1](#61-precedence)): pieces, cells, players, enum members, integers, or lists of these. `mahjong_calls.kmj` asks for one list of two tiles from `chis(top)`. To offer named choices, declare an enum and pick from it, as `pick 1 from Bonus` does in `gem_market.kmj`.

The engine drops repeated elements of `S` before it asks, keeping the first of each. If `S` then has fewer elements than the minimum count, the ask is a rule fault. An ordering has no minimum, so an empty `S` gives the empty answer. Guard the ask with `if` or with the action's `where` and `when` clauses. If exactly one answer is possible, and the checker proves that the option set and the count read only public data, the engine takes the answer without asking. Otherwise the engine asks even when one answer is possible, so other players cannot learn how many options the asked player had. The log entry of an automatic answer goes to the asked player only.

The binding name identifies the ask. Its full name is `OWNER.NAME`, where `OWNER` is the enclosing action, procedure, or named trigger. For an ask written directly in a flow `do` block, the owner is the enclosing phase. A view refers to `play.victim` or `set_bonus.bonus` in a `prompt for` line. An ask inside an unnamed trigger, or in a `do` block outside every phase, is `E0601`. Two asks with one full name are `E0108`.

### 7.2 Asks to several players

```
let calls = ask each p in others(current): pick up to 1 from Call where callable(p, it)
  label en: "Call this tile?", ja: "鳴く?"
```

`ask each P in S` asks every player of `S` at once. `S` has type `list of Player` (`E0201`). `P` names one player of `S`. It is visible in the `where` of `S`, in the count, and in the option set. An `ask each` may stand wherever an `ask` may, and its name follows the rules of [section 7.1](#71-ask).

- The engine evaluates `S` once. It drops repeated players, keeping the first of each, and keeps the order of `S`.
- For each player of `S` in order, the engine binds `P` and evaluates the count and the options as for `ask`, on one state. A player with no valid answer is a rule fault. When exactly one answer is possible and the options are public, the engine takes it without asking, and only that player sees it.
- Every other player of `S` is asked at once. This is one decision. Each asked player has their own options, move tree, and clock. No player of `S` is left out, because a player left out would show the table that the player had no choice.
- An answer is final. Until the ask closes, only the answering player sees the answer. The other players see that the player has answered.
- The ask closes when every asked player has answered. The engine then shows every answer at once, with one log entry per answer in the order of `S`, and resumes the effect.
- The name has type `map Player to list of T`, where `T` is the element type of the options. The entry of a player holds the chosen elements: one element for `pick 1`, and `[]` for a player outside `S`. An empty `S` binds this map and asks nobody.
- The answers are values, and no answer is void. When an earlier part of the effect can move a chosen piece, the effect checks the piece again.
- Priority between answers is effect code. `max_by` returns the first element with the largest key, so the order of `S` breaks ties.
- The statement costs the steps of one ask for each player of `S` ([section 12.8](#128-step-limit)). The checker bounds the move tree of each asked player as for `ask`, and `W0304` takes the largest of these bounds ([section 13.4](#134-budget)).
- A player whose clock runs out gets the timeout answer of [section 12.9](#129-timeouts).

## 8. Flow

`flow:` describes the order of play as a tree of nodes. The engine runs the nodes in order. Each node finishes before the next one starts.

```
flow:
  rounds 5:
    phase placement:
      turns from first_player clockwise until all(players, .pool.count == 0) skip when .pool.count == 0:
        allow: place
        actions: 1
    phase harvest:
      do:
        ...
```

### 8.1 Nodes

| Node | Meaning |
| --- | --- |
| `phase NAME:` | Groups nodes under a name. Raises `phase_start(NAME)` and `phase_end(NAME)`. The client shows the phase label. |
| `rounds N:` | Runs its body `N` times. `N` is evaluated once, when the node starts. Sets `round_number`. Raises `round_start(n)` and `round_end(n)`. |
| `repeat N:` | Runs its body `N` times without round events. |
| `repeat until C:` | Checks `C` before each iteration and stops when it is true. |
| `turns ...:` | Gives turns to players ([section 8.3](#83-turns)). |
| `turn E:` | Gives one turn to the player that `E` names ([section 8.2](#82-turn-order)). |
| `do:` | Runs effects. No player is current. The effects may `ask` named players. |
| `simultaneous A, B [per E] [for S]` | Collects one secret move from each player of `S` and then resolves them in the order of `S` ([section 12.6](#126-simultaneous-resolution)). `S` defaults to `players`. With `per E`, the move is a sheet of one order for each element of `E` ([section 9.3](#93-simultaneous-actions)). |

The flow finishes when its last node finishes. `flow_done` then becomes `true` and the engine checks the end conditions ([section 11](#11-end-conditions)).

`repeat until` and `turns` without `once` can run without bound. While they keep producing decisions, the move limit ([section 18](#18-limits)) ends the game. A loop that produces no decision never reaches the move limit, so two more rules apply. A `turns` node finishes after a full cycle in which no player took a turn with a move ([section 8.2](#82-turn-order)). A `repeat until` loop whose iterations reach no decision runs until the step limit, which is a rule fault.

### 8.2 Turn order

```
turns from E [clockwise | counterclockwise] [once] [until C] [skip when P]:
  allow: ACTIONS
  actions: N
  free: ACTIONS
```

- `from E` names the first player. `E` is evaluated when the node starts.
- The direction defaults to `clockwise`, which is ascending seat order with wrap-around.
- `once` gives each player one turn, then the node finishes.
- `until C` is checked before each turn. When `C` is true, the node finishes.
- `skip when P` is checked for each player before that player's turn, with the player as the subject. A skipped player gets no turn.
- When a full cycle passes in which every player was skipped or had no legal move, the node finishes.
- `free: ACTIONS` names actions that the turn allows and that `actions: N` does not count. A free action is allowed also when `allow` does not list it.

```
turn E:
  allow: ACTIONS
  actions: N
```

`turn E:` gives one turn to the player that `E` names, out of seat order, and then finishes. `E` is evaluated when the node starts. The turn follows [section 8.3](#83-turns) and takes the same items as `turns`. A player with no legal move still gets the turn, and it ends at once.

### 8.3 Turns

A turn belongs to one player, who is `current` during the turn.

1. The engine increments `turn_number` and raises `turn_start(p)`.
2. The engine evaluates `actions: N` if present.
3. The player chooses one legal move from the actions in `allow` and `free`. Without `allow`, every action that is not `simultaneous` is allowed.
4. The engine resolves the move ([section 12.4](#124-resolving-a-move)).
5. The turn ends when any of these is true: the player has performed `N` actions that are not free, an effect ran `end turn`, or the player has no legal move. Otherwise the turn continues at step 3.
6. The engine raises `turn_end(p)` and checks the end conditions.

Without `actions: N`, a turn lasts until `end turn` or until the player has no legal move. A game with such turns usually declares a `pass` action that runs `end turn`.

## 9. Actions

```
action NAME(x in DOMAIN, y in DOMAIN, ...):
  label ...
  when CONDITION
  after CONDITION
  do:
    EFFECTS
```

An action is a kind of move. Its parameters are its arguments. Each parameter has a domain, which is a finite collection expression. A parameter can use the parameters before it: `action step(src in board where .top?.owner == current, dst in adjacent(src) where .empty)`. Inside its own domain, a parameter's name also refers to the candidate element, so `o in current.hand where o.effect != trade` means the same as `o in current.hand where .effect != trade`.

- `where` inside a domain filters the elements. `.` refers to the candidate element.
- `when` is a condition over the whole action and all its arguments. It is optional.
- `after` is a condition on the state that the move would produce ([section 9.4](#94-legality-after-the-move)). It is optional.
- `do` holds the effects. They run with `current` set to the acting player.

A move `NAME(a, b)` is legal when every argument is in its domain, as evaluated in the current state, `when` holds, and `after` holds in the trial state of the move. [Section 13](#13-legal-move-enumeration) defines how the engine lists legal moves.

### 9.1 Finite domains

A domain must have a collection type: a zone, a cell, a list, a set, an enum type, a range expression, `subsets(...)`, or `bags(...)`. A type such as `int` or `bool` is not a domain (`E0302`). Since every collection is finite, every action has finitely many legal moves at any time.

### 9.2 Who may act

A turn action belongs to the current player. An out-of-turn decision uses `ask` for one player, `ask each` for several players at once ([section 7.2](#72-asks-to-several-players)), or a `simultaneous` node.

### 9.3 Simultaneous actions

`simultaneous action` declares an action that players choose in secret during a `simultaneous` flow node. A simultaneous action cannot appear in `allow` or `free` (`E0303`). Inside it, `current` is the player who submitted the move.

A `simultaneous` node with `per E` collects one order for each element of `E` from each participant, in one submission called a sheet.

```
simultaneous hold_unit, move_unit, support_unit per units(it)
```

`E` is a collection. It is a flow expression, so it cannot read `current` (`E0301`). It has the participant as the subject ([section 6.3](#63-implicit-subject)), so `per units(it)` and `per .hand` name the participant. `per` comes before `for`. In a `per` node, every listed action takes the element as its first argument, and its first parameter must accept the elements of `E` (`E0307`). The first parameter's domain still decides which elements may take that action, so `move_unit(u in units(current) where .kind == army, ...)` gives move orders to armies only.

Each order is checked on its own against the state of the node, so a sheet cannot express a rule between two orders, such as two units that may not enter one province. A game that forbids such a combination decides it at resolution, in the bodies, or in a `do` block after the node, where every order is readable. This keeps the move tree a sum over the elements instead of a product ([section 13.1](#131-the-move-tree)).

### 9.4 Legality after the move

```
action step(man in board.pieces where .owner == current, dst in board where pseudo(current, man.position, it)):
  after not in_check(current)
  do:
    ...
```

An action may have one `after P` clause. `P` has type `bool` (`E0201`). It reads the parameters, `current`, and the state, but no local of the body.

The trial state of a move is the state that the move would produce. The engine finds it with a trial. It runs the body on a copy of the state, with `current` set to the actor and the parameters bound. After each statement it runs the trigger queue, as in steps 2 and 3 of [section 12.4](#124-resolving-a-move). The trial ends when the body has finished and the queue is empty, before `action_done` is raised. The engine then evaluates `P` on the copy. A trial that the engine does not keep changes nothing, so the ids of later pieces do not depend on how many trials ran.

- The trial is part of the check of a complete argument tuple ([section 13.2](#132-how-each-construct-becomes-finite)). It runs only for tuples that pass `when`, and it shares the step budget of that check.
- A rule fault or a step overrun in the trial makes the move not legal, and the match goes on. The engine records the fault in the match diagnostics so that the author can find it.
- When the engine accepts an `act` move, the trial state becomes the state of the resolution, which goes on at step 4 of [section 12.4](#124-resolving-a-move). The body does not run a second time. The record of the move comes first, then the records of the trial, in the order they were raised.
- The trial of an action with `after` may not ask (`ask` or `ask each`), `roll`, take `random`, `shuffle`, `draw` from a stack with `refill`, or call `can_act` (`E0306`). That covers the body, `P`, the procedures and functions they call, and the triggers the body can start. A trial is then a function of the state and the arguments. A trigger on `action_done` runs after the trial and may do all of these.
- A simultaneous action may have `after`. Its trial decides whether a participant has a legal move (step 1 of [section 12.6](#126-simultaneous-resolution)). At resolution, the engine runs the trial again on the state of that moment. A submission whose trial fails is void (step 5). Otherwise its trial state becomes the state of the resolution, as for an `act` move.
- In every read of the trial, a piece that the trial can move counts as hidden as it was in its place before the trial. The reads of the trial are those of `P`, of the body, of the procedures and functions they call, and of the triggers that the body can start. Nobody sees a trial, so a move in the trial does not make a face known ([section 14.6](#146-the-option-visibility-rule)). The trial cannot read the top of a hidden deck by drawing it, in `P` or in the body. A fact that `when` proves about a variable holds only before the trial, because the body can change the variable.

A promotion that the mover chooses is a parameter, because the body may not ask. A repeated position is tested by comparing the key of the trial state with keys that an `action_done` trigger recorded ([section 6.1](#61-precedence)).

## 10. Triggers

```
on EVENT(PATTERNS) [as NAME] [when CONDITION]:
  EFFECTS
```

A trigger runs effects when an event matches. [Section 12.4](#124-resolving-a-move) defines when triggers run.

### 10.1 Events

| Event | Parameters | Raised when |
| --- | --- | --- |
| `enter(piece, zone)` | the piece, the zone it entered | A piece enters a container zone or a cell of a spatial zone. |
| `leave(piece, zone)` | the piece, the zone it left | A piece leaves, by moving or by `remove`. |
| `shuffled(zone)` | the zone | A zone is shuffled, including by `refill`. |
| `revealed(piece, player)` | the piece, the player | A piece is revealed. |
| `rolled(total)` | the sum of the dice | Dice are rolled. The projected event also carries each die's value, for display. |
| `turn_start(p)`, `turn_end(p)` | the player | A turn starts or ends. |
| `round_start(n)`, `round_end(n)` | the round number | A `rounds` iteration starts or ends. |
| `phase_start(name)`, `phase_end(name)` | the phase | A phase starts or ends. |
| `action_done(name, p)` | the action name, the actor | A move finishes resolving. |

A move raises `leave` before `enter`. `draw 3` raises three `leave` and `enter` pairs, in order. `put` raises only `enter`, and `remove` raises only `leave`. Projected events mark both cases, so the client can fade pieces in and out.

### 10.2 Patterns

Each pattern matches one event parameter.

| Pattern | Matches |
| --- | --- |
| `_` | Anything. |
| A new name, such as `g` | Anything, and binds the value to the name. |
| A zone name, such as `market` | That global zone. |
| `p.vault` | Any player's zone `vault`, and binds that player to `p`. |
| A phase name or an action name | That value. |

The `when` condition is evaluated when the event is raised, with the pattern names bound. For `leave` and `enter`, the piece is already in its new place when the condition is evaluated. If the condition is false, the trigger does not run for this event.

A pattern can also be an integer literal, which matches that number, as in `round_start(3)`.

A trigger that contains an `ask` needs a name (`as set_bonus`), so that views can refer to the ask.

## 11. End conditions

```
end when CONDITION: winner E
end when CONDITION: draw
end when CONDITION: rank by KEY, KEY, ...
end when CONDITION: score E
end after PHASE when CONDITION: OUTCOME
```

- `winner E` makes player `E` the winner, or every player in a collection `E`. Everyone else loses. An empty collection makes every player lose, so `winner []` ends a cooperative game in a shared loss.
- `draw` ends the game with no winner.
- `rank by` sorts players by the first key, highest first, then by the next keys to break ties. The subject is the player. Players with equal keys share a rank, and the next rank skips the shared places: 1, 1, 3.
- `score E` gives every player rank 1 and records the integer `E` as the shared score of the match result. A cooperative game such as `hanabi.kmj` uses it.

The engine checks the clauses in source order at the check points in [section 12.4](#124-resolving-a-move). The first clause whose condition holds ends the game.

A clause `end after P when C` is checked only when phase `P` finishes, after the triggers of its `phase_end`. That check point takes only the clauses that name `P`, and the other check points take only the clauses without `after`. So `end after showdown when ...` ends a poker match between hands and never while chips are in the pot.

An end clause may read `current`. At a check point inside a running turn, `current` is the player of that turn. At a check point where no turn is running, a clause that reads `current`, in its condition or its outcome, does not hold. So `end when vp(current) >= 10: winner current` lets a player win only on their own turn.

If the flow finishes and no clause holds, the game ends in a draw and the checker has already warned (`W0701`).

## 12. Execution model

### 12.1 State

The engine state of a match is:

- the values of all variables, fields, and map entries,
- every piece, its container, and its position,
- the reveal set of each piece,
- the flow cursor: the path of running flow nodes, with their counters,
- the continuation stack of a suspended resolution, with the answers already given to a running `ask each` ([section 12.5](#125-ask-suspension-and-resumption)),
- the pending trigger queue,
- the secret submissions of a running `simultaneous` node,
- the random stream key, derived from the seed, and the stream position ([section 12.7](#127-randomness)),
- the move count, `turn_number`, and `round_number`.

Every part of the state is plain data, so the engine can store a match, send it to another server, and resume it. Because the state holds the stream key and every hidden piece, the state is secret as a whole. The platform stores snapshots encrypted, never sends a state to a client, and sends no state hash to a client before the match ends. A hash of a small hidden state could be matched by trying every possible state.

### 12.2 Decision points

The engine advances on its own until it needs a player. That place is a decision point. There are three kinds.

| Kind | Who decides | Legal moves |
| --- | --- | --- |
| Turn decision | `current` | Every legal invocation of an allowed action. |
| Ask decision | The asked player. For an `ask each`, every asked player who has not answered. | Every valid answer of that player to the ask. |
| Simultaneous decision | Every participant, until the node reveals | Every legal invocation of the listed simultaneous actions. In a `per` node, every sheet of legal orders. |

A move is one of: `act(action, args)` for a turn decision, `answer(ask, choice)` for an ask, and `submit(action, args)` for a simultaneous decision. In a `per` node, a submission is `submit(orders)`, with one `(action, args)` order for each element of the sheet. Each move carries the sequence number of the decision it answers. The asked players of an `ask each` answer one sequence number, each once. The engine rejects a move whose number is stale, and a second answer of one player, so a repeated or delayed message has no effect. A `submit` also carries the submitter's own counter, which starts at 1 in each simultaneous node and grows with each submission. The engine ignores a `submit` whose counter is not above the last accepted one, so a delayed copy of an old submission cannot replace a newer one.

### 12.3 The history

The history of a match is the list of accepted moves in order. A timeout move ([section 12.9](#129-timeouts)) is recorded as the move the engine chose. The history, the game version, the options (the player count, every declared `option`, and one value per seat for each per-player option, [section 5.8](#58-options)), and the seed determine every later state.

### 12.4 Resolving a move

The engine resolves a move in these steps.

1. Check that the move is in the legal move set of the decision. If it is not, reject it. The state does not change.
2. Run the effects. For an `act` move these are the action's `do` block. For an `answer` move, the engine resumes the suspended effect. An answer to an `ask each` that other players have not yet answered only stores the answer, and the resolution stays suspended. For an `act` move or a resolved submission of an action with `after`, the check of step 1 has already run the body and its triggers in the trial, so the engine keeps the trial state and goes on at step 4 ([section 9.4](#94-legality-after-the-move)).
3. After each effect statement in the action body, run the trigger queue (below).
4. When the body finishes and the queue is empty, raise `action_done` and run the queue again.
5. Check the end conditions, unless the move resolves inside a simultaneous node ([section 12.6](#126-simultaneous-resolution)).
6. Advance the flow to the next decision point. Along the way, `do` blocks run, events are raised, the trigger queue runs, and the end conditions are checked after each `do` block and each `turn_end`.

**The trigger queue.** The engine keeps one first-in, first-out queue of matched triggers.

- When an event is raised, the engine tests every trigger in source order. Each trigger whose pattern and `when` match is appended to the queue with its bindings.
- The engine runs the queue after each effect statement of an action body, a flow `do` block, a procedure called from them, or `setup`. It takes the first entry, runs its body to completion, and repeats until the queue is empty.
- Events raised inside a trigger body are appended to the same queue. They run after the triggers already queued. So triggers resolve breadth-first, in a fixed order.
- A trigger body that reaches an `ask` suspends the whole resolution, queue included.
- The events that the flow raises (`turn_start`, `turn_end`, `phase_start`, `phase_end`, `round_start`, `round_end`) are drain points too. The engine runs the queue right after it raises each of them, before any end check that follows.
- Inside a trigger body, `current` is the player who was current when the event was raised. A trigger whose event can be raised while no player is current may not read `current` (`E0301`).

The queue runs after every simple statement at any depth, including statements inside `if`, `match`, and `for each` bodies. A compound statement does not add a drain point of its own.

When an answer resumes an ask inside a trigger that a flow event started, the engine checks the end conditions when the resumed work finishes.

**End checks.** End conditions are checked only at these points: after a move resolves completely outside a simultaneous node, after the last submission of a simultaneous node resolves, after each flow `do` block, after each `turn_end`, after each phase that an `end after` clause names, and when the flow finishes. An end check never happens while a resolution is suspended at an ask. So a game never ends in the middle of an effect.

### 12.5 Ask suspension and resumption

When an effect reaches `ask`:

1. The engine evaluates the option collection and the count.
2. If no valid answer exists, it is a rule fault. If exactly one valid answer exists and the option set is public ([section 7.1](#71-ask)), the engine uses it and continues.
3. Otherwise the engine saves a continuation and creates an ask decision for the asked player.

An `ask each` runs steps 1 and 2 for each player of `S` in order ([section 7.2](#72-asks-to-several-players)). If any player is left to ask, the engine saves one continuation and creates one ask decision for all of them. It keeps each answer until the last one arrives.

The continuation is a stack of frames. Each frame records the code location of a block (the IR node id of the statement), the index of the next statement, the local bindings, the current player, and the remaining elements of each running `for each` snapshot. Because Komaji has no recursion, the stack depth is bounded by the nesting depth of the source. The trigger queue is saved with the continuation.

When the answer arrives, the engine binds the answer to the ask's name and continues from the saved location. For an `ask each`, the last answer binds the map of every answer. The state between the ask and the answer is visible to all players as it is, so other players see a partly resolved action. Asks can follow one another and can ask different players, as the `thief` effect in `gem_market.kmj` does.

### 12.6 Simultaneous resolution

A `simultaneous` node runs in these steps.

1. The engine evaluates `S` and drops repeated players, keeping the first of each. It computes the legal moves of each participant against the same state. A participant with no legal move is left out. The participants keep the order of `S`. In a `per` node, the engine evaluates `E` for each participant, with the participant as the subject, and drops repeated elements, keeping the first of each. It then drops each element that has no legal order. The rest is the participant's element list, in the order of `E`. A participant whose list is empty is left out.
2. Each participant submits one move. In a `per` node, the move is a sheet with one order for each element of the list, in list order. Each order is a legal move of a listed action whose first argument is that element. The orders are checked one at a time against the same state, so no order constrains another, and one order that is not legal makes the whole sheet not legal. A replacement replaces the whole sheet. The server keeps the move secret. Other players see only that the participant has submitted (`p.submitted` in a view). Until the node reveals, a participant may submit again, and the new move replaces the old one. A replacement shows nothing new to other players. A participant's clock stops at their first submission and does not run again for a replacement. A participant who timed out holds the timeout move as a submission and may still replace it until the node reveals. Every submission, replacements included, is a move in the history and changes the state.
3. When every participant has a submission, or the clock of every participant without one has run out, the engine reveals all submissions at once, raising one log entry per submission. A participant whose clock ran out gets the timeout move of [section 12.9](#129-timeouts), unless they already had a submission.
4. The engine resolves the submissions one at a time in the order of the participants, and the orders of a sheet in list order. Each resolution is a normal resolution ([section 12.4](#124-resolving-a-move)) with `current` set to the submitter, without its end check.
5. Before each resolution, the engine checks the submission against the state at that moment. If it is no longer legal, because an earlier submission changed the state, it is void: the engine skips it and logs that it was void. The check has a step budget of its own, as at submission ([section 12.8](#128-step-limit)), so a check that runs past it makes the order void and does not fault the match. In a `per` node, each order is checked and resolved, or voided, on its own.

The engine checks the end conditions once, after the last submission resolves, and not after each one. So an end clause never sees the results of only some submissions. Only the move limit ([section 18](#18-limits)) can end the game in the middle of a node.

Asks inside a simultaneous action run in turn, during step 4.

A replacement does not count toward the move limit of [section 18](#18-limits). A participant may replace a submission at most 20 times in one node. The engine rejects further replacements.

### 12.7 Randomness

All randomness in a match comes from one stream.

- The server creates a 256-bit seed when the match starts. The seed never leaves the server while the match runs.
- The stream is ChaCha20, keyed by the seed, with a zero nonce. The state holds the stream position.
- The stream yields 32-bit words: ChaCha20 blocks with the block counter starting at 0, each block read as sixteen little-endian words in order.
- `uniform(n)` sets `limit = 2³² − (2³² mod n)`. It takes the next word `x`, takes another while `x ≥ limit`, and returns `x mod n`. When `n` is a power of 2, `limit` is 2³² and no word is rejected.
- `shuffle` is a Fisher-Yates shuffle: for `i` from `count - 1` down to 1, swap positions `i` and `uniform(i + 1)`. Positions count from the bottom of the zone.
- `roll dK` returns `1 + uniform(K)` for each die, in order.
- `random N from S` runs the first `N` steps of the same shuffle on a copy of `S` and returns the chosen elements in the order of `S`.

The engine uses a cryptographic stream because players observe some random results, such as dice. A plain generator would let a player rebuild its state from those results and predict the order of a hidden deck.

At the start of the match, the server publishes the SHA-256 hash of the seed. After the match ends, it publishes the seed. Any player can then replay the history and confirm that the server did not change the random results.

### 12.8 Step limit

A resolution is the work from one accepted move to the next decision point. The engine counts one step for each IR expression node it evaluates, each IR statement it runs, each item of a list literal, each element that a built-in, a range, or a filter visits, and each element of a value that a store writes, the elements of nested lists, sets, and maps included. An expression or a statement that builds a list, set, or map also counts the nested elements of each value that it takes in, such as the lists that the lambda of `values` returns. So `0..1000000` costs a million steps, not one, a stored list of lists costs every element in it, and every value that a local holds was counted when it was built. Counting over IR nodes makes the count the same in every engine ([ir-schema.md](ir-schema.md)). A resolution that exceeds the step limit ([section 18](#18-limits)) is a rule fault.

The check of a move comes before the engine accepts it, so it is not part of the resolution. Each act move, each order of a sheet, and each answer is checked as one candidate, with a step budget of its own equal to the step limit ([section 13.2](#132-how-each-construct-becomes-finite)). A check that runs past it makes the move not legal. The check of an order when a simultaneous node reveals works the same way ([section 12.6](#126-simultaneous-resolution)).

### 12.9 Timeouts

When the header sets `timeout`, each decision has that many seconds. When a player runs out of time, the engine takes the first legal move in canonical order ([section 13.3](#133-canonical-order)) and records it in the history like any other move, with a mark that a timeout chose it. In a simultaneous node and in an `ask each`, each participant has their own clock. In a `per` node, the timeout move is a sheet with the first legal order of each element, in canonical order. A sheet already submitted stays.

Choose the first domain value with care. For example, `bid(amount in 0..current.coins)` makes a timed-out player bid 0. In a `per` node, declare the default order first, such as `hold_unit` in `diplomacy_orders.kmj`. Put the passive option of an ask first, so that a timeout passes. With `pick up to N`, the timeout answer is `[]`. The enum `Reply` of `catan.kmj` lists `decline` before `accept`.

### 12.10 Rule faults

A rule fault is an error in the rules that the checker could not rule out, such as a `first` of an empty list, an index outside a list, or an exceeded step limit. When a fault happens:

1. The engine discards the partial resolution. The state goes back to the moment before the move.
2. The match stops with the status `faulted` and no result.
3. The platform reports the fault, with the history and a trace, to the creator.

A fault inside a trial is not a fault of the match. It makes the move not legal ([section 9.4](#94-legality-after-the-move)).

Faults should not reach players. The creator tools run random legal playouts before publishing ([architecture.md](../../docs/architecture.md)) to find them.

## 13. Legal move enumeration

### 13.1 The move tree

The engine represents the legal moves of a decision as a tree.

- For a turn or simultaneous decision, the root has one child per allowed action that has at least one legal move. Each action node has one child per legal value of its first parameter. Each of those has one child per legal value of the second parameter, given the first, and so on. A leaf is one complete legal move.
- For a `per` decision, the root has one child per element of the list, in list order. Each element node has one child per listed action with a legal order for that element, and below it the values of the second and later parameters. A legal submission is one leaf under every element node. So the tree grows with the sum over the elements, not their product.
- For an ask, the root has one child per valid answer. For an ask of several elements, each child is one valid selection. For `pick order`, the tree has one level per position: the root has one child per element, each of those one child per remaining element, and so on, so a leaf is a complete order.

The engine removes every branch that has no leaf. So a highlighted element always leads to at least one complete legal move.

### 13.2 How each construct becomes finite

| Construct | Values the engine enumerates |
| --- | --- |
| `x in Z` for a container zone | The pieces of `Z`. |
| `x in Z` for a spatial zone | The cells of `Z`. |
| `x in E` for an enum | The members of `E`. |
| `x in a..b` | The integers from `a` to `b`. |
| `x in players` and other lists | The elements. |
| `xs in subsets(S, a..b)` | Every sub-list of size `a` to `b`. |
| `xs in bags(S, a..b)` | Every multiset of size `a` to `b`, as a list in the order of `S`. |
| `D where P` | The elements of `D` for which `P` holds. |
| `when C` | Complete argument tuples for which `C` holds. |
| `after P` | Complete argument tuples whose trial state satisfies `P` ([section 9.4](#94-legality-after-the-move)). |
| `pick N from S` | Every `N`-element combination of `S`. |
| `pick a..b from S`, `pick up to N from S` | Every combination with a size in the range. |
| `pick order from S` | Every ordering of `S`, one position per level of the tree. |

An implementation may evaluate a conjunct of `where` or `when` as soon as the parameters it reads are bound, but the result must equal the full product filtered by every condition. Inside a resolution and in a page of the move tree, the step count follows the canonical evaluation of [SEMANTICS.md](SEMANTICS.md), so early evaluation must not change it.

A rule fault while the engine evaluates one candidate, in its domain, its `where` filter, `when`, or the trial of `after`, makes that candidate not legal. Each candidate has its own step budget equal to the step limit, so a candidate that runs past it is not legal either. A check inside the check of another candidate, such as `can_act` inside `when`, never gets more than what is left of the outer budget. The engine records the fault in the match diagnostics and goes on. This holds the same way in the canonical search, in move tree pages, and in move validation. Move validation runs before the move is accepted and outside every resolution, so its steps never count toward one ([section 12.8](#128-step-limit)). It charges what the canonical search charges for the same argument tuple: its domains, `where`, `when`, and the trial of `after`. A test of membership in a domain costs nothing, and so does the check of an answer. So a player cannot stop a match by sending a move whose check would fault.

### 13.3 Canonical order

Moves have a fixed order: actions in declaration order, then each parameter's values in domain order. Domain order is the order of the collection: zone order, cell order, enum order, ascending integers, and for subsets and bags, by size, then by position. Timeouts ([section 12.9](#129-timeouts)) and the move tree use this order.

### 13.4 Budget

Subsets and orderings can make a tree large: a 13-card hand has 8,192 subsets, and 8 cards have 40,320 orderings. The engine builds the tree lazily. It expands a branch when the client, a bot, or a custom part asks for it, and it checks a full selection directly when a player confirms it. Each page of the tree runs within one step budget equal to the step limit, and the integers of a range count toward it. When the budget runs out, the page returns the children that it has found and reports that more follow, with the place where the next page starts ([SEMANTICS.md section 8.3](SEMANTICS.md#83-the-move-tree)). The canonical order fixes where the budget runs out, so every engine returns the same page. The checker computes an upper bound on each decision from the range types and zone sizes. It warns (`W0304`) when the bound passes the move budget in [section 18](#18-limits). A decision with no finite bound, such as one over a domain `0..n` with `n` of type `int`, counts as past the budget. A zone holds at most the pieces of its components. When every `put` of a component is in `setup`, the checker bounds its pieces by those statements. A `put` anywhere else sets that bound to the piece limit of 10,000.

## 14. Visibility and per-player projection

The server holds the full state. For each viewer it computes a projection: the state as that viewer may see it. The server sends a viewer only its projection and the events in their projected form. A client never receives data that its player may not see. So no view and no custom part can reveal hidden information, because the information is not on the client.

### 14.1 Zone visibility

| Visibility | Owner of the zone or piece | Other players |
| --- | --- | --- |
| `public` | Every piece with every field. | Every piece with every field. |
| `hidden` | The count, the order, and each piece as a handle with its public fields. | The same. |
| `owner_only` | Every piece with every field. | As `hidden`. |
| `count_only` | The count only. | The count only. |
| `shown to S` | As for other players. | Every piece with every field for a player in the seat set `S`. As `hidden` for every other player. |

For a per-player zone, the owner is the player who has the zone. For a global zone declared `owner_only`, the owner of each piece is its `owner` field, and the checker requires every component in the zone to have one (`E0801`). This rule supports boards where each player sees only their own pieces.

In `shown to S`, `S` is the seat set. It has type `list of Player`. It may read only values that the lobby fixes: `players`, `player_count`, `.seat`, `left_of`, `right_of`, `others`, options, per-player options, enum members, literals, `owner`, and functions that read only these (`E0806`). In a per-player declaration, `owner` is the player who has the zone or variable. In a global zone, `owner` is the `owner` field of each piece, and when `S` reads `owner`, every component in the zone needs that field (`E0806`). The engine evaluates `S` once for each owner when the match starts, after the options and before the variable initializers, and a rule fault there stops the match before it starts ([section 5.5](#55-setup)). The set never changes during the match. So every player knows who sees each zone, as at a real table.

```
per player:
  zone hand: stack of Card, shown to others(owner)
zone board: grid 5 by 5 of Card, shown to players where .role == spymaster
```

Three other visibilities are seat sets too. `public` is `shown to players`, `hidden` is a set with no seat, and `owner_only` is `shown to [owner]`. A set that depends on hidden roles, as in a werewolf game, is not a seat set. Such a game keeps `owner_only` role cards and `reveal`.

`reveal X to P` adds `P` to the reveal set of `X`. A viewer in the reveal set sees `X` as `public`. Shuffling the zone of `X` clears the set. Moving `X` to another container clears the set too, unless both containers are `hidden`, `owner_only`, or `shown to`. A move between two such containers keeps the set, and adds the players who saw `X` in the old container: its owner when that container is `owner_only`, and its seat set when that container is `shown to`. So every player who saw the face of `X` just before the move still sees it after the move. In a spatial zone, each cell is a container. A reveal does not show a piece in a `count_only` zone. Every viewer learns that a reveal happened, and every viewer, the players in the set included, sees only the count of the zone. In any other zone, only the players in the set see the piece.

Cell fields are visible wherever the zone is not `count_only`.

### 14.2 Variable visibility

| Visibility | Who sees the value |
| --- | --- |
| `public` | Everyone. |
| `owner_only` | The owning player of a per-player variable. |
| `hidden` | Nobody. The rules use it, and the history replay shows it after the match. |
| `shown to S` | The players of the seat set `S` ([section 14.1](#141-zone-visibility)). A global variable has no owner, so its set cannot read `owner` (`E0806`). |

### 14.3 Piece identity in projections

Every piece has a stable id inside the engine. A viewer sees a piece in one of two ways:

- As its id, with its fields, when the piece is visible to that viewer.
- As a handle, when it is not. A handle is an opaque token, made for that viewer only.

The server gives a piece a new handle for a viewer each time one of these happens: the piece enters a container where the viewer cannot see it, the piece's zone is shuffled, or the piece's reveal for that viewer ends. A handle stays the same while the piece stays in one hidden container. A move that keeps the reveal set ([section 14.1](#141-zone-visibility)) ends no reveal. A viewer in the set sees the piece as its id before and after the move, so the new handle reaches only the viewers who cannot see the piece. Handles come from a keyed hash of the piece id, the viewer, and a counter, under a per-match secret key. That key is not the game seed.

A handle carries the component type of its piece and the public fields, so the client can choose the `back` look. A zone that holds several component types therefore shows which type each hidden piece is, as differently backed cards do at a real table.

A piece held in a variable or a field is projected by its own rule. Events and answer records follow [section 14.4](#144-events-and-log-in-projections) and [section 14.5](#145-decisions-in-projections) instead. If the viewer can see the piece, the value is its id. Otherwise the value is an opaque token made for this value and this viewer, which never equals a zone handle. The token changes only when a `set` stores into the variable or the field. It does not change when the piece moves or its zone is shuffled, so it never tells a viewer when the piece moved or which handle it has. A piece in a `count_only` zone and a removed piece project as such a token too. So a public variable that points at a card cannot be used to follow the card through a shuffle. The option rule gives a comparison of pieces, `in`, `.location`, `.position`, and `is` the visibility of the piece's place, so the legal moves cannot follow the card either ([section 14.6](#146-the-option-visibility-rule)).

A client may name a piece by its id only while that viewer sees the piece as an id. The engine rejects a move that names any other piece by id, and the rejection says no more than that the move is not legal.

This rule lets the client animate every movement while preventing tracking. A viewer can follow "the card my opponent just drew" while it stays in their hand, as at a real table. A viewer cannot follow a card through a shuffle, because the handles after a shuffle are new and unrelated.

### 14.4 Events and log in projections

The server projects each event for each viewer.

- A move event names the piece by its id or handle, as the viewer saw it before and after the move. A piece drawn from a hidden deck into the viewer's own hand arrives as a handle leaving the deck and an id entering the hand. The client shows this as a card flipping into the hand.
- A `count_only` zone takes part in events only as a count change.
- The engine builds the log from projected events. Each player's log shows only what that player could see.
- Each viewer's stream numbers its own events without gaps. A viewer cannot tell from the numbering that events went to other viewers.

### 14.5 Decisions in projections

- Every viewer sees which players the engine is waiting for.
- During an `ask each`, every viewer sees who has answered. Only the answering player sees an answer before the ask closes. At the close, every viewer receives the record of each answer, in the order of `S`.
- Every viewer receives the record of an answer. Each chosen element is projected for that viewer: an enum member, a number, or a player as itself, and a piece by the rule above. So other players learn which handle was chosen, never a hidden face.
- So the values that an ask of enum members, numbers, booleans, or players, or lists of these, can choose from must be public, and so must its count, even when the asked player may see them (`E0802`). A `where` on the options only limits what the asked player may choose, and the choice is theirs to show. With `pick order`, the answer holds every option, so the `where` must be public too.
- Only the deciding player sees the ask name, its prompt, its options, and its legal move tree. Other players see "waiting for Alice". So the choice of which ask to show does not leak which branch of an effect is running.
- Every player can see when a turn ends because the player had no legal move or an effect ran `end turn`, and when a player is left out of a simultaneous node or an element is dropped from a sheet, as at a real table. The checker warns (`W0804`) when any of these facts depends on hidden information.
- In a simultaneous node, every viewer sees who has submitted. Only the submitter sees their own submission before the reveal, including each replacement. In a `per` node, every viewer sees the orders of each sheet at the reveal, and so which elements had an order.
- The seed and the random stream position are never in a projection. The seed hash is public.

### 14.6 The option visibility rule

The legal move set itself can leak information. Suppose an action is legal only when an opponent holds a red card. Then the highlight on that action tells the player what the opponent holds. Komaji forbids this with a static rule:

> Every value that decides a player's options must be visible to that player.

For each action and each ask, the checker collects every state read in the domains, the `where` filters, the `when` condition, the `after` condition with the trial it runs ([section 9.4](#94-legality-after-the-move)), the ask's option set and count, and the functions they call. It tags each read with the deciding player: `current` for a turn action or a simultaneous action, and the asked player for an ask. Then it checks the reads against [sections 14.1](#141-zone-visibility) and [14.2](#142-variable-visibility). An ask whose answer every viewer receives as itself also needs public values ([section 14.5](#145-decisions-in-projections)).

| Read | Allowed when |
| --- | --- |
| A public variable, a public zone, a public field | Always. |
| The count of any zone | Always. |
| A face field of a piece in an `owner_only` zone | The checker can prove the deciding player is the owner, for example `current.hand` in a turn action. |
| An `owner_only` variable | Same as above. |
| A face field of a piece in a `shown to` zone, or a `shown to` variable | The checker can prove that the deciding player is in the seat set, for example `p.hand` shown to `others(owner)` with `p in others(current)`. |
| A face field in a `hidden` or `count_only` zone, or a `hidden` variable | Never. |
| A comparison of two pieces, `in` on a piece, `.location`, `.position`, or `is` | The deciding player sees the place of the piece: always in a `public` zone, as for a face field in an `owner_only` or `shown to` zone, and never in a `hidden` or `count_only` zone. A piece held in a variable can be in any zone of its component. |

The last row keeps the promise of [section 14.3](#143-piece-identity-in-projections), because no highlight can then follow a hidden piece through a shuffle or into a hidden container.

The checker treats reveals as absent, because a reveal is a run-time fact. One exception holds inside an effect body: after `reveal X to players`, where `X` cannot be in a `count_only` zone at the reveal, every player knows the face of `X` for the rest of that body ([CHECKER.md section 9.6](CHECKER.md#96-knowledge-in-effect-bodies)). Inside a trial, no move makes a face known, because nobody sees a trial. A violation is `E0802`. The rule applies to the option set, not to the effects: an effect may read anything, because effects run on the server and their results reach players only through projections.

### 14.7 Spectators

A spectator is a viewer without a seat. A spectator sees a piece or a variable only when every seat sees it. So a spectator sees public data, counts, and a piece revealed to every player, but no Hanabi hand, which its owner does not see. A spectator who saw such a hand could tell its owner what it holds. Platform settings may offer delayed full-information spectating ([architecture.md](../../docs/architecture.md)).

## 15. Views

### 15.1 Structure

```
view [NAME] [extends PARENT] [when CONDITION]:
  layout:
    NODE
  look ...
  on ...
  prompt for ...
```

A view has at most one `layout`, any number of `look` declarations, gesture bindings (`on`), and `prompt` lines. Every part of a view is optional. A view without `layout` uses the generated layout ([section 15.9](#159-generated-ui)). A file without any view uses a fully generated UI.

### 15.2 View scope

A view reads the projection of `me`. In a view:

- The checker types every value that might be hidden from `me` as optional: a face field of a piece, another player's `owner_only` variable, a `shown to` variable whose set may not hold `me`, and a `hidden` variable. For example, in `Hand(p.hand)` for another player `p`, `.suit` has type `Suit?`. In a `back` look ([section 15.4](#154-looks)) the checker allows only public fields.
- A view may call a rules `fn` only when every read in it is public (`E0803`). `Counter(territory(p))` in `honeycomb.kmj` is allowed because the board is public.
- A view cannot run effects, roll dice, or declare actions. It cannot call `can_act`, which runs the legal move search on the full state (`E0101`), and it cannot call a rules `fn` that calls `can_act` (`E0803`).
- In a view, `==` on two pieces is true only when both are the same visible piece, or the same handle, or the same token. Two hidden pieces from different places compare as different, even when they are one piece.
- A spectator has no `me`. The checker still types `me` as `Player`, and the client leaves out every layout node whose expression reads `me`.
- Views have two value types that rules do not have. `text` is a plain string or a localized text literal ([section 3.7](#37-labels-and-localized-text)). `color` is a seat color such as `p.color`, a theme color name such as `"accent"`, or a string `"#rrggbb"`. Part props and custom part props can have these types.

The view also has these built-in members, which the rules cannot read:

| Member | Meaning |
| --- | --- |
| `p.color` | The seat color the platform assigned to player `p`. |
| `p.name` | The display name of `p`. |
| `p.submitted` | Whether `p` has submitted in the running simultaneous node, or has answered the running `ask each`. |
| `p.connected` | Whether `p` is online. |
| `timer` | The clock of the current decision ([section 6.4](#64-built-in-names)). |

### 15.3 Layout

`layout:` holds one root node. A node is a part, a container with children, a `for each` node, or an `if` node.

```
layout:
  Table:
    top:
      Row:
        for each p in others(me):
          PlayerArea(p)
    center:
      HexGrid(board, orientation: "pointy")
    bottom:
      PlayerArea(me):
        Hand(me.hand)
```

| Container | Children |
| --- | --- |
| `Table` | Named slots `top`, `bottom`, `left`, `right`, `center`. Each slot holds one or more nodes. |
| `Row` | Children left to right. |
| `Column` | Children top to bottom. |
| `Stack` | Children on top of one another, the last on top. |
| `Free` | Each child gives `x:` and `y:` in layout units, where the container is 1000 units wide. A child can also give `w:` and `h:` in the same units. Without them it takes its natural size. |

A name followed by `:` and children is a slot when the parent container declares that slot, and a part with children otherwise. `PlayerArea(p):` is a part with children. `top:` inside `Table` is a slot. The checker resolves this from the container's declaration (`E0901` for an unknown slot).

`Part(args) as name` names an instance so that a gesture binding can refer to it, as `BidDial(...) as dial` does.

[builtin-parts.md](builtin-parts.md) lists every built-in part, its props, its events, and its default gestures.

### 15.4 Looks

A look says how a piece or a cell is drawn, separate from the rules. An artist can replace every look without touching `rules`.

```
look Gem as CardFace(title: .color, corner: .cost, image: "art/gem_{.color}.png")
look Gem back as CardBack(image: "art/gem_back.png")
look Cell of board as Tile(image: "art/rock.png" if .blocked else "art/grass.png")
```

- `look T as Template(props)` draws a visible piece of component `T`. The subject is the piece.
- `look T back as Template(props)` draws a piece of `T` that `me` cannot see. It may read only public fields.
- `look Cell of Z as Template(props)` draws each cell of spatial zone `Z`. The subject is the cell. `look Corner of Z` and `look Side of Z` draw the corners and the sides of a hex zone.
- A look may write its props as a block of `name: expr` lines instead of an argument list.

A template is a built-in look template ([builtin-parts.md](builtin-parts.md)) or a custom part ([section 16](#16-custom-parts)). A custom part used as a look gets no pointer input, because the zone part around it handles gestures. A view shows at most 64 custom look instances at once. Pieces beyond that limit use the look's fallback. Without a look, the client draws a default: a labeled token for pieces in spatial zones and a card for pieces in container zones, with the component label and field values as text.

### 15.5 Gesture bindings

A gesture binding maps a user gesture to an action. The view does not create moves. It fills in action arguments, and the engine decides whether the result is legal.

```
on tap c in board -> place(c)
on drag o in me.hand to order_discard -> play(o)
on drag _ in me.pool to c in board -> place(c)
on select cards in me.hand, confirm {en: "Swap", ja: "入れ替える"} -> swap(cards)
on button {en: "Pass", ja: "パス"} -> bid(0)
on dial.commit(n) -> bid(n)
```

| Gesture | Meaning |
| --- | --- |
| `tap x in S` | The player taps one element of `S`. |
| `drag a in S to b in T` | The player drags a piece from `S` and drops it on an element of `T`. Either name can be `_`, and either `name in` can be left out. |
| `select xs in S, confirm TEXT` | The player selects several elements of `S`, then presses a button with `TEXT`. `xs` is the selection, in the order of `S`. |
| `button TEXT` | The client shows a button in the action bar. The layout can place the action bar with an `ActionBar` part. Without one, the action bar sits under the `Prompt`. |
| `inst.event(names)` | A custom part instance `inst` emits `event` ([section 16.4](#164-events)). |

A source `S` is an expression of pieces or cells, and a zone stands for its elements ([section 4.8](#48-zones-as-collections)). An element counts as part of a source only where a part in the layout displays it.

These cases need a rule:

- When the target of `drag` is a container zone written without a name, such as `to order_discard`, the whole area of every part that displays that zone takes the drop, even when the zone is empty.
- When one tap lands on a piece that sits on a cell, and both a binding on the piece and a binding on the cell are live, the binding on the piece wins.
- When several `tap` bindings are live on one element, the first of them in written order runs. A binding is live on an element only when it produces a legal move with it ([section 15.6](#156-highlighting-and-blocking)), so a binding without a legal move never takes the tap. Generated bindings ([section 15.9](#159-generated-ui)) come after every written binding, in the order of their actions.
- When several `drag` bindings are live on one dragged piece and one drop target, the first of them in written order runs. A `drag` binding is live only when it produces a legal move with that piece and that target, so a binding without a legal move never takes the drop.
- In a `Stack`, a tap goes to the topmost child that has a live element under the pointer, and passes through the children above it ([builtin-parts.md](builtin-parts.md#stack)).
- When a `tap` binding and a `select` binding share elements, a tap runs the `tap` binding, and a long press or a secondary click starts selection mode for the `select` binding. A drag starts only when the pointer moves past a small threshold, so a long press that does not move never starts a drag.

The arguments on the right side are expressions over the gesture names, `me`, literals, and projected state. Arguments may be left out at the end. When a gesture fills only the first arguments, the client completes the move with a prompt for the rest ([section 15.7](#157-prompts)). When the move tree holds exactly one completion, the client sends that move without a prompt, so a chess move that is not a promotion needs no choice of piece.

In a `per` node, a binding produces one order, not a submission. The client keeps a draft sheet that starts at the timeout sheet ([section 12.9](#129-timeouts)). A gesture replaces the draft order of its element, which is the order's first argument, so the client never prompts for that argument. A binding that leaves out the first argument applies to the element selected in the draft sheet of the `Prompt`. The `Prompt` shows the draft sheet and a confirm button that submits it. The draft stays on the client and enters no record.

### 15.6 Highlighting and blocking

The client computes highlights from the move tree of the deciding player. The view author writes no highlight code.

- An element `e` of a binding's source is live when the move tree holds a legal move that the binding produces with `e`. The client marks live elements and dims the rest while the player is deciding.
- For `drag`, picking up a live piece marks the live targets for that piece. Dropping on any other place returns the piece.
- For `select`, an element is live when some legal selection contains it, given the elements already selected. The confirm button is enabled only when the selection is a legal move.
- A gesture on an element that is not live does nothing and shows a short "not allowed" cue.
- In a `per` node, the client computes highlights from the subtree of each element ([section 13.1](#131-the-move-tree)). So an element is live for a binding where it has a legal order that the binding produces.

When `me` has a pending ask, the options of the ask become live wherever a part displays them, without any binding. A tap answers a `pick 1`. A larger pick enters selection mode with a confirm button. For `pick order`, the player taps the options in the order they choose, and the confirm button is enabled once every option has its place. A shown `PlayerArea` displays its player, so the options of an ask over players are live on those areas ([builtin-parts.md](builtin-parts.md#playerarea)). Options that no part displays, such as enum members, numbers, lists, and players without a shown `PlayerArea`, appear as buttons in the prompt. The button of a list option shows the labels of its elements in order. Integer options that form a range appear as a slider instead ([section 15.7](#157-prompts)).

### 15.7 Prompts

The `Prompt` part shows the decision `me` is making. It shows the prompt text, the options no part displays, and a confirm or cancel button when needed. When the domain of an argument the client completes is an integer range `a..b`, or an ask picks one integer from such a range, the prompt shows a slider over the legal values with a confirm button, in place of one button per value. If the layout has no `Prompt`, the client places one above the `bottom` slot when the root is a `Table`, and at the end of the root container otherwise.

The prompt text comes from the first match in this list:

1. A `prompt for ACTION.ASK: TEXT` line in the active view, for an ask.
2. A `prompt for ACTION: TEXT` line, for completing an action's arguments.
3. The `label` of the ask or the action in `rules`.
4. The name derived from the identifier.

### 15.8 Automatic animation

Every projected event names pieces by id or handle ([section 14.3](#143-piece-identity-in-projections)). So the client animates without any view code:

- A move event slides the piece from its old place to its new place.
- A piece that changes from a handle to an id flips face up, and from an id to a handle flips face down.
- A `shuffled` event plays a shuffle on the zone. The handles change, and the client does not pair old and new handles.
- A `rolled` event rolls each `Die` part that has no value of its own ([builtin-parts.md](builtin-parts.md)) and lands it on the result.
- A created piece fades in. A removed piece fades out.
- When no part displays the old or the new place of a piece, the piece slides to or from the `PlayerArea` of the zone's owner. For a global zone, or when that `PlayerArea` is not shown, the piece fades instead. A `count_only` zone animates only its count.

The client queues animations in event order. A player can speed them up or turn them off in the client settings.

### 15.9 Generated UI

When the file has no view, or a view has no layout, the client builds one from the rules:

| Rules | Generated part |
| --- | --- |
| `grid` zone | `Grid` |
| `hex` zone | `HexGrid` |
| `graph` zone | `Graph` |
| `stack` zone, `hidden` | `Deck` |
| `stack` zone, `public` | `Pile` |
| `set` or `slots` zone, visible to `me` | `Row` |
| `set` zone, `owner_only`, owned by `me` | `Hand` |
| Per-player `stack` or `set` zone, `shown to` | `Hand` |
| `count_only` zone | `Pile` showing the count |
| Per-player zones and variables | `PlayerArea` for each player |
| `int` variable | `Counter` |
| Any other variable | A `Text` in its `PlayerArea`, or in the `center` slot for a global variable |

The generated `Table` puts global zones in `center`, `PlayerArea(me)` in `bottom`, the other players in `top`, and `Log` in `right`.

Generated bindings, used for every action that the view does not bind:

- An action whose first parameter ranges over a displayed zone or cell gets `tap` on that parameter, and a prompt for the rest.
- An action without parameters gets a `button` with its label.
- Any other action gets a button that opens a prompt for all its arguments.

The checker uses the same analysis to warn when an action has no binding and no generated binding can reach it (`W0902`).

### 15.10 Views for screen sizes

A file can declare several named views.

```
view desktop:
  ...

view mobile extends desktop when width < 720:
  layout:
    ...
```

A view's `when` condition may read only `width`, `height`, and literals (`E0911`).

The client chooses a view in this order:

1. The view the player forced in the client settings, if any.
2. The first view in source order whose `when` condition holds for the current viewport.
3. The first view without a `when` condition.

The client evaluates the choice again when the viewport size changes, so turning a phone or resizing a window can switch views. A file with a single view uses it on every screen.

`extends PARENT` copies the parent's looks, gesture bindings, and prompts. The child must declare its own `layout` and may declare nothing else (`E0903`). The parent cannot itself use `extends` (`E0909`). If a parent binding names an instance, such as `dial`, and the child layout has no instance with that name, the binding is inactive in the child, and the checker warns (`W0904`).

## 16. Custom parts

A custom part is a TypeScript module that draws something the built-in parts cannot, such as a dial or an animated hourglass. Only views use custom parts. Rules never run creator code.

### 16.1 Declaration

```
part BidDial from "parts/bid-dial.ts":
  props:
    coins: int
    sealed: bool
  events:
    commit(amount: int)
  fallback: Counter(coins)
```

- `from` gives the module path inside the game package.
- `props` are the inputs. They are read-only inside the part.
- `events` are the outputs, with typed parameters.
- A custom part takes named props only, never a positional argument.
- A prop name cannot be a reserved keyword (`E0107`), because `fallback:` reads props as bare names.
- Every prop of a custom part is required in each call (`E0912`).
- `fallback` names a built-in part to use when the custom part cannot run ([section 16.7](#167-fallback)). Its arguments may read the props.

The Komaji declaration is the whole contract. What the module draws, and how, is up to the creator. The platform generates TypeScript types for the props, the events, and the host API from the declaration. [parts-api.d.ts](parts-api.d.ts) defines the host API.

Prop and event parameter types are the Komaji types. Pieces, cells, and players reach the part as references that carry an id or handle and the fields `me` can see.

### 16.2 Lifecycle

1. The client creates a sandboxed frame for each instance and loads the module.
2. The client calls `mount` on the module's default export with the root element, the first props, and the host object.
3. The client calls `update` with new props whenever a prop value changes. It batches changes once per animation frame.
4. The client calls `resize` when the space given to the part changes.
5. The client calls `unmount` when the instance leaves the layout, then destroys the frame.

### 16.3 Props

The client evaluates the prop expressions in the view against the projection of `me`. So props hold only information that `me` may see. Props are plain data, copied into the frame.

### 16.4 Events

The part calls `host.emit(name, args)`. The client finds the `on inst.event(...) -> action(...)` binding, builds the move, and sends it to the engine. `emit` returns a promise that resolves to `accepted` or `rejected`. The part cannot call actions any other way, and it cannot create moves that the engine has not checked.

### 16.5 Legal targets

The host gives the part the slice of the move tree that its bindings reach:

- `host.legalTargets(event, partial)` returns every legal value of the next event parameter, given the values in `partial`.
- `host.isLegal(event, args)` tests one complete set of arguments.
- `host.onLegalChange(callback)` reports when the move tree changes.

`BidDial` uses `legalTargets("commit", {})` to grey out the amounts above the player's coins.

The host can compute legal targets only for an event parameter that a binding passes unchanged as an action argument, as `n` in `on dial.commit(n) -> bid(n)`. For a parameter used inside a larger expression, such as `bid(n + 1)`, `legalTargets` returns `null`, and the part must test values with `isLegal`. The move tree belongs to `me`, and the option visibility rule ([section 14.6](#146-the-option-visibility-rule)) applies to it, so legal targets hold no hidden information.

### 16.6 Sandbox

- Each instance runs in an `<iframe sandbox="allow-scripts">` without `allow-same-origin`, or in a Worker that draws to an `OffscreenCanvas`.
- The content security policy blocks all network access: `default-src 'none'`. The host passes package assets to the part as blob URLs.
- The part has no access to cookies, storage, the parent page, other instances, or navigation.
- The host and the part talk only through structured-clone messages. [parts-api.d.ts](parts-api.d.ts) wraps them in the host API.
- The host watches each instance. An instance that does not answer the host's heartbeat within 2 seconds, or that exceeds its memory budget, is stopped and replaced by its fallback.

### 16.7 Fallback

The client shows the fallback part instead of the custom part when:

- the module fails to load, or throws in `mount`, `update`, or `resize`,
- the watchdog stops the instance,
- the player turned on "built-in parts only" in the client settings, for example for accessibility.

The fallback receives the props through the expressions in `fallback:`. Bindings on the instance's events stop working, and the actions they targeted become reachable through generated prompts ([section 15.9](#159-generated-ui)). Without `fallback:`, the client shows an empty box with the part label.

## 17. Static checks and error messages

The checker runs these checks before a game can be published. Errors block publishing. Warnings do not.

| Code | Check |
| --- | --- |
| `E0001` | A lexical error, such as a tab in indentation or an unclosed string. |
| `E0002` | A syntax error. |
| `E0003` | An IR document does not match the schema, or a recorded type differs from the computed one. |
| `E0004` | The header or the file structure is wrong: a missing or unknown header key, a bad value, no `flow` or two, or two `setup` blocks. |
| `E0101` | `rules` names something that only views can see, or a view calls `can_act`, which only rules can call. |
| `E0102` | A name is unknown. |
| `E0103` | A declaration shadows a built-in name. A per-player variable, zone, or option, a component field, or a cell field has the name of a built-in member of its owner, such as `seat`, `location`, or `top`. A custom part prop has a built-in name. |
| `W0106` | An identifier mixes scripts. |
| `E0104` | A bare enum member name is ambiguous, or an enum member has the name of a declaration in the `rules` namespace. |
| `E0105` | Two declarations in one namespace have the same name. |
| `E0107` | A reserved keyword is used as a name that expressions or statements refer to. |
| `E0108` | Two asks have the same full name. |
| `E0109` | A variable initializer reads a variable declared after it, directly or through a function. |
| `E0110` | A local name hides another local name, a `rules` declaration, or an enum member. |
| `E0201` | A type mismatch, including `.` on an optional value. |
| `E0202` | `.name` or `it` is used where no subject exists. |
| `E0203` | A `match` does not cover every member. |
| `E0204` | A literal is outside the range type it is stored into. |
| `E0206` | `as` is written outside the collection argument of a built-in with per-element arguments, outside the source of a `where`, and outside the start value of `reduce`, or on the filter of an action domain, or the start value of `reduce` has no `as`. |
| `E0207` | A value that must be constant reads state or calls a function: enum data, a field default, or an option default. |
| `E0208` | The target of `set` is not a place that can be set, such as an option, a face field, a local name, or a list element. |
| `E0209` | Two `match` cases name the same member. |
| `E0210` | A constant expression faults when the checker evaluates it, such as `1 // 0` in enum data. |
| `W0205` | A store into a range-typed place can clamp. |
| `E0301` | `current` is used where no player is current. |
| `E0302` | An action parameter has no finite domain. |
| `E0303` | A simultaneous action is in `allow` or `free`, or a turn action is in a `simultaneous` node. |
| `E0305` | `end turn` can run where no turn is running. |
| `E0306` | The trial of an action with `after` can ask, roll, take `random`, shuffle, draw from a stack with `refill`, or call `can_act`. |
| `E0307` | An action of a `simultaneous` node with `per` has no first parameter that accepts the elements of the `per` set. |
| `W0304` | A decision can have more move tree nodes than the move budget. |
| `E0402` | `setup` contains an `ask`, or can start a trigger that contains one. |
| `E0501` | A function or procedure calls itself, directly or indirectly, or the domains and `when` of an action reach `can_act` of that action. |
| `E0601` | An `ask` is inside an unnamed trigger, or directly in a `do` block outside every phase. |
| `W0602` | Triggers can raise each other in a cycle. |
| `W0701` | The flow can finish while no end clause holds. |
| `W0702` | An action is never allowed: no `turns` node allows it and no `simultaneous` node lists it. |
| `E0801` | An `owner_only` global zone holds a component without an `owner` field. |
| `E0802` | An action's or ask's options depend on information the deciding player cannot see. |
| `E0803` | A view calls a rules function that reads non-public state or calls `can_act`. |
| `E0805` | A global variable is declared `owner_only`. |
| `E0806` | A `shown to` set or a `lobby` condition reads something that the lobby does not fix or reads `owner` where it has no owner, or a `shown to` set is not a list of players. |
| `W0804` | Hidden information decides whether an `ask` happens, whether a turn ends for lack of a legal move or by `end turn`, whether a player is left out of a simultaneous node or an element is dropped from a sheet, whether a simultaneous submission becomes void, or any flow expression, such as `repeat until`, `skip when`, `end when`, `rounds N`, `actions: N`, or `turns from E`. Other players can see each of these. |
| `E0901` | A layout uses an unknown slot. |
| `W0902` | An action has no gesture binding and no generated binding can reach it. |
| `E0903` | A view with `extends` declares something other than `layout`. |
| `E0905` | A part call passes a prop that the part does not declare. |
| `E0906` | A layout gives children to a part that takes none. |
| `E0907` | A layout can show more than one `Prompt` or more than one `ActionBar` at once. The two branches of one `if` may each hold one. A layout `for each` may hold none. |
| `E0908` | Two instances in one layout share an `as` name, or `as` appears inside a layout `for each`. |
| `E0909` | A view extends a view that itself extends another. |
| `E0910` | A look template cannot draw its target, or one target has two looks. |
| `E0911` | A view `when` condition reads something other than `width`, `height`, and literals. |
| `E0912` | A part call leaves out a required prop. |
| `W0904` | An inherited binding names an instance the child layout does not have. |

The sample messages below come from broken variants of the examples. Line numbers refer to the variant. Each message names the problem, points at the source, and says how to fix it.

**A parameter without a finite domain:**

```
error[E0302]: action parameter `amount` has no finite domain
  --> sealed_bids.kmj:36:37
   |
36 |   simultaneous action bid(amount in int):
   |                                     ^^^ `int` is a type, not a collection
   |
   = note: the engine must list every legal move, so each parameter needs a finite collection
   = help: use a range, for example `amount in 0..current.coins`
```

**A type error with an optional value:**

```
error[E0201]: `.owner` cannot be read from `Stone?`
  --> honeycomb.kmj:27:52
   |
27 |   fn mine(p: Player) -> list of Cell = board where .top.owner == p
   |                                                    ^^^^ `.top` is `Stone?` because a cell can be empty
   |
   = help: write `.top?.owner`, which is `none` for an empty cell
```

**An action that no flow allows** (a variant that adds `action rest():` before `def resolve`):

```
warning[W0702]: action `rest` is never allowed
  --> harvest_hall.kmj:69:10
   |
69 |   action rest():
   |          ^^^^ no `turns` node allows `rest`
   |
   = note: the only `turns` node is at line 45, and it says `allow: place`
   = help: add `rest` to that `allow` line, or delete the action
```

**Options that leak hidden information** (a variant that adds `action peek` before `action swap`):

```
error[E0802]: the options of `peek` depend on cards that `current` cannot see
  --> gem_market.kmj:85:46
   |
85 |   action peek(p in others(current) where any(p.hand, .effect == thief)):
   |                                              ^^^^^^ `p.hand` is `owner_only` and `p` is not `current`
   |
   = note: highlighting `peek` would tell `current` which players hold a Thief
   = help: let any opponent be chosen, then test the hand inside `do`
```

**A back look that reads a face field:**

```
error[E0201]: field `value` is hidden when the card is face down
  --> lead_and_follow.kmj:96:37
   |
96 |   look Card back as CardBack(title: .value)
   |                                     ^^^^^^ only public fields can appear in a `back` look
   |
   = help: declare `public value: 1..10` if every player may see it, or remove it from the back
```

**A rules reference to the view:**

```
error[E0101]: `me` is not available in rules
  --> honeycomb.kmj:22:48
   |
22 |   action claim(c in board where .top?.owner != me):
   |                                                ^^ `me` exists only in views
   |
   = help: rules speak about `current`, the player who is acting
```

## 18. Limits

| Limit | Default | Header key | When exceeded |
| --- | --- | --- | --- |
| Steps per resolution | 100,000 | `max_steps` | Rule fault. |
| Moves per match | 5,000 | `max_moves` | The match ends in a draw with the reason "move limit", at once, even while a resolution waits at an ask. Simultaneous replacements do not count. |
| Pieces per match | 10,000 created | none | Rule fault. Removed pieces still count. |
| Move budget: move tree nodes per decision | 50,000 | none | The engine builds and sends the tree in pages. The checker warns (`W0304`) when a decision can exceed it. |
| Continuation depth | Set by the source nesting | none | Cannot be exceeded. |
| Custom part heartbeat | 2 seconds | none | The instance is replaced by its fallback. |
| Custom look instances per view | 64 | none | Further pieces use the look's fallback. |

## 19. Reference examples

The first six examples in [examples/](../../examples/) were written before this specification and drove its design. The other ten are stress games that tested draft 0.3 against games it was not written for, with a gap report each in [docs/research/gaps/](../../docs/research/gaps/). Each line says which features the example tests.

| File | Game | Features |
| --- | --- | --- |
| [tic_tac_toe.kmj](../../examples/tic_tac_toe.kmj) | Tic-tac-toe | The smallest game. `grid`, `lines`, implicit subject, `end when` with `winner` and `draw`, a view without a layout. |
| [gem_market.kmj](../../examples/gem_market.kmj) | Gem Market | An `option` for the winning score, `owner_only` hands, `slots` market, `refill from`, `ask` in the middle of an effect, asks to another player, a named trigger with an `ask`, `subsets` with `select`, `drag`, `prompt for`, full desktop layout. |
| [harvest_hall.kmj](../../examples/harvest_hall.kmj) | Harvest Hall | Worker placement. `rounds` and `phase`, `turns ... until ... skip when`, `graph` zone, `map` variables, enums with data, `roll`, asks from a flow `do` block, `rank by` with a tie-break. |
| [lead_and_follow.kmj](../../examples/lead_and_follow.kmj) | Lead and Follow | Trick taking. Must-follow in a `where` domain, `turns from leader ... once`, the trick winner leads the next trick, `count_only` zones, dealing with `draw`. |
| [sealed_bids.kmj](../../examples/sealed_bids.kmj) | Sealed Bids | `simultaneous action`, resolution after the reveal, `timeout`, two custom parts (`BidDial` with events and `legalTargets`, `Hourglass` without events), `fallback`, `view desktop` and `view mobile extends desktop`. The checker gives one expected `W0205` at `set buyer.coins -= top`: it cannot prove that a bid never exceeds the buyer's coins, and a clamp there would do nothing. |
| [honeycomb.kmj](../../examples/honeycomb.kmj) | Honeycomb | `hex` zone, cell fields, `random` in setup, `groups` for connected regions, `actions:` with an expression, `look Cell of`, a view calling a public `fn`. |
| [hanabi.kmj](../../examples/hanabi.kmj) | Hanabi | Cooperative play with hidden own hands. Hands `shown to others(owner)`, a `graph` zone over an enum with one pile per color, `public var` component fields of optional types, `look Card back` drawing the clues, `on leave` and `on turn_end` for the last round, `winner []` for a shared loss, `score` as the outcome. |
| [love_letter.kmj](../../examples/love_letter.kmj) | Love Letter | Rounds of elimination. `repeat until` around `phase` blocks, `turns ... until ... skip when`, enums with data, `match` with `pass`, `ask` for a player and for an enum member with `where`, `reveal ... to` one player, `max_of` and `sum` for the round winner. |
| [mahjong_calls.kmj](../../examples/mahjong_calls.kmj) | Mahjong Calls | Claims on a discard. `ask each ... pick up to 1` as one call window for three players, `max_by` over call priority, an `ask` that picks from a list of lists of tiles, `turn active` inside `repeat until`, `subsets` with a size range, `reduce` for the winning hand test, a `bool` option, `Row` with `group_by`. |
| [holdem.kmj](../../examples/holdem.kmj) | Texas Hold'em | Betting rounds and side pots. `strict` range variables, a `hidden` variable, an action domain with a computed range, a `fn` body with `let` lines, `sort_by` with several keys, `values`, `distinct`, `concat`, `max_of` over `subsets`, `max_of` with `default:`, enum data indexed by number, `end after`, `rank by` with tie-breaks. |
| [codenames.kmj](../../examples/codenames.kmj) | Codenames | Teams with hidden roles. `per player` options, `lobby` conditions, a `grid` zone `shown to players where`, `random` picks in setup, `map` variables keyed by an enum, `turn` with a computed player in each phase, `end turn` from an action, a `look ... back` that reads a public field. |
| [diplomacy_orders.kmj](../../examples/diplomacy_orders.kmj) | Diplomacy (orders) | Simultaneous orders. `simultaneous ... per` for one order per unit, `simultaneous ... for players where`, a `graph` zone with named edge sets, `adjacent` with an edge set, `distance`, `cell var`, `?.` on a position, `remove`, `subsets` with bounds in an action domain, `rank by` for a draw, two `drag` bindings from one piece. |
| [catan.kmj](../../examples/catan.kmj) | Catan | A `hex` zone with `corners of` and `sides of` and their cell fields, `Corner of` and `Side of` types, `longest_trail`, `roll 2d6`, `ask each` with a count for the discard on a seven, `bags` for trade offers, `is` on a component type, `match` with `else`, `turns ... counterclockwise once` for the snake draft, several `tap` bindings on one corner, `Die()`. |
| [chess.kmj](../../examples/chess.kmj) | Chess | `Cell of board` parameters, `between` for sliding pieces, `after` for legality on the state after the move, `can_act` for stalemate, an action with a promotion parameter, a list of positions compared with `==`, an `ask` to the other player for a draw offer, `on action_done`, `max_moves`, `Grid` with `flip`. |
| [go.kmj](../../examples/go.kmj) | Go | `groups` and `group_of` for chains, `neighbors` for liberties, `after` for suicide and superko, a list of positions compared with `==`, `?.` on the top piece of a cell, options for the scoring rule, komi, and handicap, two phases with `turns ... until`, two `tap` bindings on one cell, `rank by` with a score. |
| [pandemic_lite.kmj](../../examples/pandemic_lite.kmj) | Pandemic (simplified) | Cooperative play. A `graph` zone of two component types, `refill from`, `set of` variables with `+=` and `in`, `actions: 4` with a `free:` action, `ask each ... pick up to 1` as an event window, `pick order` for the forecast, chained `on enter` triggers for outbreaks, `on select ... confirm`, `Track`, `winner []`. |
