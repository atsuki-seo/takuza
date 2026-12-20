# Komaji checker

Draft 0.3. Status: proposal. This document defines how the Komaji checker verifies a game before it is published. [SPEC.md](SPEC.md) decides what a valid game is and which checks exist ([SPEC.md section 17](SPEC.md#17-static-checks-and-error-messages)). This document decides the order of the checks, the data that each stage keeps, and the algorithm of each check. Where this document and SPEC.md disagree, SPEC.md decides.

Where SPEC.md is silent, this document takes the stricter reading and marks the rule as provisional. A later decision can then accept more programs without breaking a published game. [Section 13](#13-questions-for-spec) lists the questions that this document asked SPEC.md and the answers. SPEC.md has answered all of them, so no rule in this draft is provisional.

Pseudocode is written in Rust. Type names in pseudocode, such as `Ty` and `Label`, are defined in [section 1.3](#13-core-data).

## Contents

1. [Pipeline](#1-pipeline)
2. [Name resolution](#2-name-resolution)
3. [Lowering to IR](#3-lowering-to-ir)
4. [Typing rules](#4-typing-rules)
5. [Call graph and termination](#5-call-graph-and-termination)
6. [Event graph and trigger cycles](#6-event-graph-and-trigger-cycles)
7. [Context analysis](#7-context-analysis)
8. [Intervals and size bounds](#8-intervals-and-size-bounds)
9. [Information flow](#9-information-flow)
10. [View checks](#10-view-checks)
11. [Reachability](#11-reachability)
12. [Error codes](#12-error-codes)
13. [Questions for SPEC](#13-questions-for-spec)

## 1. Pipeline

### 1.1 Stages

The checker runs these stages in order. Each stage reads the output of the stages before it.

| Stage | Input | Output | Codes |
| --- | --- | --- | --- |
| 1. Lexing | Source text | Tokens with spans | `E0001` |
| 2. Parsing | Tokens | AST | `E0002`, `E0004`, `E0107` |
| 3. Name resolution | AST | Scoped AST: every name bound to a declaration, a binder, or a built-in | `E0101`, `E0102`, `E0103`, `E0104`, `E0105`, `W0106`, `E0107`, `E0108`, `E0110`, `E0601` |
| 4. Lowering | Scoped AST | Untyped IR | `E0202`, `E0206` |
| 5. Elaboration | Untyped IR, or IR from a tool | Typed IR of `rules` | `E0003`, `E0004`, `E0201`, `E0203`, `E0204`, `E0207`, `E0208`, `E0209`, `E0302`, `E0303`, `E0801`, `E0805` |
| 6. Call graph | Typed IR | Call graph, read sets | `E0501`, `E0109`, `E0806` |
| 7. Event graph | Typed IR, call graph | Raise set per body, trigger graph | `W0602` |
| 8. Context analysis | Typed IR, call graph, event graph | Context set per body | `E0301`, `E0305`, `E0306`, `E0402` |
| 9. Intervals and sizes | Typed IR, context sets | Interval per integer expression, bound per collection and per decision | `W0205`, `W0304` |
| 10. Information flow | Typed IR, context sets | Label per read, `public_options` on each `Ask` | `E0802`, `E0803`, `W0804` |
| 11. View checks | Typed IR of `rules`, untyped IR of views | Typed IR of views, display table per view | `E0201`, `E0901`, `E0903`, `E0905`, `E0906`, `E0907`, `E0908`, `E0909`, `E0910`, `E0911`, `E0912`, `W0904` |
| 12. Reachability | All of the above | Nothing | `W0701`, `W0702`, `W0902` |

Stages 3 and 4 process views as well as rules. Stage 5 elaborates only `rules`. Views are elaborated in stage 11, because a view types a value as optional when it might be hidden from `me` ([SPEC.md section 15.2](SPEC.md#152-view-scope)), and that rule needs the origin analysis of stage 10.

A tool that writes IR directly skips stages 1 to 4 ([ir-schema.md section 4](ir-schema.md#4-name-resolution)). Stage 5 then runs in check mode ([section 4.3](#43-bidirectional-checking-and-coercions)).

### 1.2 Failure policy

- An error in stage 1 or stage 2 stops the check. The checker has no tree to analyze.
- Stages 3, 4, and 5 report every error they find. A node with an error gets the type `Ty::Error`, which is compatible with every type. So one mistake gives one message.
- Stages 6 to 12 run only when stages 3, 4, and 5 found no error. Their analyses assume a well-typed IR.
- A warning never stops a stage.
- The checker sorts its diagnostics by file position before it prints them.

### 1.3 Core data

These types carry the results of the stages. Each later section uses them.

```rust
// Stage 5. A type of the typed IR (ir-schema.md section 3).
enum Ty {
    Bool, Int, Range(i32, i32), Strict(i32, i32), Enum(EnumId), Piece(CompSet), Player,
    Cell(Option<ZoneId>), Corner(ZoneId), Side(ZoneId), Zone(Option<ZoneId>),
    List(Box<Ty>), Set(Box<Ty>), Map(Box<Ty>, Box<Ty>), Opt(Box<Ty>),
    Position, Str, Text, Color, Timer, Phase, Action,
    Error,
}
// Ty::opt(t) never nests: Ty::opt(Ty::Opt(u)) is Ty::Opt(u).
// Strict(a, b) is `strict a..b`. Section 4 treats it as Range(a, b), except at a range entry (section 4.9).

// Stage 8. The kinds of context a body can run in.
enum CtxKind { Setup, Init, FlowDo, FlowExpr, Turn, Simul, End, View }
type Ctx = BitSet<CtxKind>;

// Stage 9. An integer interval and a collection size bound.
struct Iv { lo: i64, hi: i64 }       // within i32, see section 8.1
enum Bound { Finite(u64), Unbounded }

// Stage 10. Who may know a value, and where a piece can be.
enum Label { Public, Owner(Term), Group(SeatSet), Secret }
struct SeatSet { set: CanonExpr, owner: Option<Term> }      // the set S of a `shown to S` declaration, owner bound to a term
enum Term { Current, Binder(BinderId), Seat(i32), LeftOf(Box<Term>),
            RightOf(Box<Term>), FieldOf(Box<Term>, FieldId), State(CanonExpr) }
struct ZoneInst { zone: ZoneId, owner: Option<Term> }   // owner for per-player zones
enum Origin { Zones(Vec<ZoneInst>), Unknown }
```

### 1.4 Diagnostics

Every diagnostic has the shape of the samples in [SPEC.md section 17](SPEC.md#17-static-checks-and-error-messages).

```rust
struct Diagnostic {
    code: Code,               // E0201, W0804, ...
    message: String,          // one line, names the problem
    primary: (Span, String),  // where, and a short label
    related: Vec<(Span, String)>,
    notes: Vec<String>,       // why the rule exists, or the path that led here
    help: Option<String>,     // how to fix it
}
```

A diagnostic that follows a chain, such as a procedure called from `setup`, lists the chain in `notes`, one link per note, outermost first.

## 2. Name resolution

### 2.1 Namespaces

Each name is declared in exactly one namespace. A lookup searches only the namespaces that its position allows.

| Namespace | Holds | Declared by | Duplicate |
| --- | --- | --- | --- |
| Rules | Enums, components, global zones, global variables, options, phases, actions, functions, procedures, named triggers | Items directly in `rules`, `phase` nodes, `as NAME` on a trigger | `E0105` |
| Player | Per-player zones, variables, and options, and the built-in player members `seat`, `color`, `name`, `submitted`, `connected` | Items in `per player:` | `E0105` |
| Enum `E` | The members of `E` and the data fields of `E` | The enum declaration | `E0105` |
| Component `C` | The fields of `C` and the built-in members `location`, `position` | The component declaration | `E0105` |
| Cell of zone `Z` | The cell fields of `Z` and the built-in cell members ([SPEC.md section 4.5](SPEC.md#45-cells)) | `cell` lines in the zone block | `E0105` |
| Corners of `Z`, sides of `Z` | The cell fields of the corners or the sides of a hex zone, and the built-in cell members | `cell` lines in the `corners` or `sides` block | `E0105` |
| Edge sets of `Z` | The edge set names of a graph zone | `in E` on `edge` lines. One name may appear on many lines. | None |
| Asks of owner `O` | The ask names inside `O` | `let NAME = ask ...` | `E0108` |
| Locals | Parameters, `let`, `for each`, ask, roll, and random names, pattern binders, `as` names, gesture names | The enclosing block or expression | `E0110` |
| View | Custom parts and view names | `part` and `view` declarations | `E0105` |
| Layout of a view | Instance names | `as NAME` on a layout node | `E0908` |
| Part `P` | The props and events of `P` | The part declaration, or [builtin-parts.md](builtin-parts.md) | `E0105` |
| Built-in | Built-in names, functions, types, parts, and look templates ([section 2.5](#25-built-in-names-e0103)) | The language | None |

Phase names are in the rules namespace ([SPEC.md section 5](SPEC.md#5-rules-declarations)). So a phase name that appears twice in the flow is `E0105`, and so is a phase that has the name of an action.

### 2.2 Collection

The checker collects declarations in two passes, so that the order of declarations does not matter.

1. Walk every item of `rules`, every `per player` block, every phase node, every named trigger, every `part`, and every `view`. Enter each name in its namespace. Report `E0105` for a second declaration of a name, with the first declaration as a related span.
2. Resolve the references inside each declaration ([section 2.3](#23-lookup-of-a-bare-name) and [section 2.4](#24-members-after-a-dot)).

Variable initializers are the exception to order independence. An initializer may read only variables declared above it ([SPEC.md section 5.4](SPEC.md#54-variables)). Stage 6 checks that rule (`E0109`), because a function called by the initializer may read a variable too.

### 2.3 Lookup of a bare name

A bare name in an expression resolves in this order. The first match wins.

1. The local scopes, innermost first.
2. The rules namespace. A phase, an action, or a named trigger is not a value, so such a match in an expression is `E0201`. The first argument of `can_act` is the exception: it names an action ([section 4.6](#46-built-in-functions)).
3. The built-in names that the position allows. In `rules`, a view-only name (`me`, `timer`, `width`, `height`) is `E0101`. In a view, a call of the rules-only function `can_act` is `E0101`. `owner` is a built-in name only in a `shown to` set and in a `lobby` condition ([SPEC.md section 6.4](SPEC.md#64-built-in-names)). Elsewhere a bare `owner` goes on to the next steps.
4. The enum members. A name that exactly one enum declares becomes an `EnumRef`. A name that two or more enums declare is `E0104`.
5. In `rules`, a name declared only in a view, such as a part or an instance name, is `E0101`.
6. Anything else is `E0102`. The help names the closest declared name, by edit distance, when one is within distance 2.

`E0103`, `E0104`, and `E0110` make every match unique in a valid program, so the order matters only for the message that the checker gives.

A name in a type position resolves to a built-in type (`bool`, `int`, `Player`, `Cell`, `Corner`, `Side`, and in views `text` and `color`), an enum, or a component. Any other name is `E0102`. In the types `Cell of Z`, `Corner of Z`, and `Side of Z`, `Z` resolves to a global zone or a per-player zone, and any other name is `E0102`.

The second argument of `adjacent(c, E)` names an edge set of the zone of `c`, not a value. Any other name is `E0102`.

A name in call position `f(args)` resolves to a function, a procedure, or a built-in function. In statement position, the callee must be a procedure. In expression position, it must be a function or a built-in function. Any other combination is `E0201`.

A name in a domain or collection position that resolves to a type is a type, not a value. An enum type is the list of its members (`EnumAll`). `int`, `bool`, and other types are `E0302` in an action domain and `E0201` elsewhere.

### 2.4 Members after a dot

The name after `.` or `?.` is resolved in stage 5, because it depends on the type of the object ([section 4.5](#45-member-access)). Stage 3 only records it. `Building.cottage`, where the object is an enum name, is resolved in stage 3 as the member `cottage` of `Building`. `E0102` reports a member that `Building` does not declare.

### 2.5 Built-in names (E0103)

These names are built in. A declaration with one of these names, in a namespace where the name can be read, is `E0103`.

| Kind | Names | Reserved in |
| --- | --- | --- |
| Values | `players`, `player_count`, `current`, `turn_number`, `round_number`, `flow_done`, `it`, `me`, `timer`, `width`, `height`, `owner` | The rules namespace, enum members, locals, the view namespace, and custom part props |
| Functions | `count`, `any`, `all`, `sum`, `max_of`, `min_of`, `max_by`, `min_by`, `first`, `last`, `sort_by`, `values`, `distinct`, `concat`, `reduce`, `subsets`, `bags`, `min`, `max`, `abs`, `can_act`, `others`, `left_of`, `right_of`, `adjacent`, `corners`, `sides`, `lines`, `groups`, `connected`, `group_of`, `neighbors`, `between`, `distance`, `longest_trail`, `bottom` | The same |
| Types | `bool`, `int`, `Player`, `Cell`, `Corner`, `Side`, `text`, `color` | The same |
| Parts and templates | Every name in [builtin-parts.md section 8](builtin-parts.md#8-summary), plus `Table`, `Column`, `Stack`, `Free`, `CardFace`, `CardBack`, `Tile` | The view namespace |

`can_act` is a rules-only function. It runs the legal move search on the full state, which a view does not have. So a view that calls it is `E0101` ([section 2.3](#23-lookup-of-a-bare-name)), and a rules function that calls it cannot be called from a view ([section 9.10](#910-functions-called-from-views-e0803)). The name stays reserved in the view namespace.

A custom part prop is read as a bare name in `fallback:`, so a prop with one of these names is `E0103` ([SPEC.md section 3.5](SPEC.md#35-keywords)). The props of built-in parts, the events of every part, and the fields of components, cells, and enums are never read as bare names, so this table does not restrict them. A part or template name is a layout name only, so a component may share it. `lead_and_follow.kmj` declares `component Card`, and `Card` is also a built-in part.

A member name has its own rule. These declarations are `E0103` when they take the name of a built-in member of their owner, because each would shadow that member ([SPEC.md section 17](SPEC.md#17-static-checks-and-error-messages)).

| Declaration | Built-in members of the owner |
| --- | --- |
| A per-player variable, zone, or option | The player members `seat`, `color`, `name`, `submitted`, and `connected` |
| A component field | The piece members `location` and `position` |
| A cell field, also of corners and sides | The cell members of [SPEC.md section 4.5](SPEC.md#45-cells): `pieces`, `count`, `empty`, `top`, `x`, `y`, `q`, `r`, `node`, and `location` |

No other declaration is `E0103` for a member name. An enum data field, a custom part event, and a built-in part prop may use any of these names.

### 2.6 Keywords (E0107)

The lexer produces every word as a word token ([SPEC.md section 3.5](SPEC.md#35-keywords)). The parser decides from the position whether a word is a keyword.

- SPEC.md reserves 28 keywords, `until` among them.
- At a `name` position of [grammar.ebnf](grammar.ebnf), a reserved keyword is `E0107`. The parser then treats the word as a name and continues, so later errors are still found. Examples: `let set = 3`, `var reveal: int = 0`, `action draw():`, `var until: int = 0`.
- At an `any_name` position, every word is a name. Examples: `phase reveal:`, `rank: 1..10`, `.set`.
- A contextual keyword at a `name` position is a name. The parser tries the keyword reading only where the grammar quotes the keyword.
- `pass` alone on a statement line is the empty statement (`pass_stmt`). `pass(...)` on a statement line is a call, so a procedure or action may be named `pass` ([SPEC.md section 3.5](SPEC.md#35-keywords)).
- The grammar accepts every word as a custom part prop (`prop_sig`). But `fallback:` reads props as bare names, so stage 3 reports a prop named with a reserved keyword as `E0107` ([SPEC.md section 3.5](SPEC.md#35-keywords)). The props of built-in parts have no such limit.
- An instance name after `as` in a layout is an `instance_name`. It accepts neither a reserved keyword nor the gesture words `tap`, `drag`, `select`, and `button`, because `on tap.x()` would read two ways ([SPEC.md section 3.5](SPEC.md#35-keywords)). A reserved keyword there is `E0107`, as at a `name` position. A gesture word there is `E0002`, and the help says that `tap`, `drag`, `select`, and `button` cannot name an instance.

### 2.7 Enum members (E0104)

- A bare member name resolves when exactly one enum declares it ([SPEC.md section 4.2](SPEC.md#42-enums)). When two or more enums declare it, each bare use is `E0104`. The help suggests each qualified form, such as `Space.market`.
- A member whose name equals a name in the rules namespace is `E0104` at the member declaration, because [SPEC.md section 5](SPEC.md#5-rules-declarations) states the rule on the member name. So a bare use never has two readings.
- A `match` case names members of the subject's enum. The checker resolves case names in that enum only, so they are never ambiguous. A case name that is not a member of that enum is `E0102`.
- An `EnumRef` in an event pattern follows the same rule as a bare name.

### 2.8 Local scopes (E0110)

Each of these opens a scope. A name is visible from its binder to the end of the scope.

| Construct | Binds | Scope |
| --- | --- | --- |
| Action | Each parameter | The later parameters, `when`, `after`, and `do`. Inside its own domain, the parameter names the candidate element ([section 3.2](#32-where-and-parameter-names)). |
| `fn`, `def` | Each parameter | The body |
| `let`, ask, roll, random | The name | The statements after it in the same block, and their nested blocks. In a `fn` body, the later `let` lines and the result expression. |
| `for each x in S` | `x` | The loop body. `S` is outside the scope. |
| `ask each P in S` | `P` | The `where` of `S`, the count, and the option set. The statements after the ask are outside the scope. |
| Trigger | Pattern binders | `when` and the body |
| `S as x` | `x` | The per-element arguments of the built-in ([section 3.1](#31-implicit-subject)) |
| Gesture | Gesture names | The action call of the binding |
| Layout `for each` | The name | The children |
| Look | The subject | The props |

A local name may not equal another local in an enclosing scope, a name in the rules namespace, or an enum member ([SPEC.md section 6.3](SPEC.md#63-implicit-subject)). Such a name is `E0110`. A local with a built-in name is `E0103`. Two `let` statements with one name in one block are `E0110` too, because the second would hide the first.

### 2.9 Asks (E0108, E0601)

The owner of an ask is the innermost enclosing action, procedure, or named trigger. For an ask written directly in a flow `do` block, the owner is the innermost enclosing phase ([SPEC.md section 7.1](SPEC.md#71-ask)). The full name is `OWNER.NAME`, and the IR id is `ask:OWNER.NAME`.

- An ask with no owner is `E0601`. That is an ask directly in the body of an unnamed trigger, or directly in a flow `do` block outside every phase. An ask in a procedure has the procedure as owner, wherever the procedure is called from.
- Two asks with one full name are `E0108`. That happens when two branches of one action bind asks with one name, or when two `do` blocks of one phase do. The help suggests distinct names, because a view refers to each ask by its full name.
- `prompt for O.N` in a view resolves `O.N` against the full names. An unknown name is `E0102`.

### 2.10 Event patterns

A trigger's event name must be one of the events in [SPEC.md section 10.1](SPEC.md#101-events) (`E0102`). The number of patterns must equal the number of event parameters (`E0201`). Each pattern resolves by the first rule that matches.

| Pattern | Rule | IR |
| --- | --- | --- |
| `_` | Always | `PAny` |
| `p.Z` | `Z` is a per-player zone. `p` must be a new name. | `PPlayerZone` with a new binder `p` |
| `Z` | `Z` is a global zone | `PZone` |
| `N` | `N` is a phase, an action, or an enum member | `PValue` with a `PhaseRef`, an `ActionRef`, or an `EnumRef` |
| `3` | An integer literal ([SPEC.md section 10.2](SPEC.md#102-patterns)) | `PValue` with an `IntLit` |
| `x` | Any other name | `PBind` with a new binder `x` |

The parameter type decides which kinds fit ([ir-schema.md section 9](ir-schema.md#9-triggers-and-event-patterns)). A `zone` parameter accepts `PZone` and `PPlayerZone`. A `name` parameter of `phase_start` or `phase_end` accepts a phase. The `name` parameter of `action_done` accepts an action. The `n` parameter of `round_start` and `round_end` and the `total` parameter of `rolled` accept an integer literal. No event has an enum parameter, so an enum member pattern fits no parameter. A pattern of a kind that the parameter does not accept is `E0201`. The piece binder of `enter` or `leave` has the piece type of the components that the pattern's zone can hold ([ir-schema.md section 9](ir-schema.md#9-triggers-and-event-patterns)).

A pattern is an `any_name` in [grammar.ebnf](grammar.ebnf), so `on phase_start(reveal)` names the `reveal` phase. A new binder whose name is a reserved keyword is `E0107`, because no expression could refer to it.

### 2.11 Mixed scripts (W0106)

The checker warns when one identifier mixes scripts ([SPEC.md section 3.4](SPEC.md#34-identifiers)). The test is the "Highly Restrictive" level of Unicode Technical Standard 39.

1. For each character, take its Script_Extensions set. Skip a character whose set is `Common` or `Inherited`.
2. Augment each set as UTS 39 does. A set with `Hani` also gets `Hanb`, `Jpan`, and `Kore`. A set with `Hira` or `Kana` also gets `Jpan`. A set with `Hang` also gets `Kore`. A set with `Bopo` also gets `Hanb`.
3. Intersect the sets of all characters. If the result is not empty, the identifier has one script, which is allowed.
4. Otherwise, skip the `Latn` characters and intersect again. If the result holds `Jpan`, `Kore`, or `Hanb`, the identifier is Latin with one East Asian writing system, which is allowed.
5. Otherwise, warn.

So `得点`, `とく点`, and `hp値` pass, and `pаss` with a Cyrillic `а` warns. The checker compares identifiers after NFC normalization ([SPEC.md section 3.4](SPEC.md#34-identifiers)).

## 3. Lowering to IR

Lowering turns the scoped AST into untyped IR. It removes every construct that the IR does not have ([ir-schema.md section 4](ir-schema.md#4-name-resolution)). It needs names, not types. The rewrites that need types, such as `Elements`, run in stage 5 ([section 3.4](#34-rewrites-left-to-elaboration)).

### 3.1 Implicit subject

Lowering keeps a subject in the environment. The subject is a binder or nothing.

```rust
struct Env { locals: Scopes, subject: Option<BinderId> }
```

These positions evaluate an expression once per element ([SPEC.md section 6.3](SPEC.md#63-implicit-subject)). Lowering turns each of them into a `Lambda` with a fresh binder.

| Position | Collection | Lambda |
| --- | --- | --- |
| `count`, `any` with 2 arguments | Argument 1 | Argument 2 |
| `all`, `sum`, `max_of`, `min_of`, `values`, `longest_trail` | Argument 1 | Argument 2 |
| `max_by`, `min_by`, `sort_by` | Argument 1 | Arguments 2 and later, all over one binder |
| `reduce` | Argument 1 | Argument 3, with an `acc` binder named by the `as` of argument 2 |
| `S where P`, `S as x where P` | `S` | `P` |
| `rank by K1, K2` | `players` | Each key |
| `skip when P` | The player | `P` |
| `simultaneous ... per E` | The participant | `E` |
| A look | The piece or cell | All props, as the look's `subject` binder |

The rule for a built-in call with a lambda position:

1. Lower the collection argument in the current environment.
2. Make a binder `b`. If the collection argument has `as x`, name `b` `x`, bind `x` in a new scope, and keep the current subject. Otherwise leave `b` without a name and set the subject to `b`.
3. Lower each lambda argument in that environment, and wrap it in `Lambda(b, body)`.
4. For `reduce`, lower argument 2 in the current environment before step 2. Its `as a` names a second binder `acc`, which is bound to `a` in the scope of argument 3 only. The lambda of argument 3 is `Lambda(b, acc, body)`. A start value without `as` is `E0206`. A nested `reduce` names its own accumulator, and `E0110` keeps the two names apart.
5. Lower the named argument `default:` of `max_of` and `min_of` in the current environment, as `BCall.default`, because a named argument is evaluated once, in the enclosing scope ([SPEC.md section 6.3](SPEC.md#63-implicit-subject), rule 6).

In a lambda body, `.m` becomes an access on `Local(subject)`, and `it` becomes `Local(subject)`. Where the subject is nothing, `.m` and `it` are `E0202`. The access node kind (`Field`, `Member`, `PlayerZone`, `PlayerVar`) is chosen in stage 5.

`S as x where P` follows the same rule, with `S` as the collection and `P` as the lambda. `as` on any other argument, other than the start value of `reduce`, is `E0206`. That covers an argument of a function, a procedure, or a part, an argument after the first, and the first argument of a built-in without a lambda position, such as `first(S as x)`.

### 3.2 Where and parameter names

`S where P` becomes `Filter(S, Lambda(b, P))`, with the subject set to `b` in `P`. `S as x where P` becomes the same node with `b` named `x`, and the subject in `P` stays the one outside the filter ([section 3.1](#31-implicit-subject)).

An action parameter `x in D` gives `x` a meaning inside `D` ([SPEC.md section 9](SPEC.md#9-actions)). When `D` is a `Filter`, possibly inside parentheses, lowering names the filter's binder `x`. So `o in current.hand where o.effect != trade` and `o in current.hand where .effect != trade` give the same IR. When `D` is not a `Filter`, a use of `x` inside `D` is `E0102`, because the parameter is not yet bound. A filter of `D` written with `as` is `E0206`, because its binder already has the name `x`.

`ask each P in S` follows the same rule, with `P` as the parameter and `S` as its domain. Lowering makes an `Ask` whose `each` holds the binder `P` and the players `S`, and whose `player` is `Local(P)` ([ir-schema.md section 7.2](ir-schema.md#72-ask)).

### 3.3 Names, defaults, and ids

- An enum name in expression position becomes `EnumAll`. A member becomes `EnumRef`.
- A reference to a local becomes `Local(binder id)`. A reference to a declaration holds its id.
- Constant defaults become explicit ([ir-schema.md section 4](ir-schema.md#4-name-resolution)): `"dir": "clockwise"`, a `for` of `players` on `Simultaneous`, and a count of 1 on `Put` and `Roll`.
- A pick count that is the bare name `order` becomes the count mode `order` ([SPEC.md section 7.1](SPEC.md#71-ask)). Lowering resolves no name for it.
- Each `Ask` gets the id `ask:OWNER.NAME` ([section 2.9](#29-asks-e0108-e0601)). Declarations get the ids of [ir-schema.md section 2.2](ir-schema.md#22-ids).
- `pass` lowers to nothing. A block of `pass` lines becomes a `Block` with no statements.
- A layout name with children stays unresolved. Stage 11 decides whether it is a `Slot` or a `PartNode` ([section 10.2](#102-layout-structure-e0901-e0906-e0907-e0908)).

### 3.4 Rewrites left to elaboration

Stage 5 makes these rewrites, because each one depends on a type.

| Rewrite | Needs |
| --- | --- |
| `Elements` around a zone or cell in a collection position | Whether the expected type is a collection |
| `ToSet` around a list where a set is expected | The expected type |
| `MapFill` around a map initializer | The declared type |
| `PlayerZone`, `PlayerVar`, `PlayerOption`, `Field`, `Member` for `.m` | The type of the object |
| `Index.mode` | The type of the object |
| Narrowed `t` on `Local` | The narrowing facts of [section 4.7](#47-narrowing) |
| `Interp.mode` in views | The prop type |

## 4. Typing rules

### 4.1 Well-formed types

A type written in the source is checked when it is declared. A violation is `E0201`.

- In a range `a..b` or `strict a..b`, `a <= b`.
- A type `N of Z` has `N` equal to `Cell`, and `Z` is a spatial zone ([SPEC.md section 4.5](SPEC.md#45-cells)). It is the type `Cell(Some(Z))`. A plain `Cell` is `Cell(None)`. `Corner of Z` and `Side of Z` need a hex zone that declares corners or sides, and are `Corner(Z)` and `Side(Z)`.
- A map key is `bool`, an enum, a range, or `Player` ([SPEC.md section 4.7](SPEC.md#47-collections)).
- An option has type `bool`, an enum, or a range ([SPEC.md section 5.8](SPEC.md#58-options)).
- `text` and `color` appear only in part props and event parameters. Rules state never holds a string ([SPEC.md section 3.6](SPEC.md#36-literals)).
- An enum data field has type `int`, `bool`, a range, or an enum, because it holds constant data.

### 4.2 Subtyping and join

`a <: b` holds in these cases ([SPEC.md section 4.9](SPEC.md#49-subtyping-and-conversions)).

| `a` | `b` | Condition |
| --- | --- | --- |
| `T` | `T` | Always |
| `Range(x, y)` | `Int` | Always |
| `Range(x, y)` | `Range(u, v)` | `u <= x` and `y <= v` |
| `T` | `Opt(U)` | `T <: U`, or `T` is `Opt(T')` with `T' <: U` |
| `Piece(A)` | `Piece(B)` | `A` is a subset of `B` |
| `Cell(Some(Z))`, `Corner(Z)`, `Side(Z)` | `Cell(None)` | Always |
| `Zone(Some(Z))` | `Zone(None)` | Always |
| `List(T)` | `List(U)` | `T <: U` |
| `Set(T)` | `Set(U)` | `T <: U` |
| `Map(K, V)` | `Map(K, W)` | `V <: W` |
| `Str` | `Text` | Always |
| `Error` | Any type | Always |
| Any type | `Error` | Always |

`List(T)` to `Set(U)` is a conversion, not a subtype. Stage 5 inserts `ToSet` for it.

`join(a, b)` is the least type that both are subtypes of. It is used for `A if C else B`, for list literals, and for `==`.

| `a`, `b` | `join` |
| --- | --- |
| `Range(x, y)`, `Range(u, v)` | `Range(min(x, u), max(y, v))` |
| `Range`, `Int` | `Int` |
| `T`, `Opt(U)` | `Opt(join(T, U))` |
| `Piece(A)`, `Piece(B)` | `Piece(A ∪ B)` |
| `Cell(Z1)`, `Cell(Z2)` with `Z1 != Z2` | `Cell(None)` |
| Two cell types of different kinds, such as `Cell(Some(Z))` and `Corner(Z)` | `Cell(None)` |
| `Zone(Z1)`, `Zone(Z2)` with `Z1 != Z2` | `Zone(None)` |
| `List(T)`, `List(U)` | `List(join(T, U))` |
| `Set(T)`, `Set(U)` | `Set(join(T, U))` |
| `Str`, `Text` | `Text` |
| Anything else that is not equal | No join. The use is `E0201`. |

### 4.3 Bidirectional checking and coercions

Stage 5 types each expression in one of two modes.

```rust
enum Expect { Exact(Ty), AnyColl, AnyInt, Nothing }

fn infer(&mut self, e: &mut Expr) -> Ty;
fn check(&mut self, e: &mut Expr, want: &Expect) -> Ty; // may wrap e in a coercion node
```

`check` first infers the type `a` of `e` and then applies the first rule that fits.

| Expected | Actual `a` | Result |
| --- | --- | --- |
| `Exact(b)` | `a <: b` | Accept. |
| `Exact(List(T))`, `Exact(Set(T))`, or `AnyColl` | `Zone(Z)`, `Z` a container zone | Wrap in `Elements`. The element type is `Piece(of Z)`. |
| The same | `Zone(Z)`, `Z` a spatial zone | Wrap in `Elements`. The element type is `Cell(Z)`. |
| The same | `Cell(Z)` | Wrap in `Elements`. The element type is `Piece(of Z)`. |
| The same | `Corner(Z)`, `Side(Z)` | Wrap in `Elements`. The element type is `Piece` of the components of the `corners` or `sides` line. |
| `Exact(Set(T))` | `List(U)` with `U <: T` | Wrap in `ToSet`. |
| `Exact(Map(K, V))` in an initializer | `a` checks against `V` | Wrap in `MapFill`. |
| `Exact(Range(x, y))` | A literal, or a constant of [section 4.10](#410-declarations), with a value in `[x, y]` | Accept. |
| `Exact(Range(x, y))` | A literal with a value outside `[x, y]` | `E0204`. |
| `Exact(Range(x, y))` at a range entry ([section 4.9](#49-range-entry)) | `Int` or a range | Accept. Stage 9 decides `W0205`. |
| `AnyInt` | `Int` or a range | Accept. |
| Anything else | | `E0201` |

A literal here is an `IntLit`, or a `Neg` whose operand is an `IntLit`, because the source writes `-3` as unary minus ([SPEC.md section 3.6](SPEC.md#36-literals)).

Some expressions take their type from the expectation. `none` checks against `Exact(Opt(T))` and gets `Opt(T)`. `[]` checks against `Exact(List(T))` or `Exact(Set(T))`. A list literal checked against `Set(T)` gets `Set(T)` directly, without `ToSet`. Inferring `none` or `[]` without an expectation is `E0201`, with the help "add a type, for example `var xs: list of Card = []`". A position that takes `Player` or `Coll<Player>`, such as `winner E`, the players of `reveal X to P`, and `simultaneous ... for S`, checks a list literal against `Exact(List(Player))`. So `winner []` is an empty `List(Player)` ([SPEC.md section 3.6](SPEC.md#36-literals)).

The member rule comes before the collection rule ([SPEC.md section 4.8](SPEC.md#48-zones-as-collections)). `market.count` is a `Member` of the zone, because `.count` is a zone member. The coercion applies only where a collection is expected.

**Check mode.** For IR from a tool, stage 5 inserts no coercion. It recomputes the type of every node with the rules of this section and compares it with the node's `t`. A missing coercion node is `E0201`. A different `t` is `E0003`. Stage 5 also reports as `E0003` an IR document that breaks [ir-schema.md](ir-schema.md): a missing field, an unknown `kind`, a duplicate id, or a reference to an id that does not exist.

### 4.4 Expressions

`e ⇐ T` means `check(e, Exact(T))`. `S: Coll<T>` means `check(S, AnyColl)` with element type `T`. A premise that fails is `E0201` at the subexpression.

| IR node | Premises | Type |
| --- | --- | --- |
| `IntLit` | None | `Int` |
| `BoolLit` | None | `Bool` |
| `NoneLit` | Expected `Opt(T)` | `Opt(T)` |
| `ListLit [e1, ..., en]` | Expected `List(T)` or `Set(T)`: each `ei ⇐ T`. Without an expectation: `n >= 1` and `T = join(e1, ..., en)`. | `List(T)` or `Set(T)` |
| `StrLit`, `TextLit`, `Interp` | Views only | `Str` or `Text` ([section 10.5](#105-view-expressions)) |
| `Local(b)` | None | The type of `b`, narrowed by [section 4.7](#47-narrowing) |
| `Name` | The position allows the name ([ir-schema.md section 8.2](ir-schema.md#82-references)) | That table's type |
| `ZoneRef(Z)` | `Z` is global | `Zone(Some(Z))` |
| `VarRef(v)` | `v` is global | The declared type |
| `OptionRef(o)` | None | The declared type of the option |
| `PlayerZone(p, Z)` | `p ⇐ Player` | `Zone(Some(Z))` |
| `PlayerVar(p, v)` | `p ⇐ Player` | The declared type |
| `PlayerOption(p, o)` | `p ⇐ Player` | The declared type of the per-player option |
| `EnumRef(E.m)` | None | `Enum(E)` |
| `EnumAll(E)` | None | `List(Enum(E))` |
| `Field(x, f)` | [Section 4.5](#45-member-access) | The field type |
| `Member(x, m)` | [Section 4.5](#45-member-access) | The member type |
| `Index` | [Section 4.5](#45-member-access) | The element type |
| `Bin` with `+ - * // %` | `l ⇐ Int`, `r ⇐ Int` | `Int` |
| `Bin` with `< <= > >=` | `l ⇐ Int`, `r ⇐ Int` | `Bool` |
| `Bin` with `== !=` | `join(l, r)` exists and is an equality type. If one side is `none`, the other side has an optional type. | `Bool` |
| `Bin` with `and or` | `l ⇐ Bool`, `r ⇐ Bool` | `Bool` |
| `Bin` with `in not_in` | `r: Coll<U>`, `l ⇐ U` | `Bool` |
| `Not(v)` | `v ⇐ Bool` | `Bool` |
| `Neg(v)` | `v ⇐ Int` | `Int` |
| `Is(v, C)` | `v` has type `Piece(A)`, `C` is a component | `Bool` |
| `Range(lo, hi)` | `lo ⇐ Int`, `hi ⇐ Int` | `List(Int)` |
| `Cond(c, a, b)` | `c ⇐ Bool`, `join(a, b)` exists | `join(a, b)` |
| `Filter(S, Lambda(x, P))` | `S: Coll<T>`, `x: T`, `P ⇐ Bool` | `List(T')`, with `T'` the type of `x` narrowed by `pos(P)` ([section 4.7](#47-narrowing)) |
| `Call(f, args)` | Argument count equals parameter count. Each argument is checked against its parameter type as a range entry. Named arguments are `E0201`. | The return type |
| `BCall` | [Section 4.6](#46-built-in-functions) | [Section 4.6](#46-built-in-functions) |

The equality types are `Bool`, `Int`, ranges, enums, pieces, `Player`, cells, zones, optional forms of these, and `List(T)` when `T` is an equality type ([SPEC.md section 6.1](SPEC.md#61-precedence)). Sets, maps, `Phase`, and `Action` are not equality types. The ordering operators take only integers. A comparison with `none` on a type that is not optional is `E0201`, because it is always false ([Q30](#132-settled-by-the-second-answers)).

`Is` narrows a local `v` where it is true ([section 4.7](#47-narrowing)). A field of a piece of type `Piece(A)` must exist in every component of `A`, with one type and one field kind. Otherwise the field access is `E0201`.

### 4.5 Member access

`x.m` resolves by the type of `x` ([SPEC.md section 4.3](SPEC.md#43-components-and-pieces), [section 4.5](SPEC.md#45-cells), [section 4.8](SPEC.md#48-zones-as-collections)). Plain `.` on an optional type is `E0201`, with the help "write `?.`". `?.` on a type that is not optional is `E0201`, with the help "write `.`" ([SPEC.md section 6.1](SPEC.md#61-precedence)).

| Type of `x` | `m` | IR | Type |
| --- | --- | --- | --- |
| `Player` | A per-player zone `Z` | `PlayerZone` | `Zone(Some(Z))` |
| `Player` | A per-player variable `v` | `PlayerVar` | Declared type |
| `Player` | A per-player option `o` | `PlayerOption` | Declared type |
| `Player` | `seat` | `Member` | `Int` |
| `Player` | `color`, `name`, `submitted`, `connected` | `Member` | `Color`, `Text`, `Bool`, `Bool`. In `rules` these are `E0101`. |
| `Piece(A)` | A field of every component in `A` | `Field` | Field type |
| `Piece(A)` | `location`, `position` | `Member` | `Zone(None)`, `Opt(Cell(z))` |
| `Cell(Some(Z))` | A cell field of `Z` | `Field` | Field type |
| `Cell(z)` | `pieces`, `count`, `empty`, `top`, `location` | `Member` | `List(Piece(of z))`, `Int`, `Bool`, `Opt(Piece(of z))`, `Zone(z)` |
| `Cell(Some(Z))` | `x`, `y` for a grid, `q`, `r` for a hex zone, `node` for a graph | `Member` | `Int`, `Int`, `Enum(E)` |
| `Zone(z)` | `count`, `empty`, `pieces` | `Member` | `Int`, `Bool`, `List(Piece(of z))` |
| `Zone(Some(Z))` | `cells` for a spatial zone, `top` for a stack | `Member` | `List(Cell(Some(Z)))`, `Opt(Piece(of Z))` |
| `Zone(Some(Z))` | `corners`, `sides` for a hex zone that declares them | `Member` | `List(Corner(Z))`, `List(Side(Z))` |
| `Corner(Z)`, `Side(Z)` | `pieces`, `count`, `empty`, `top`, `location`, or a field of the `corners` or `sides` block | `Member` or `Field` | As for `Cell(Some(Z))`, with the components of that line |
| `List(T)`, `Set(T)`, `Map(K, V)` | `count` | `Member` | `Int` |
| `Enum(E)` | A data field of `E` | `Field` | Field type |
| `Timer` | `remaining_ms`, `total_ms`, `running` | `Member` | `Int`, `Int`, `Bool` |

In the type of `position`, `z` is `Some(Z)` when `Z` is the only spatial zone whose components include a component of `A`, and `None` otherwise ([SPEC.md section 4.3](SPEC.md#43-components-and-pieces)). `of z` for an unknown zone is the union of the components of every zone. A cell field, `x`, `y`, `q`, `r`, or `node` on `Cell(None)` is `E0201`, because the zone is unknown.

`x[args]` resolves by the type of `x`.

| Type of `x` | Arguments | `Index.mode` | Type |
| --- | --- | --- | --- |
| `List(T)` | One `Int` | `list` | `T` |
| `Map(K, V)` | One key `⇐ K` | `map` | `V` |
| `Zone(Some(Z))`, `Z` slots | One `Int` | `slot` | `Opt(Piece(of Z))` |
| `Zone(Some(Z))`, `Z` grid | Two `Int` | `grid` | `Cell(Some(Z))` |
| `Zone(Some(Z))`, `Z` hex | Two `Int` | `hex` | `Cell(Some(Z))` |
| `Zone(Some(Z))`, `Z` graph of `E` | One `⇐ Enum(E)` | `graph` | `Cell(Some(Z))` |

### 4.6 Built-in functions

`Coll<T>` accepts `List(T)`, `Set(T)`, a zone, and a cell, with the coercions of [section 4.3](#43-bidirectional-checking-and-coercions). `Fn(T) -> R` is a lambda whose binder has type `T` and whose body checks against `R`. The binder of a set is typed as its element type, in insertion order.

```text
count(S: Coll<T>) -> Int
count(S: Coll<T>, P: Fn(T) -> Bool) -> Int
any(S: Coll<T>) -> Bool
any(S: Coll<T>, P: Fn(T) -> Bool) -> Bool
all(S: Coll<T>, P: Fn(T) -> Bool) -> Bool
sum(S: Coll<T>, f: Fn(T) -> Int) -> Int
max_of(S: Coll<T>, f: Fn(T) -> Int, default: Int = absent) -> Int
min_of(S: Coll<T>, f: Fn(T) -> Int, default: Int = absent) -> Int
max_by(S: Coll<T>, k1: Fn(T) -> Int, ...) -> T
min_by(S: Coll<T>, k1: Fn(T) -> Int, ...) -> T
first(S: Coll<T>) -> T
last(S: Coll<T>) -> T
sort_by(S: Coll<T>, k1: Fn(T) -> Int, ...) -> List(T)
values(S: Coll<T>, f: Fn(T) -> R) -> List(R)
distinct(S: Coll<T>) -> Set(T)                     // T an equality type
concat(a: Coll<T1>, b: Coll<T2>, ...) -> List(join(T1, T2, ...))
reduce(S: Coll<T>, init: A, f: Fn(T, A) -> A) -> A
subsets(S: Coll<T>, r: Range) -> List(List(T))      // r is a Range node
bags(S: Coll<T>, r: Range) -> List(List(T))         // r is a Range node
min(a: Int, b: Int) -> Int
max(a: Int, b: Int) -> Int
abs(a: Int) -> Int
can_act(A: Action, p: Player) -> Bool                // A is an ActionRef
others(p: Player) -> List(Player)
left_of(p: Player) -> Player
right_of(p: Player) -> Player
adjacent(c: Cell(Some(Z))) -> List(Cell(Some(Z)))     // Z spatial
adjacent(c: Cell(Some(Z)), E: EdgeSet) -> List(Cell(Some(Z)))   // Z graph, E an edge set of Z
corners(x: Cell(Some(Z)) or Side(Z)) -> List(Corner(Z))           // Z hex
sides(x: Cell(Some(Z)) or Corner(Z)) -> List(Side(Z))             // Z hex
lines(z: Zone(Some(Z)), n: Int) -> List(List(Cell(Some(Z))))   // Z grid or hex
groups(S: Coll<Cell(Some(Z))>) -> List(List(Cell(Some(Z))))
connected(a: Cell(Some(Z)), b: Cell(Some(Z)), S: Coll<Cell(Some(Z))>) -> Bool
group_of(c: Cell(Some(Z)), S: Coll<Cell(Some(Z))>) -> List(Cell(Some(Z)))
neighbors(S: Coll<Cell(Some(Z))>) -> List(Cell(Some(Z)))
between(a: Cell(Some(Z)), b: Cell(Some(Z))) -> List(Cell(Some(Z)))   // Z grid or hex
distance(a: Cell(Some(Z)), b: Cell(Some(Z))) -> Int  // Z grid, hex, or graph
longest_trail(S: Coll<Cell(Some(Z))>, P: Fn(Cell(Some(Z))) -> Bool) -> Int
bottom(z: Zone(Some(Z))) -> Position                 // Z stack
```

These rules apply to every call.

- A wrong argument count, a named argument other than `default:`, or `default:` on another function is `E0201`.
- `subsets` and `bags` take a `Range` node as their second argument. Any other expression is `E0201`.
- `max_by`, `min_by`, and `sort_by` take one or more keys. `concat` takes two or more arguments. Fewer is `E0201`.
- `distinct` needs an element type that `==` compares ([SPEC.md section 6.1](SPEC.md#61-precedence)). Any other type is `E0201`.
- In `reduce`, `A` is the expected type when the call has one, and the inferred type of `init` otherwise. `A` is `Bool`, `Int`, a range, an enum, `Player`, a piece type, a cell type, or an optional of one of these. A collection type is `E0201`. The body of `f` is not a range entry, so a range-typed `A` needs a body that already has that type ([section 4.9](#49-range-entry)). An `init` of `[]` or `none` needs an expectation, as elsewhere.
- `can_act` takes an `ActionRef` as its first argument, a turn action or a simultaneous action. Any other expression is `E0201`.
- `Position` is accepted only as the destination of `move`, `put`, and `draw`. Anywhere else it is `E0201`.
- The cells of `groups`, `connected`, `group_of`, `neighbors`, `between`, `distance`, and `longest_trail` must come from one zone, so `Z` is one zone id. `Cell(None)` is `E0201`.
- `adjacent`, `groups`, `connected`, `group_of`, `neighbors`, `distance`, and `longest_trail` also take the corners or the sides of one hex zone, as `Corner(Z)` or `Side(Z)` in place of `Cell(Some(Z))`, and give the same kind back. One call takes one kind. On `Side(Z)`, the lambda of `longest_trail` has a `Corner(Z)` binder, because a trail of sides passes through corners ([SPEC.md section 6.5](SPEC.md#65-built-in-functions)). `lines` and `between` take hex cells only.

### 4.7 Narrowing

Narrowing refines the type of a local where a condition proves a fact about it. A fact is one of two kinds.

- `x: some` turns `Opt(T)` into `T`. The condition `x != none` proves it ([SPEC.md section 4.6](SPEC.md#46-optional-types)).
- `x: C` turns `Piece(A)` into `Piece({C})` when `C` is in `A`. The condition `x is C` proves it ([SPEC.md section 4.3](SPEC.md#43-components-and-pieces)).

The checker applies the `some` fact of a local first, then its component facts. Two component facts with different components leave the piece type as it is.

Only `Local` nodes narrow, because locals are never reassigned. A variable, a field, or a member is never narrowed, because an effect can change it between the test and the use.

For a condition `c`, the checker computes two sets of facts: `pos(c)` holds where `c` is true, and `neg(c)` where `c` is false.

| `c` | `pos(c)` | `neg(c)` |
| --- | --- | --- |
| `x != none`, `none != x` | `{x: some}` | `{}` |
| `x == none`, `none == x` | `{}` | `{x: some}` |
| `x is C` | `{x: C}` | `{}` |
| `a and b` | `pos(a) ∪ pos(b)` | `neg(a) ∩ neg(b)` |
| `a or b` | `pos(a) ∩ pos(b)` | `neg(a) ∪ neg(b)` |
| `not a` | `neg(a)` | `pos(a)` |
| `(a)` | `pos(a)` | `neg(a)` |
| Anything else | `{}` | `{}` |

The sets apply in these places.

| Construct | Where `pos` applies | Where `neg` applies |
| --- | --- | --- |
| `a and b` | `b` | |
| `a or b` | | `b` |
| `A if c else B` | `A` | `B` |
| `Filter(S, Lambda(x, P))` | The element type of the result, which is the type of `x` under the facts of `pos(P)` about `x` | |
| `if c1: B1 elif c2: B2 ... else: E` | `B1` gets `pos(c1)`. `ci` and `Bi` get `neg(c1) ∪ ... ∪ neg(c(i-1))`, and `Bi` also gets `pos(ci)`. | `E` gets `neg(c1) ∪ ... ∪ neg(cn)` |

Narrowing does not cross a statement boundary. After `if x == none: end turn`, the statements that follow see `x` as optional, because `end turn` does not stop the action ([SPEC.md section 7](SPEC.md#7-effects)). Narrowing is recorded on each `Local` node as its `t`.

### 4.8 Statements

| Statement | Premises |
| --- | --- |
| `Let(x, e)` | `x` gets the inferred type of `e`. |
| `Set(L, op, e)` | `L` is a place: a `VarRef` of a variable, a `PlayerVar`, a `Field` of a variable field or cell field, or an `Index` of mode `map` whose object is a place. Any other target, such as an option, a face field, a local, or a list element, is `E0208`. `op` follows [ir-schema.md section 7.1](ir-schema.md#71-set-operators). On a range place, `=` checks `e` as a range entry. `+=` and `-=` check `e ⇐ Int`, and stage 9 treats the store as a range entry ([section 8.2](#82-range-stores-w0205)). `-=` on a list is `E0201`. |
| `Move(X, D)` | `X` is a piece or `Coll<Piece(A)>`. `D` is a container zone, a cell, or `Position`. A spatial zone as `D` is `E0201`, with the help "name a cell". `A` is a subset of the components of the destination zone, or of the `corners` or `sides` line when `D` is a corner or a side. |
| `Put(C, n, fields, D)` | `n ⇐ Int`. `D` as for `Move`. `C` is a component of the destination zone. Each field name is a field of `C` (`E0102`), given once (`E0105`), and checked as a range entry. Every field without a default is given (`E0201`). |
| `Draw(n, Z, D)` | `n ⇐ Int`. `Z` is a stack zone. `D` as for `Move`, with the components of `Z` a subset of those of the destination. |
| `Shuffle(Z)` | `Z` is a container zone. A spatial zone is `E0201` ([SPEC.md section 7](SPEC.md#7-effects)). |
| `Roll(x, n, K)` | The name after `roll` is `d` followed by decimal digits with a value of at least 1 (`E0201`). `n ⇐ Int`. `x` is `Int` when the count is absent or the literal `1`, and `List(Int)` otherwise. |
| `Random(x, n, S)` | `n ⇐ Int`. `S: Coll<T>`. `x` is `T` when `n` is the literal `1`, and `List(T)` otherwise. |
| `Ask(x, P, pick)` | `P ⇐ Player`. `from: Coll<T>`, with `T` an equality type ([section 4.4](#44-expressions)). The count is `one` for the literal `1` and `order` for the word `order`, and its expressions are `⇐ Int` otherwise. `x` is `T` for `one` and `List(T)` otherwise. With `each`, `S ⇐ List(Player)`, the binder of `each` has type `Player`, and `x` is `Map(Player, List(T))` for every count ([SPEC.md section 7.2](SPEC.md#72-asks-to-several-players)). |
| `Reveal(X, P)` | `X` as for `Move`. `P` is `Player` or `Coll<Player>`. |
| `Remove(X)` | `X` as for `Move`. |
| `If` | Each condition `⇐ Bool`. Narrowing as in [section 4.7](#47-narrowing). |
| `ForEach(x, S, B)` | `S: Coll<T>`. `x: T`. |
| `Match(e, cases)` | `e` has type `Enum(E)`. Each case member is a member of `E`. A member in two cases is `E0209`. Without `else`, the cases must cover every member of `E` (`E0203`), and the help lists the missing members. |
| `CallProc(d, args)` | As `Call`, against the procedure's parameters. |

### 4.9 Range entry

A range entry is a store into a range-typed place. A store into a `Range` place clamps, and a store into a `Strict` place that is out of range is a rule fault ([SPEC.md section 4.1](SPEC.md#41-primitive-types)). The checker accepts an `Int` there, and stage 9 decides whether it warns (`W0205`, [section 8.2](#82-range-stores-w0205)).

| Range entry | Source |
| --- | --- |
| `set L = e`, `set L += e`, `set L -= e` on a range place, including a map entry with a range value | [SPEC.md section 4.1](SPEC.md#41-primitive-types) |
| A variable initializer | [SPEC.md section 5.4](SPEC.md#54-variables) |
| A field value in `put` | [SPEC.md section 7](SPEC.md#7-effects) |

A literal stored into a range place must lie in the range. A literal outside it is `E0204` ([section 4.3](#43-bidirectional-checking-and-coercions)). So `set coins = 120` with `coins: 0..99` is `E0204`. In `set coins += 120`, the literal is not the stored value. The store always clamps, and stage 9 warns `W0205`.

A constant that must fit a range does not clamp. The checker evaluates an option default and an enum data value. A value outside the range is `E0204` for a literal and `E0201` for any other constant expression, because the lobby offers only values of the type.

An argument of a function or procedure and the body of a function are not range entries, because [SPEC.md section 4.1](SPEC.md#41-primitive-types) lists the stores and these are not among them. The engine clamps no argument and no result ([SEMANTICS.md section 4.6](SEMANTICS.md#46-stores-and-clamping)). So such a position checks against the range type by subtyping. A literal in the range is accepted, a literal outside it is `E0204`, and any other `Int` is `E0201` ([Q6](#132-settled-by-the-second-answers)).

An element added to a `list of` or `set of` a range type is not a range entry either. `set xs += 12` with `xs: list of 0..9` is `E0201` ([Q6](#132-settled-by-the-second-answers)).

### 4.10 Declarations

| Declaration | Checks |
| --- | --- |
| Header | Required keys `version` and `players`. `version` is a semantic version string. `players` is an integer literal or a range literal with `1 <= min <= max`. `timeout`, `max_moves`, and `max_steps` are positive integer literals. An unknown key, a missing key, a repeated key, or a bad value is `E0004`. |
| `rules` | At most one `setup` and exactly one `flow`. Otherwise `E0004`. |
| Enum | Each member passes exactly one value per data field (`E0201`). Each value is a constant expression (`E0207`) of the field type. A constant expression uses only literals, unary minus, `+ - * // %`, enum members, and list literals of constants. It never uses `none`, because a data field never has an optional type ([section 4.1](#41-well-formed-types)). |
| Component | Field types are well formed. A field default is a constant expression (`E0207`) or `none`. |
| Zone | The components of `of` exist (`E0102`). `refill from R` is allowed only on a stack (`E0201`). `R` is a container zone whose components are a subset of this zone's (`E0201`). When this zone is global, `R` is global. When both are per-player, `R` is the same player's zone (`E0201`). Cell fields only on a spatial zone, and `edge A, B` only on a graph, with `A` and `B` members of its enum (`E0201`). `corners of` and `sides of` only on a hex zone, each at most once, and their blocks hold only `cell` lines (`E0201`). Their components exist (`E0102`). A global `owner_only` zone requires every component in `of` to have a field `owner` of type `Player` (`E0801`, one diagnostic per component). A `shown to` set follows [section 5.4](#54-seat-sets-and-lobby-conditions-e0806). |
| Variable | The initializer checks against the type as a range entry. A map type takes a `MapFill`. `owner_only` on a global variable is `E0805`. A `shown to` set follows [section 5.4](#54-seat-sets-and-lobby-conditions-e0806). |
| Option | The type is well formed ([section 4.1](#41-well-formed-types)). The default is a constant expression (`E0207`) of the type. A per-player option follows the same rules. |
| Lobby condition | `cond ⇐ Bool`. Its reads follow [section 5.4](#54-seat-sets-and-lobby-conditions-e0806). |
| Flow | `rounds N` and `repeat N`: `N ⇐ Int`. `repeat until C` and `until C`: `C ⇐ Bool`. `turns from E` and `turn E`: `E ⇐ Player`. `skip when P`: `P ⇐ Bool` over the player. `actions: N`: `N ⇐ Int`. `allow` and `free` name turn actions. A simultaneous action in `allow` or `free` is `E0303`. `simultaneous A, B for S` names simultaneous actions, and a turn action there is `E0303`. `S: Coll<Player>`. `per E`: `E: Coll<T>` over the participant. Each listed action has a first parameter whose element type accepts `T` ([section 4.2](#42-subtyping-and-join)). An action without parameters, or with a first parameter of another type, is `E0307` at its name in the node. |
| Action | Each domain has a collection type: a zone, a cell, a list, a set, an enum type, a `Range`, `subsets`, or `bags` ([SPEC.md section 9.1](SPEC.md#91-finite-domains)). Any other type is `E0302`. The parameter gets the element type. `when ⇐ Bool`. `after ⇐ Bool`. |
| Function | Each `let` line of the body is typed as the statement `Let` ([section 4.8](#48-statements)), in order. The result expression checks against the return type. It is not a range entry ([section 4.9](#49-range-entry)). |
| Trigger | Patterns as in [section 2.10](#210-event-patterns). `when ⇐ Bool`. |
| End clause | `after P` names a phase (`E0102`). `when ⇐ Bool`. `winner E`: `E` is `Player` or `Coll<Player>`, and a list literal checks as `List(Player)` ([section 4.3](#43-bidirectional-checking-and-coercions)). `rank by K`: each key `⇐ Int` over the player. `score E`: `E ⇐ Int`. |

## 5. Call graph and termination

### 5.1 Call graph (E0501)

The call graph has one node per function and one per procedure. It has an edge `f -> g` when the body of `f` contains a `Call` or `CallProc` of `g`. The parameters of an action, a trigger's `when`, and the other bodies are roots, not nodes, because no declaration can call them. The one exception is `can_act(A, p)`. It runs the domains and `when` of `A`, so the option set of `A` is a node, and a body that contains `can_act(A, p)` has an edge to it. An action whose option set reaches `can_act` of the same action is then a cycle. For an action with `after`, `can_act` also runs the trial, so the node has edges to the calls in `after` and in the body as well. A trial cannot call `can_act` (`E0306`), so these edges close no cycle.

The checker finds the strongly connected components with Tarjan's algorithm. A component with two or more nodes, or one node with an edge to itself, is `E0501`. The diagnostic points at one call in the cycle and lists the cycle in `notes`, such as "`a` calls `b` at line 12, and `b` calls `a` at line 20".

The other stages need an acyclic call graph. They visit functions and procedures in topological order, callees first for summaries and callers first for call-site facts.

### 5.2 Finiteness

Every evaluation terminates because of three facts.

- The call graph is acyclic, so every call chain is shorter than the number of functions and procedures.
- `for each` iterates over a value of a collection type, and every collection value is finite ([SPEC.md section 4.7](SPEC.md#47-collections)). Stage 5 has already required a collection type. The engine takes a snapshot, so the body cannot extend the loop.
- Each built-in visits a bounded number of elements ([SPEC.md section 6.5](SPEC.md#65-built-in-functions)).

Triggers can call each other through events. That is not recursion in the call graph, and stage 7 warns about it (`W0602`). The step limit ends such a chain at run time ([SPEC.md section 12.8](SPEC.md#128-step-limit)).

Flow loops need no static check. `rounds N` and `repeat N` evaluate `N` once. `repeat until` and `turns` stop by the rules of [SPEC.md section 8.1](SPEC.md#81-nodes): the move limit while they produce decisions, the full-cycle rule for `turns`, and the step limit for a `repeat until` that reaches no decision.

### 5.3 Initializer order (E0109)

The read set of a function is the set of variables that its body reads, joined with the read sets of the functions it calls. The checker computes read sets in topological order, callees first.

For each variable initializer in source order, the read set of the initializer expression must contain only variables declared above it. A violation is `E0109`, which points at the read or at the call that leads to it. A read of a variable declared below is `E0109` even when it happens inside a function. Zones, options, and `players` are always readable in an initializer. Zones are empty before `setup`.

### 5.4 Seat sets and lobby conditions (E0806)

A seat set is the expression `S` of a `shown to S` declaration ([SPEC.md section 14.1](SPEC.md#141-zone-visibility)). The engine evaluates seat sets and `lobby` conditions before the match starts, so they may read only what the lobby fixes. The checker checks each of them with the read sets of [section 5.3](#53-initializer-order-e0109), so a read inside a called function counts too.

- A seat set has type `List(Player)`. Any other type is `E0806`.
- A read of a variable, a zone, a cell, a piece, `current`, `turn_number`, `round_number`, or `flow_done`, and a call of `can_act`, is `E0806`. Literals, enum members, `players`, `player_count`, `.seat`, options, per-player options, `owner`, and the other built-in functions over these values are allowed.
- `owner` in the set of a global variable or in a `lobby` condition is `E0806`, because neither has an owner.
- When the set of a global zone reads `owner`, every component in `of` needs a field `owner` of type `Player` (`E0806`, one diagnostic per component).

The diagnostic points at the read, or at the call that leads to it.

## 6. Event graph and trigger cycles

### 6.1 Raise sets

The raise set of a statement is the set of events it can raise. An event is a pair of an event kind and a zone family. A zone family is a zone declaration id, so all players' `vault` zones share one family.

| Statement | Raises |
| --- | --- |
| `move X to D` | `leave` for each origin zone of `X`, and `enter` for the zone of `D` |
| `put ... to D` | `enter` for the zone of `D` |
| `draw n from Z to D` | `leave Z`, `enter` for the zone of `D`. If `Z` has `refill from R`, also `shuffled Z`, `leave R`, and `enter Z`. |
| `shuffle Z` | `shuffled Z` |
| `remove X` | `leave` for each origin zone of `X` |
| `reveal X to P` | `revealed` |
| `let x = roll ...` | `rolled` |
| `CallProc(d, ...)` | The raise set of the body of `d` |
| `If`, `ForEach`, `Match` | The union of the raise sets of their statements |

The origin zones of `X` come from [section 9.3](#93-origins-of-pieces). For a `Local` binder, the checker adds the destinations of every `move` of that binder in the same body, because the binder can be moved before the statement. An `Unknown` origin stands for every zone that can hold one of the piece's components.

The raise set of a body is the union over its statements. The checker computes the raise sets of procedures in topological order, callees first.

### 6.2 Matching

An event `(k, z)` can match trigger `t` when `k` is the event of `t` and the zone pattern of `t` accepts `z`.

| Zone pattern | Accepts |
| --- | --- |
| `PZone(Z)` | `z == Z` |
| `PPlayerZone(Z, p)` | `z == Z` |
| `PAny`, `PBind` | Any `z` |

The test ignores `when` and the piece pattern, so it can only over-approximate. Events without a zone match by kind alone.

The flow and the engine raise `turn_start`, `turn_end`, `round_start`, `round_end`, `phase_start`, `phase_end`, and `action_done`. A trigger body never raises them, so they add no edges. Stage 8 uses them as context seeds ([section 7.2](#72-seeds)).

### 6.3 Trigger cycles (W0602)

The trigger graph has one node per trigger. It has an edge `t1 -> t2` when the raise set of the body of `t1` holds an event that can match `t2`. The checker finds the strongly connected components with Tarjan's algorithm. A component with two or more triggers, or one trigger with an edge to itself, is `W0602`. The warning points at the first trigger of the component in source order and lists the statements that close the cycle.

In `gem_market.kmj`, `on leave(_, market)` draws from `gem_deck` to `market`. That raises `leave gem_deck` and `enter market`, so it has no edge to itself. The game has no `W0602`.

## 7. Context analysis

### 7.1 Contexts

A body runs in one or more contexts. The context decides whether `current` exists, whether an ask may run, and whether a turn is running.

| `CtxKind` | Meaning | `current` exists | A turn is running |
| --- | --- | --- | --- |
| `Setup` | Inside `setup` | No | No |
| `Init` | A variable initializer, a field default, an option default, or enum data | No | No |
| `FlowDo` | A flow `do` block | No | No |
| `FlowExpr` | A flow expression other than `actions: N` | No | No |
| `Turn` | A turn action, `actions: N`, or a `turn_start` or `turn_end` trigger | Yes | Yes |
| `Simul` | A simultaneous action | Yes | No |
| `End` | An `end when` clause | At a check point inside a turn ([SPEC.md section 11](SPEC.md#11-end-conditions)) | No |
| `Trial` | The trial of an action with `after` ([SPEC.md section 9.4](SPEC.md#94-legality-after-the-move)) | Yes | Only together with `Turn` |
| `View` | A view expression | No | No |

A body's context set `Ctx` is the set of kinds that it can run in.

### 7.2 Seeds

| Body | Seed |
| --- | --- |
| `setup` | `{Setup}` |
| Variable initializers, field defaults, option defaults, enum data | `{Init}` |
| Flow `do` | `{FlowDo}` |
| `rounds N`, `repeat N`, `repeat until C`, `turns from E`, `turn E`, `until C`, `skip when P`, `simultaneous ... for S`, `simultaneous ... per E` | `{FlowExpr}` |
| `actions: N` | `{Turn}` |
| Turn action: domains, `when`, `do` | `{Turn}` |
| Simultaneous action: domains, `when`, `do` | `{Simul}` |
| `after` and `do` of an action with `after` | `{Trial}` as well |
| `end when` and its outcome | `{End}` |
| A view expression that calls a rules function | `{View}` for that call |
| Trigger on `turn_start` or `turn_end` | `{Turn}`. The turn's player is current ([SPEC.md section 8.3](SPEC.md#83-turns), [section 12.4](SPEC.md#124-resolving-a-move)). |
| Trigger on `round_start`, `round_end`, `phase_start`, `phase_end` | `{FlowExpr}` |
| Trigger on `action_done` | The seed of each matching action: `{Turn}` or `{Simul}`, never `Trial`, because a trial ends before `action_done`. A `PValue` pattern on the name limits it to that action. |

### 7.3 Propagation

```rust
fn contexts(ir: &Ir, calls: &CallGraph, events: &EventGraph) -> Map<BodyId, Ctx> {
    let mut ctx = seeds(ir);
    let mut work: Vec<BodyId> = ctx.keys().collect();
    while let Some(b) = work.pop() {
        let c = ctx[b];
        for callee in calls.callees(b) {           // fn and def bodies
            if ctx[callee].insert_all(c) { work.push(callee) }
        }
        for t in events.triggers_raised_by(b) {    // section 6.2 matching
            if ctx[t].insert_all(c) { work.push(t) }
        }
    }
    ctx
}
```

A trigger runs with the current player of the moment its event was raised ([SPEC.md section 12.4](SPEC.md#124-resolving-a-move)), so it takes the contexts of every body that raises a matching event. Context sets only grow, and there are 9 kinds, so the loop ends after at most 9 visits per body. A trial body raises no `action_done` ([section 6.2](#62-matching)), so `Trial` reaches the triggers that the trial runs and no other.

For each `(body, kind)` pair, the checker records the edge that first added `kind`. The notes of a diagnostic follow these edges back to the seed.

### 7.4 Checks

- **`E0301`.** A `Name(current)` in a rules body whose `Ctx` holds `Setup`, `Init`, `FlowDo`, `FlowExpr`, or `View` is `E0301` ([SPEC.md section 6.4](SPEC.md#64-built-in-names)). By the seeds of [section 7.2](#72-seeds), that covers every place that SPEC.md lists: `setup`, a flow `do` block, a variable initializer, every flow expression (`skip when`, `until`, `rounds N`, `repeat N`, `turns from E`, `turn E`, `for S`, `per E`), a function that a view calls, and the procedures and functions called from those. It also covers a trigger whose event can be raised in one of them. The notes give the path, such as "`f` is called from the `skip when` condition at line 112". A view expression itself is not checked, because `current` has type `Player?` in a view. A rules function called from a view is checked, because its body types `current` as `Player`.
- **End clauses.** An end clause may read `current` ([SPEC.md section 11](SPEC.md#11-end-conditions)). The checker sets `reads_current` on an `EndDecl` whose condition or outcome reads `current`, directly or through a called function ([ir-schema.md section 10](ir-schema.md#10-end-clauses)). In check mode, it writes the field itself.
- **`E0402`.** An `Ask` in a body whose `Ctx` holds `Setup` is `E0402` ([SPEC.md section 5.5](SPEC.md#55-setup)). That covers an ask in a procedure called from `setup` and an ask in a trigger that a `setup` effect can start.
- **`E0305`.** An `EndTurn` in a body whose `Ctx` holds any kind other than `Turn` and `Trial` is `E0305` ([SPEC.md section 7](SPEC.md#7-effects)). That covers `setup`, a flow `do` block, a simultaneous action, and a trigger that such a body can fire. In a `turn_start` trigger, `end turn` is valid and ends the turn before its first decision.
- **`E0306`.** An `Ask` with or without `each`, a `Roll`, `Random`, or `Shuffle`, a `Draw` from a stack with `refill`, or a `BCall` of `can_act` in a body whose `Ctx` holds `Trial` is `E0306` ([SPEC.md section 9.4](SPEC.md#94-legality-after-the-move)). That covers the body and `after` of the action, the procedures and functions they call, and the triggers the body can start. A trigger on `action_done` is not covered, so it may ask after a checked move. The ban on `can_act` also rules out a trial inside a trial. The notes give the path back to the action, as for `E0301`.

An ask may appear only in an action, a procedure, a trigger, or a flow `do` block. A function body and every other expression position are expressions, and the IR has no ask expression, so the grammar already rules them out.

## 8. Intervals and size bounds

### 8.1 Intervals

Stage 9 gives every integer expression an interval `Iv`. Bounds are `i64` values inside the `i32` range. `TOP` is `[-2^31, 2^31 - 1]`. Any result outside the `i32` range becomes `TOP`, because overflow is a rule fault at run time ([SPEC.md section 4.1](SPEC.md#41-primitive-types)). `pmin` and `pmax` are the bounds of `players` in the header.

| Expression | Interval |
| --- | --- |
| `IntLit v` | `[v, v]` |
| A read of a place or value of type `a..b` or `strict a..b` | `[a, b]` |
| A read of type `int` | `TOP` |
| `player_count` | `[pmin, pmax]` |
| `p.seat` | `[0, pmax - 1]` |
| `turn_number`, `round_number` | `[0, TOP.hi]`. Both are 0 before the first turn or outside every `rounds` node ([SPEC.md section 6.4](SPEC.md#64-built-in-names)). |
| `.count`, `count(S)` | `[low(S), bound(S)]` ([section 8.4](#84-collection-bounds)) |
| `count(S, P)` | `[0, bound(S)]` |
| `.x`, `.y` of a cell of a `W` by `H` grid | `[0, W - 1]`, `[0, H - 1]` |
| `.q`, `.r` of a cell of a hex zone of radius `R` | `[-R, R]` |
| `a + b` | `[a.lo + b.lo, a.hi + b.hi]` |
| `a - b` | `[a.lo - b.hi, a.hi - b.lo]` |
| `a * b` | The least and greatest of the four corner products |
| `a // b` | When `0` is not in `b`: the least and greatest of the four floored corner quotients. Otherwise `TOP`. |
| `a % b` | When `b.lo >= 1`: `[0, b.hi - 1]`. When `b.hi <= -1`: `[b.lo + 1, 0]`. Otherwise `[-(m - 1), m - 1]` with `m = max(abs(b.lo), abs(b.hi))`. |
| `-a`, `abs(a)` | `[-a.hi, -a.lo]`, and the absolute hull |
| `min(a, b)`, `max(a, b)` | `[min(a.lo, b.lo), min(a.hi, b.hi)]`, `[max(a.lo, b.lo), max(a.hi, b.hi)]` |
| `sum(S, f)` | `[min(0, n * f.lo), max(0, n * f.hi)]` with `n = bound(S)`. `TOP` when `n` is `Unbounded`. |
| `max_of(S, f)`, `min_of(S, f)` | The interval of `f`, joined with the interval of `default` |
| `reduce(S, init as a, f)` | The hull of the intervals of `init` and of `f`, where `f` is evaluated with `a` at `TOP`. So stage 9 needs no fixpoint. |
| An element of `values(S, f)`, `distinct(S)`, `concat(a, b, ...)` | The interval of `f`, the element interval of `S`, and the hull of the element intervals of the arguments |
| `distance(a, b)` | `[0, W + H - 2]` on a grid, `[0, 2R]` on a hex zone, `[0, n - 1]` on a graph of `n` nodes |
| `longest_trail(S, P)` | `[0, bound(S)]` |
| `C if c else D` | The hull of both |
| An enum data field of type `int` | The hull of the members' constant values |
| `roll dK` | `[1, K]` |
| A binder over `lo..hi`: `for each`, a parameter, a lambda, or an ask answer | `[lo.lo, hi.hi]` |
| A binder over another `List(Int)` | The hull of the source's element intervals |
| A `let` binder | The interval of its value |
| `Call(f, args)` | The interval of the body of `f`, with each parameter bound to the interval of its argument |

A function's body interval depends on its arguments, so the checker evaluates it per call site. The call graph is acyclic, so this terminates. The checker caches results by function and argument intervals.

### 8.2 Range stores (W0205)

At each range entry of [section 4.9](#49-range-entry) with target type `a..b`, the checker computes the interval `v` of the stored value.

| Entry | `v` |
| --- | --- |
| `set L = e`, an initializer, a field value | The interval of `e` |
| `set L += e` | `[a, b] + iv(e)` |
| `set L -= e` | `[a, b] - iv(e)` |

When `v` is not inside `[a, b]`, the store can clamp, and the checker warns `W0205`. A range entry into a `Strict` place never warns: it cannot clamp, and the creator states that the rules keep it in range. The message gives `v` and the range, such as "`taker.tricks += 1` can reach 14, and `tricks` is `0..13`". When `v` is entirely outside `[a, b]`, the message says that the store always clamps.

### 8.3 Piece counts

`pieces(C)` bounds the number of pieces of component `C` that exist at once.

1. Collect every `Put` of `C` in the IR.
2. If every one is directly in the `setup` block, outside any procedure or trigger, then `pieces(C)` is the sum over those `Put` nodes of `iv(n).hi` times the product of `bound(S)` over the `for each` loops that enclose the `Put`.
3. Otherwise, or when a factor is `Unbounded`, `pieces(C)` is 10,000, the piece limit of [SPEC.md section 18](SPEC.md#18-limits).
4. `pieces(C)` is at most 10,000 in every case.

A zone can only hold pieces of its declared components, because stage 5 checks every destination. So the capacity of a zone is bounded.

```rust
fn cap(z: ZoneId) -> u64 {
    let total = ir.zone(z).of.iter().map(|c| pieces(c)).sum().min(10_000);
    match ir.zone(z).shape { Shape::Slots(n) => total.min(n), _ => total }
}
```

A per-player zone has the bound of its declaration for every player, since all pieces of a component can be in one player's zone.

### 8.4 Collection bounds

`bound(S)` is an upper bound on the number of elements of a collection expression.

| Collection | Bound |
| --- | --- |
| `Elements(Z)` of a container zone, `Z.pieces` | `cap(Z)` |
| `Elements(Z)` of a spatial zone, `Z.cells` | The cell count: `W * H` for a grid, `3R² + 3R + 1` for a hex zone, the member count for a graph |
| `Elements(c)` of a cell of `Z`, `c.pieces` | `cap(Z)` |
| `EnumAll(E)` | The member count of `E` |
| `players` | `pmax` |
| `others(p)` | `pmax - 1` |
| `Range(lo, hi)` | `max(0, hi.hi - lo.lo + 1)`, or `Unbounded` when either bound is `TOP` |
| `ListLit` with `n` items | `n` |
| `Filter(S, _)`, `sort_by(S, _)`, `values(S, _)`, `distinct(S)`, `groups(S)`, `group_of(c, S)` | `bound(S)` |
| `concat(a, b, ...)` | The sum of the bounds of the arguments |
| `neighbors(S)` | The cell count of the zone |
| `between(a, b)` | `max(W, H) - 2` on a grid, `2R - 1` on a hex zone |
| `subsets(S, lo..hi)` | `Σ C(n, k)` for `k` from `max(0, lo.lo)` to `min(n, hi.hi)`, with `n = bound(S)` |
| `bags(S, lo..hi)` | `Σ C(n + k - 1, k)` for `k` from `max(0, lo.lo)` to `hi.hi`, with `n = bound(S)`, the number of multisets. `Unbounded` when `hi` is `TOP`. |
| `adjacent(c)` | 4 on a grid, 6 on a hex zone, 3 for a corner, 4 for a side, the largest node degree on a graph |
| `corners(x)`, `sides(x)` | 6 |
| `Z.corners`, `Z.sides` | `6(R + 1)²` and `3(R + 1)(3R + 2)` for radius `R` |
| `lines(z, n)` | The exact line count when `n` is a constant, otherwise `4 * cells` on a grid and `3 * cells` on a hex zone |
| A variable of type `set of T` | The cardinality of `T`: 2 for `bool`, the member count of an enum, `b - a + 1` for `a..b`, `pmax` for `Player`, `pieces` summed over the components of a piece type, the cell count for a cell type |
| A variable of type `list of T` | `Unbounded` |
| `m.count` for a map `Map(K, V)` | The cardinality of `K` |
| `random n from S` | `min(iv(n).hi, bound(S))` |
| `roll n dK` | `iv(n).hi` |
| An ask answer of `pick a..b`, `pick up to n`, or `pick order` | `bound(from)` |
| A `let` binder, `C if c else D`, `Call(f, args)` | The bound of the value, the larger of both, the bound of the body |

`Unbounded` absorbs in sums and products, and counts as past every budget ([section 8.5](#85-decision-bounds-w0304)). `Finite` arithmetic saturates at `u64::MAX`.

`low(S)` is a lower bound on the number of elements of a collection expression. The interval of `.count` and facts 2 and 3 of [section 9.9](#99-observable-facts-w0804) use it.

| Collection | Lower bound |
| --- | --- |
| `Elements(Z)` of a container zone, `Z.pieces` | `fill(Z)` |
| `Elements(Z)` of a spatial zone, `Z.cells` | The cell count |
| `EnumAll(E)` | The member count of `E` |
| `players`, `others(p)` | `pmin`, `pmin - 1` |
| `Range(lo, hi)` | `max(0, hi.lo - lo.hi + 1)` |
| `ListLit` with `n` items | `n` as a list, `min(n, 1)` as a set |
| `Filter(S, P)` when `covers(S, P)` holds ([section 9.9](#99-observable-facts-w0804)) | `min(1, low(S))` |
| `sort_by(S, _)`, `values(S, _)` | `low(S)` |
| `distinct(S)` | `min(1, low(S))` |
| `concat(a, b, ...)` | The sum of the lower bounds of the arguments |
| A `let` binder, `C if c else D`, `Call(f, args)` | The lower bound of the value, the smaller of both, the lower bound of the body |
| Anything else | 0 |

`fill(Z)` is 0 when any statement can take a piece out of `Z`, which is when the raise set of any body, `setup` included, holds `leave Z` ([section 6.1](#61-raise-sets)). Otherwise the pieces that `setup` puts into `Z` stay there. `fill(Z)` is then the sum over the `Put` nodes with destination `Z` that sit in the `setup` block inside `for each` loops only, of `iv(n).lo` times the product of `low(S)` over the enclosing loops. For a per-player zone, only a destination `p.Z` inside `for each p in players` counts, and that loop adds no factor. Any other zone has `fill(Z) = 0`.

### 8.5 Decision bounds (W0304)

The move tree of [SPEC.md section 13.1](SPEC.md#131-the-move-tree) has a root, one node per action, and one node per partial argument tuple. For an action `A` with parameters bounded by `n1, ..., nk`:

```text
leaves(A) = n1 * n2 * ... * nk              (1 when k = 0)
nodes(A)  = 1 + n1 + n1*n2 + ... + n1*...*nk
```

Each `ni` is `bound(Di)`, with the earlier parameters bound to their intervals and origins. The checker computes three kinds of decision.

| Decision | Actions | `nodes` |
| --- | --- | --- |
| Each `Turns` or `Turn` node | Its `allow` and `free` lists, or every turn action without `allow` | `1 + Σ nodes(A)` |
| Each `Simultaneous` node without `per`, per participant | Its action list | `1 + Σ nodes(A)` |
| Each `Simultaneous` node with `per E`, per participant | Its action list | `1 + bound(E) * (1 + Σ rest(A))` |
| Each `Ask` with `n = bound(from)`, and for an `Ask` with `each`, per asked player | None | `1 + Σ C(n, k)` over the allowed counts `k`: `{1}` for `one`, `[iv(N).lo, iv(N).hi]` for `exact`, `[lo.lo, hi.hi]` for `range`, `[0, N.hi]` for `up_to`, each clipped to `[0, n]`. For `order`: `1 + Σ n! / (n - k)!` for `k` from 1 to `n`, one node per partial order |

A `per` node has one element node per element and, below it, one subtree per action with the first argument fixed ([SPEC.md section 13.1](SPEC.md#131-the-move-tree)). So `rest(A) = 1 + n2 + n2*n3 + ... + n2*...*nk`, the action node and the partial tuples after the element, and `rest(A) = 1` for an action with one parameter. The tree grows with the sum over the elements. For example, `simultaneous hold_unit, move_unit, support_unit per units(it)` in `diplomacy_orders.kmj` has `1 + 1 + 15 + 211 = 228` nodes per element, with 14 provinces.

When `nodes` exceeds the move budget of 50,000 ([SPEC.md section 18](SPEC.md#18-limits)), the checker warns `W0304` at the decision. An `Unbounded` factor makes `nodes` `Unbounded`, which exceeds the budget, so the checker warns too. The message then names the unbounded domain or `from` instead of a count. A component with a `Put` outside `setup` has `pieces(C) = 10,000` ([section 8.3](#83-piece-counts)), so a domain over a zone of it can pass the budget even when the game never makes that many pieces. The message gives `nodes` and `Σ leaves`, and names the action or the ask with the largest share. The budget counts move tree nodes, not legal moves ([SPEC.md section 18](SPEC.md#18-limits)). An `Ask` with `each` has one decision per asked player, with the binder of `each` bound to `S`. Its bound is the bound of one asked player, which is the largest over `S`, because each player receives only their own tree.

### 8.6 Worked examples

**`gem_market.kmj`.** Setup puts `4 × 5 = 20` gems and `4 × 4 = 16` orders, all directly in `setup`. So `pieces(Gem) = 20`, `pieces(Order) = 16`, `cap(hand) = 16`, `cap(vault) = 20`, and `cap(market) = min(4, 20) = 4`. The `turns` node has no `allow`, so it allows `play` and `swap`.

| Action | Bound | `nodes(A)` |
| --- | --- | --- |
| `play(o in current.hand where ...)` | `bound = cap(hand) = 16` | 17 |
| `swap(cards in subsets(current.hand, 1..2))` | `C(16, 1) + C(16, 2) = 136` | 137 |

The turn decision has `1 + 17 + 137 = 155` nodes and 152 legal moves at most. The asks have `1 + 4` nodes (`play.gem`), `1 + 3` (`play.victim`), `1 + 20` (`play.loot`), `1 + 16` (`play.spare`), and `1 + 2` (`set_bonus.bonus`). No `W0304`. No `W0205` either. `coins` has type `int`, so its stores cannot clamp. The range-typed stores are the field values of `put Gem(...)` in `setup`, with `v` over `1..5`. `cost: v` has the interval `[1, 5]`, inside `1..5`. `points: (v + 1) // 2` has `[2, 6] // [2, 2] = [1, 3]`, inside `1..3`.

**`sealed_bids.kmj`.** `coins` and `bid` have type `0..20`. The domain `0..current.coins` of `bid` has the bound `max(0, 20 - 0 + 1) = 21`, so each participant's simultaneous decision has `1 + (1 + 21) = 23` nodes, and the game has no `W0304`. The game has one `W0205`, at `set buyer.coins -= top` on line 46. `top` is `max_of(players, .bid)`, with the interval `[0, 20]` of `.bid`. So the stored value has `[0, 20] - [0, 20] = [-20, 20]`, which is not inside `0..20`. The message is "`buyer.coins -= top` can reach -20, and `coins` is `0..20`". The checker cannot prove that a bid never exceeds the buyer's coins, and a clamp there would do nothing. [SPEC.md section 19](SPEC.md#19-reference-examples) names this warning as expected. The other range stores fit: `set current.bid = amount` stores `[0, 20]`, and the initializers 15 and 0 are literals inside the range.

**`lead_and_follow.kmj`.** `pieces(Card) = 4 × 10 = 40`, so `play(c in current.hand where follows(c))` has `bound = 40`, and the turn decision has `1 + 41 = 42` nodes. `tricks` has type `int`, so `set taker.tricks += 1` cannot clamp, and the game has no `W0205`. A variant that adds `action discard(cards in subsets(current.hand, 1..4))` has `40 + 780 + 9,880 + 91,390 = 102,090` subsets. The turn decision then has `1 + 41 + 102,091 = 102,133` nodes, and the checker warns `W0304` at the `turns` node.

## 9. Information flow

Stage 10 enforces the option visibility rule ([SPEC.md section 14.6](SPEC.md#146-the-option-visibility-rule)) and finds the observable facts of `W0804` ([SPEC.md section 14.5](SPEC.md#145-decisions-in-projections)). It also checks functions called from views (`E0803`) and marks asks whose options are public.

### 9.1 Labels

A label says who may know a value.

| Label | Who may know the value |
| --- | --- |
| `Public` | Every player |
| `Owner(t)` | The player that the term `t` denotes |
| `Group(g)` | The players of the seat set `g` |
| `Secret` | No player that the checker can name |

A seat set `g` is the set `S` of a `shown to S` declaration with `owner` bound to an owner term, written `S[owner := t]` ([SPEC.md section 14.1](SPEC.md#141-zone-visibility)). `g ≡ h` holds when the two sets are alpha-equivalent ([section 9.9](#99-observable-facts-w0804)) and their owner terms are joined by `same_player`. `Owner(t)` is the same label as `Group([t])`.

The order is `Public ⊑ Owner(t) ⊑ Secret` and `Public ⊑ Group(g) ⊑ Secret`. The join `⊔` gives the more secret label. Two labels between `Public` and `Secret` join to that label when they are equal, and to `Secret` otherwise.

| `a ⊔ b` | `Public` | `Owner(u)` | `Group(h)` | `Secret` |
| --- | --- | --- | --- | --- |
| `Public` | `Public` | `Owner(u)` | `Group(h)` | `Secret` |
| `Owner(t)` | `Owner(t)` | `Owner(t)` when `t ≡ u`, otherwise `Secret` | `Owner(t)` when `h ≡ [t]`, otherwise `Secret` | `Secret` |
| `Group(g)` | `Group(g)` | `Owner(u)` when `g ≡ [u]`, otherwise `Secret` | `Group(g)` when `g ≡ h`, otherwise `Secret` | `Secret` |
| `Secret` | `Secret` | `Secret` | `Secret` | `Secret` |

```rust
fn visible_to(l: &Label, d: &Term) -> bool {
    match l {
        Label::Public => true,
        Label::Owner(t) => same_player(t, d),
        Label::Group(g) => member(d, g) == Tri::True,
        Label::Secret => false,
    }
}
```

`d` is the deciding player of a decision. A label is visible to every other player only when it is `Public`.

**Membership.** `member(d, g)` is `True`, `False`, or `Unknown`, and only `True` proves that `d` is in `g`. The checker inlines the calls in `g` and replaces `owner` with the owner term. Then it reads the form of `g`. `d ≡ e` below is `True` when `same_player(d, canon(e))` holds, `False` on a distinct fact `d ≠ canon(e)` ([section 9.2](#92-player-terms)), and `Unknown` otherwise.

| Form of `g` | `member(d, g)` |
| --- | --- |
| `players` | `True` |
| `others(e)` | `not (d ≡ e)` |
| `[e1, ..., en]` | `d ≡ e1 or ... or d ≡ en` |
| `S where P`, `S as x where P` | `member(d, S) and P`, with `d` as the subject or as `x` |
| Anything else | `Unknown` |

In `P`, `and`, `or`, and `not` follow three-valued logic. `.o == e` and `e == .o`, for a per-player option `o`, are `True` on a value fact `Opt(d, o) = e` and `False` on a value fact that gives `o` another constant. `.seat == k` and `.seat != k` compare when `d` is `Seat(i)`. `a != b` is `not (a == b)`. Every other condition is `Unknown`.

### 9.2 Player terms

A term is a player expression that the checker can compare. `canon(e)` turns an expression into a term, or into nothing.

| Expression | `canon` |
| --- | --- |
| `current` | `Current` |
| `Local(b)`, where `b` is a `let` binder whose value has a term | The term of the value |
| `Local(b)`, any other binder | `Binder(b)` |
| `players[i]` with an integer literal `i` | `Seat(i)` |
| `left_of(e)`, `right_of(e)` | `LeftOf(canon(e))`, `RightOf(canon(e))` |
| `x.f` for a face field or public field `f` of type `Player`, such as `owner` | `FieldOf(canon(x), f)` |
| In an option set only, outside the trial reads: a `VarRef`, a `PlayerVar`, or a variable field of type `Player` | `State(e)`, by structural equality |
| Anything else | Nothing |

`current` is fixed during one resolution, binders never change, and face fields never change. So these terms denote one player for the whole body. A variable can change between two statements of an effect, so `State` terms exist only while the checker evaluates an option set, where the state is fixed. The trial reads of an action with `after` belong to its option set, but the trial changes the state ([section 9.7](#97-the-option-rule-e0802)). So no trial read has a `State` term, and no fact on a `State` term holds in a trial read. A fact of `when` holds only for the state before the trial.

`same_player(t, u)` holds when `t` and `u` are equal, or when an equality fact joins them. The checker keeps equality facts in a union-find structure. A fact comes from a condition `a == b` where both sides have terms.

- In `a and b`, the facts of `a` hold in `b`.
- In a `Filter` predicate, the facts of the top-level conjuncts hold in the later conjuncts. They also hold for the parameter that the filter defines, in later parameters and in `when`.
- In `when`, the facts of each conjunct hold in the later conjuncts.
- In `if c:`, the facts of `c` hold in the first branch.

An expression without a term never equals anything. So `Owner` of such an expression fails every visibility test.

Two more kinds of fact hold in the same places. A distinct fact `t ≠ u` comes from a condition `a != b` where both sides have terms, and from a binder over `others(e)`, which gives `b ≠ canon(e)`. `Seat(i) ≠ Seat(j)` holds for `i ≠ j`. A value fact `Opt(t, o) = m` comes from a condition `t.o == m`, where `o` is a per-player option and `m` is a literal, an enum member, or another per-player option read. Terms that `same_player` joins share their facts.

**Guards.** A top-level conjunct of `when` that reads no parameter and has the label `Public` is a guard. The checker inlines the calls in it. Its facts hold in every domain, `where` filter, and conjunct of the action, also the ones before it. This is sound. When a guard is false, the action has no move whatever the hidden state, so its domains show nothing. When it is true, its facts hold.

### 9.3 Origins of pieces

The origin of a piece expression is the set of zone instances that the piece can be in when the expression is evaluated. A `ZoneInst` of a per-player zone carries the owner's term.

| Expression | Origin |
| --- | --- |
| `Elements(Z)`, `Z.pieces`, `Z.top`, `Z[i]` for a global zone | `{Z}` |
| The same for `PlayerZone(p, Z)` | `{(Z, canon(p))}` |
| `Elements(c)`, `c.pieces`, `c.top` for a cell of `Z` | The instance of `Z` |
| `Filter(S, _)`, `first`, `last`, `max_by`, `min_by`, `sort_by`, `random`, a `subsets` or `bags` element | The origin of `S` |
| A binder over `S`: `for each`, a parameter, a lambda, an ask answer | The origin of `S` |
| A `let` binder | The origin of its value, with the updates of [section 9.6](#96-knowledge-in-effect-bodies) in an effect body |
| `C if c else D`, a list literal | The union |
| The piece of an `enter` or `leave` pattern | The pattern's zone: `{Z}`, `{(Z, Binder(p))}`, or `Unknown` for `_` and a binder |
| A procedure parameter | The union over call sites, mapped by [section 9.6](#96-knowledge-in-effect-bodies) |
| Anything else, such as a variable of piece type | `Unknown` |

`Unknown` stands for every zone that can hold one of the piece's components, with an unknown owner for each per-player zone.

In an effect body, the origin of a binder follows the statements ([section 9.6](#96-knowledge-in-effect-bodies)). A read uses the origin at the point of the read, and so does a `reveal`.

### 9.4 Read labels

A read is a leaf of the IR that takes data from the state. Each read has a label. `x` is the piece or cell that the read starts from.

| Read | Label |
| --- | --- |
| A literal, an enum member, `EnumAll`, `players`, `player_count`, `current`, `turn_number`, `round_number`, `flow_done`, an option, a per-player option | `Public` |
| A `public` variable | `Public` |
| `PlayerVar(p, v)` for an `owner_only` variable `v` | `Owner(canon(p))` |
| `PlayerVar(p, v)` for a `shown to S` variable `v` | `Group(S[owner := canon(p)])`, or `Secret` when `S` reads `owner` and `p` has no term |
| A global `shown to S` variable | `Group(S)` |
| A `hidden` variable | `Secret` |
| `.count` or `.empty` of a zone or a cell, and `count(S)` or `any(S)` without a predicate when `S` is `Elements` of a zone or cell | `Public` |
| The elements of a `public`, `hidden`, `owner_only`, or `shown to` zone or cell: which pieces, in which order, as handles | `Public` |
| The elements of a `count_only` zone | `Secret` |
| `.top` of a stack, `z[i]` of slots, `.top` of a cell | As the elements of its zone |
| A public field or public variable field of `x` | `Public`, or `Secret` when the origin of `x` holds a `count_only` zone |
| `x is C`, `x.location`, `x.position` | `place(x)` |
| `a == b` or `a != b` where `a` and `b` are pieces | `place(a) ⊔ place(b)` |
| `x in S` or `x not in S` where `x` is a piece | `place(x) ⊔ label(S)` |
| A face field or variable field of `x` | `face(x)` |
| `x.owner == t` or `t == x.owner`, where `owner` is a face field and the origin of `x` is a global `owner_only` zone | `Owner(canon(t))` |
| A cell field of a cell of `Z` | `Public`, or `Secret` when `Z` is `count_only` ([SPEC.md section 14.1](SPEC.md#141-zone-visibility)) |
| An enum data field | `Public` |

`face(x)` is the join of `face_label(z, x)` over the origin of `x`. In an effect body, a `Local` uses its knowledge label instead ([section 9.6](#96-knowledge-in-effect-bodies)).

| Zone `z` | `face_label(z, x)` |
| --- | --- |
| `public` | `Public` |
| `owner_only`, per-player, with owner term `t` | `Owner(t)` |
| `owner_only`, per-player, owner unknown | `Secret` |
| `owner_only`, global | `Owner(FieldOf(canon(x), owner))` when `x` has a term, otherwise `Secret` |
| `shown to S`, per-player, with owner term `t` | `Group(S[owner := t])` |
| `shown to S`, global | `Group(S[owner := FieldOf(canon(x), owner)])` when `x` has a term |
| `shown to S`, owner unknown or `x` without a term | `Group(S)` when `S` does not read `owner`, otherwise `Secret` |
| `hidden`, `count_only` | `Secret` |

`place(x)` is the join of `face_label(z, x)` over the origin of `x` at the read. It is the visibility of the place of `x`: `Secret` for a `hidden` or `count_only` zone, `Owner(t)` for an `owner_only` zone, `Group(S)` for a `shown to S` zone, and `Public` for a `public` zone. A variable of piece type has the origin `Unknown`, so `place` joins over every zone that can hold its component. `place` never uses a knowledge label. A player who saw a face still cannot follow the piece through a shuffle or into a hidden container, because the piece gets a new handle there ([SEMANTICS.md section 11.3](SEMANTICS.md#113-handles)). The handles of a zone are `Public`, but the piece behind a handle is not. So `cut(x in deck where it == marked)` with a `hidden` deck is `E0802`. The same origin decides the `count_only` case of a public field.

The `x.owner == t` rule exists because a player sees their own pieces as ids and everyone else's as handles. So each player can tell whether a piece is theirs, even when `owner` is a face field.

The checker treats reveals as absent ([SPEC.md section 14.6](SPEC.md#146-the-option-visibility-rule)). A `reveal` statement changes no read label. Inside an effect body, a reveal to every player changes the knowledge label of a local ([section 9.6](#96-knowledge-in-effect-bodies)).

### 9.5 Propagation

The label of an expression is the join of the labels of its reads, with these rules for the nodes that are not leaves.

- A `Local(b)` has the value label of `b`. A binder over a collection `S` has the value label of the elements of `S`. A `let` binder has the label of its value. An ask answer follows [section 9.6](#96-knowledge-in-effect-bodies).
- A `Filter(S, Lambda(b, P))` has the label `elems(S) ⊔ label(P)`, where `b` has the value label `elems(S)` and the origin of `S`.
- A `BCall` with a lambda has the label `elems(S) ⊔ label(body)`, with the same binder rule.
- In `reduce(S, init as a, f)`, the accumulator `a` starts with the label of `init`. The label of the body of `f`, with `a` at the current label, is joined into it, and this repeats until the label of `a` does not change. A label only grows, and every chain of labels holds at most three: `Public`, one `Owner` or `Group` label, and `Secret` ([section 9.1](#91-labels)). So this takes at most three rounds. The call has the final label of `a` joined with `elems(S)`.
- `count(S)` and `any(S)` without a predicate on a filter have the label of the filter.
- `can_act(A, p)` has the label of `p` joined with the labels of every read in the option set of `A` ([section 9.7](#97-the-option-rule-e0802)), with `Current` read as the term of `p`.
- A `Call(f, args)` has the label of the body of `f` with each parameter bound to the abstract value of its argument, and each `let` binder of the body bound to the label of its value. The checker inlines the call. The call graph is acyclic, so inlining ends. It caches results by function and argument abstractions.
- A field or member read on `x` joins the value label of `x` with the read label of [section 9.4](#94-read-labels).

`elems(S)` is the label of which elements `S` holds. For a zone, it is the element label of [section 9.4](#94-read-labels). For any other expression, it is the label of the expression.

Every label also records its witness: the read that made it reach its level. A diagnostic points at the witness.

### 9.6 Knowledge in effect bodies

Effects may read anything ([SPEC.md section 14.6](SPEC.md#146-the-option-visibility-rule)). But an ask's options and the conditions on the way to an ask are evaluated inside effect bodies, so stage 10 tracks what each local reveals there.

For each binder `b` in an effect body, the checker keeps two labels: `val(b)`, for the value itself, and `know(b)`, for who knows the face fields of a piece value. It also keeps the origin of `b` ([section 9.3](#93-origins-of-pieces)). A forward pass over the statement tree updates all three.

| Statement | Update |
| --- | --- |
| A parameter or pattern binder | `val` from [section 9.5](#95-propagation). `know = face_label` over its origin. |
| `let x = e`, `for each x in S` | `val(x)` is the label of `e`, or `elems(S)`. `know(x)` is the face label over the origin. |
| `let x = ask P: pick ... from S` | `val(x)` is the label of the answer as the other players receive it: `ans(S)`, below. `know(x)` is the face label over the origin of `S`. |
| `let x = ask each p in Q: pick ... from S` | `val(x) = ans(S) ⊔ elems(Q)`, because the map also shows who was asked. `know(x)` is the face label over the origin of `S`, with `p` as `Binder(p)`. |
| `let x = roll ...` | `val(x) = Public` |
| `let x = random n from S` | `val(x) = Secret`, because the choice is not announced. `know(x)` is the face label over the origin of `S`. |
| `move X to D` | For each binder `b` whose value is `X`, or whose elements are the elements of `X`: the zone of `D` joins the origin of `b` ([section 9.3](#93-origins-of-pieces)) |
| `draw N from Z to D` | For each binder `b` whose origin holds `Z`: the zone of `D` joins the origin of `b` |
| `move X to D`, where the zone of `D` is `public` | For each binder `b` whose value is `X`, or whose elements are the elements of `X`: `know(b) = Public` |
| `reveal X to players`, where the origin of `X` at the reveal holds no `count_only` zone | The same. Every player has seen the face ([SPEC.md section 14.1](SPEC.md#141-zone-visibility)). The origin at the reveal holds the destinations of the earlier moves of `X` in the body, so `reveal c to players` after `move c to vault`, with a `count_only` vault, makes nothing known. |
| `If`, `Match` | Each branch starts from the incoming state. After the statement, each label is the join over the branches. A missing `else` counts as an empty branch. |
| `ForEach` | The body starts from the incoming state. After the loop, each label is the join of the incoming state and the body's end state. |
| `CallProc` | No change in the caller |

Every viewer receives the record of an answer, with each chosen element projected for that viewer ([SPEC.md section 14.5](SPEC.md#145-decisions-in-projections)). So the value of an answer is as visible as the chosen elements are to a player who is not the asked one. `ans(S)` is `Public` when the elements of `S` are enum members, integers, booleans, or players, because [section 9.7](#97-the-option-rule-e0802) requires the values of such an ask to be `Public`. For pieces, `ans(S)` is the join over the origin of `S` of the element label of each zone in [section 9.4](#94-read-labels): `Public` for a `public`, `hidden`, `owner_only`, or `shown to` zone, where the others see the chosen piece as an id or a handle, and `Secret` for a `count_only` zone. The face of a chosen piece stays as visible as its zone makes it, so `know(x)` does not change with the answer. An automatic answer goes to the asked player only ([SPEC.md section 7.1](SPEC.md#71-ask)), but it happens only when the options are public, so every player can compute it, and the same `val` holds.

The origin of a binder only grows, so `place` never becomes more visible in a body. A `shuffle Z` changes no origin, because `place` gives `Z` the same label before and after the shuffle.

Face fields never change, and what a player has seen stays known. So a move to a public zone makes the face public for the rest of the body, even if a trigger or a later statement moves the piece again. Variable fields can change, so a variable field read on a local in an effect body uses the face label over `Unknown`.

A procedure parameter takes the join over the call sites. A label crosses the call by this map: `Public` stays `Public`. `Owner(t)` becomes `Owner(Binder(q))` when the argument for parameter `q` has the term `t`, and `Secret` otherwise. `Group(g)` maps its owner term in the same way, and a group without an owner term stays as it is. `Secret` stays `Secret`. The checker visits procedures in topological order, callers first.

### 9.7 The option rule (E0802)

Each decision has a deciding player `d` and an option set.

| Decision | `d` | Option set |
| --- | --- | --- |
| A turn action | `Current` | The domain of each parameter, with its `where`, `when`, and the trial reads of `after` |
| A simultaneous action | `Current` | The same |
| A simultaneous action in a `per` node | `Current` | The same, and the reads of `E`, with the subject as `Current` |
| An ask | `canon(P)` of `ask P` | `from` and the count expressions |
| An `ask each p in S` | `Binder(p)`, the canon of its `player` | The same, once for every player of `S` |

The trial reads of an action with `after` are every read of `after`, of the body, of the procedures and functions they call, and of the `when` and the body of each trigger that the body can start ([section 6.2](#62-matching)). Nobody sees a trial, so these reads take the labels of [section 9.4](#94-read-labels), and no statement of the trial changes a knowledge label of [section 9.6](#96-knowledge-in-effect-bodies). A move to a public zone in the body makes no face public. In every trial read, the origin of a piece in a zone `Z` also holds every origin zone of the pieces that a `move` or `draw` in the trial can bring to `Z` ([section 9.3](#93-origins-of-pieces)). So a piece keeps the face label of its place before the trial in the body, in the procedures and triggers, and in `after`, and the trial cannot read the top of a hidden deck by drawing it. A trial read has no `State` term ([section 9.2](#92-player-terms)), because a `set` in the trial can change the variable after `when` tested it. `trial(A)` is the join of the labels of the trial reads.

For each decision, the checker walks every read in the option set, including reads inside called functions. A read whose label `l` fails `visible_to(l, d)` is `E0802`.

**Scalar answers.** Every viewer receives the answer of an ask as itself when the elements of its `from` expression `S` are enum members, integers, booleans, players, or lists of these ([section 9.6](#96-knowledge-in-effect-bodies)). For such an ask, the checker also requires `Public` for `vals(S)` and for each read of the count expressions. A label other than `Public` there is `E0802`, even when `d` can see it. `vals(S)` is the label of the values that the answer can hold: the label of `S` with the predicate of a top-level `Filter` left out. For a `let` binder, it is `vals` of the value. The predicate decides only which values the asked player may choose, and the choice is theirs to show. With `pick order`, the answer holds every option, so `vals(S)` is the label of the whole `S`. An ask whose elements are pieces keeps the test of `d`, because other viewers receive a chosen piece as a handle or a token. So `ask current: pick order from current.codes` with an `owner_only` `codes` is `E0802`, and the trade reply of `catan.kmj` below has `vals = Public`.

One diagnostic per decision points at the first read that fails in source order. The primary span is the expression that decides the label: the zone expression for a face field, such as `p.hand`, or the variable for a variable read. The label text says why.

| Cause | Label text |
| --- | --- |
| Face field from a per-player `owner_only` zone, owner not `d` | "`p.hand` is `owner_only` and `p` is not `current`" |
| Face field from a `hidden` or `count_only` zone | "`deck` is `hidden`" |
| Elements of a `count_only` zone | "`won` is `count_only`, so only its count is visible" |
| A comparison, `in`, `.location`, `.position`, or `is` of a piece whose place `d` cannot see | "`deck` is `hidden`, so which piece `it` is stays hidden" |
| An `owner_only` variable of another player | "`p.coins` is `owner_only` and `p` is not `current`" |
| A `hidden` variable | "`v` is `hidden`" |
| A local from `random` | "`x` comes from `random`, whose choice nobody sees" |
| A value of a scalar ask that is not `Public` | "every player receives the answer, and `current.codes` is `owner_only`" |
| Face field from a `shown to` zone, `d` not proved in the set | "`p.hand` is shown to `others(owner)`, and `current` may be its owner" |
| A `shown to` variable, `d` not proved in the set | "`code` is shown to `players where .team == red`, and `current` may not be in it" |

The note says that the highlight of the action or ask would show the value to `d`. The help suggests a domain that does not test the hidden value, with the test moved into `do`.

The trade reply of `catan.kmj` is `ask each p in others(current): pick 1 from Reply where it == decline or holds(p, get)`. Inside `holds`, the read `.kind` on the `owner_only` zone `p.hand` has the label `Owner(Binder(p))`, and `d` is `Binder(p)`, so the ask has no `E0802`.

The clue of `hanabi.kmj` is `hint_color(p in others(current), c in Color where any(p.hand, .color == c))`. The hands are `shown to others(owner)`, so `.color` on an element of `p.hand` has the label `Group(others(Binder(p)))`. The binder over `others(current)` gives the distinct fact `Binder(p) ≠ Current`, so `member(Current, others(Binder(p)))` is `True`, and the action has no `E0802`.

An ask's options are evaluated with the knowledge state of [section 9.6](#96-knowledge-in-effect-bodies) at the ask. So `let c = first(current.hand)` followed by `ask left_of(current): pick 1 from market where .color == c.color` is `E0802`, and the same ask after `move c to discard` with a public `discard` is valid.

### 9.8 Public options

When the option set of an ask has a label of `Public`, the checker sets `"public_options": true` on the `Ask` node. Without it, the field is absent. For an `Ask` with `each`, the label is taken for the deciding player `Binder(p)`, as in [section 9.7](#97-the-option-rule-e0802). The engine may answer an ask automatically only when the flag is set and exactly one answer exists ([SPEC.md section 7.1](SPEC.md#71-ask)). [ir-schema.md section 7.2](ir-schema.md#72-ask) defines the field. In check mode, the checker writes the field itself and ignores a value that a tool wrote.

The elements of a `hidden`, `owner_only`, or `shown to` zone are `Public`, because every player sees their count and their handles. So `pick 1 from current.hand` has public options, and an automatic answer for a one-card hand shows nothing new.

### 9.9 Observable facts (W0804)

Every player can see six facts ([SPEC.md section 14.5](SPEC.md#145-decisions-in-projections), [section 17](SPEC.md#17-static-checks-and-error-messages)). The checker warns `W0804` when one of them can depend on a label other than `Public`.

**Fact 1: an ask happens.** For each `Ask`, the checker computes:

```text
W(ask) = base(body) ⊔ path(ask) ⊔ label(P)
```

`label(P)` is the label of the asked player, because every player sees whom the engine waits for. For an `Ask` with `each`, `label(P)` is `elems(S)`, because every player sees who is asked. So `ask each p in players where .hand.count > 7` has `Public` here. `path(ask)` is the join of the labels of the conditions on the way to the ask in its body: each enclosing `If` condition, the conditions of the earlier branches of that `If`, each enclosing `Match` subject, and `elems(S)` of each enclosing `ForEach`. The knowledge state of [section 9.6](#96-knowledge-in-effect-bodies) applies at each condition.

| Body | `base(body)` |
| --- | --- |
| Turn action, simultaneous action, flow `do` | `Public`. Every player sees that the move or the block runs. |
| Trigger | `label(when)`. Every player sees the event, as a handle or a count change at least ([SPEC.md section 14.4](SPEC.md#144-events-and-log-in-projections)). A `revealed` event reaches every viewer too ([SPEC.md section 14.1](SPEC.md#141-zone-visibility)). |
| Procedure | The join over its call sites of the mapped `W(call site)`, computed as for an ask |

When `W(ask)` is not `Public`, the checker warns at the ask, with the witness read in a note.

**Fact 2: a turn ends for lack of a legal move.** For each `Turns` or `Turn` node, the checker builds a formula `NoMove` for its allowed actions and warns at the node when the label of `NoMove` is not `Public`. **Fact 3: a player is left out of a simultaneous node.** For each `Simultaneous` node, the checker builds `NoMove` for its action list with `current` as the participant, and warns at the node in the same way. In a `per` node, a participant is left out, or an element is dropped from a sheet, when `E` is empty or when `NoMove(A, e)` holds for every listed `A`. `NoMove(A, e)`, with the first argument fixed to the element, is `no_move` of `A` without its first parameter, plus the atom `Opaque(label(D1))` for the first domain `D1`, which the element can fail. The checker warns at the node unless the labels of `E.count`, `elems(E)`, and the conjunction of `NoMove(A, e)` are all `Public`.

`NoMove(A)` is a disjunction of atoms. An atom is `Empty(S)`, with `S` a canonical collection expression, or `Opaque(l)`, with a label `l`.

```rust
fn no_move(a: &Action) -> Vec<Atom> {
    if a.params.is_empty() {
        return a.when.iter().map(|w| Atom::Opaque(label(w))).collect(); // empty: always has a move
    }
    let mut atoms = empty_atoms(&a.params[0].domain);
    let rest = a.params[1..].iter().map(|p| domain_label(a, p))   // label(&p.domain), or the enum cover below
        .chain(a.when.iter().map(label))
        .fold(Label::Public, join);
    if a.params.len() > 1 || a.when.is_some() {
        atoms.push(Atom::Opaque(join(rest, elems(&a.params[0].domain))));
    }
    atoms
}

fn empty_atoms(d: &Expr) -> Vec<Atom> {
    match d {
        d if low(d) >= 1 => vec![],                                     // never empty (section 8.4)
        Filter(s, pred) if covers(s, pred) => vec![Atom::Empty(canon_coll(s))],
        Filter(s, pred) => { let mut v = empty_atoms(s); v.push(Atom::Opaque(label_over(s, pred))); v }
        Subsets(s, Range(IntLit(1), _)) => empty_atoms(s),
        Subsets(_, Range(IntLit(0), _)) => vec![],                       // [] is always a value
        Subsets(s, Range(lo, hi)) => vec![Atom::Opaque(join(elems(s), join(label(lo), label(hi))))],
        Bags(s, Range(IntLit(1), _)) => empty_atoms(s),
        Bags(_, Range(IntLit(0), _)) => vec![],                          // [] is always a value
        Bags(s, Range(lo, hi)) => vec![Atom::Opaque(join(elems(s), join(label(lo), label(hi))))],
        Range(lo, hi) => vec![Atom::Opaque(join(label(lo), label(hi)))],
        EnumAll(_) | Name(players) => vec![],                           // never empty
        s => vec![Atom::Empty(canon_coll(s))],
    }
}
```

**The enum cover.** A later parameter `x in D where any(S, .f == x)`, where `S` does not read `x` and `D` lists every value of the type of `f`, is nonempty exactly when `S` is nonempty. `D` lists every value when it is `EnumAll` of the enum type of `f`, or a literal range equal to the range type of `f`. For such a parameter, `domain_label` is the join of `label(S.count)` and `elems` of each earlier domain. For any other parameter, it is `label(&p.domain)`. In `hanabi.kmj`, `hint_color` reads `.color` from `p.hand` in the domain of `c`, which is not `Public`. By the cover, the domain contributes `label(p.hand.count)`, which is `Public`, so the `turns` node has no `W0804`.

An action with `after` adds one more atom, `Opaque(trial(A))` ([section 9.7](#97-the-option-rule-e0802)), because a move can fail its trial. In chess, every trial read is public, so a stalemate gets no `W0804`.

An `Empty(S)` atom would be false whenever `low(S)` is at least 1 ([section 8.4](#84-collection-bounds)), so `empty_atoms` drops it, and an action whose first domain is never empty adds no atom for it. The label of `Empty(S)` is the label of `S.count`: `Public` for a zone or cell, `Public` for `others(p)`, and `elems(S)` otherwise. The label of a decision's `NoMove`, which is the conjunction of `NoMove(A)` over its actions, is computed in this order.

1. If some `NoMove(A)` has no atoms, the decision always has a move. The label is `Public`.
2. If every atom of every action is `Public`, the label is `Public`.
3. **Absorption.** If one action `A` has only `Empty` atoms, all `Public`, and every other action `B` has each atom of `A` among its own atoms, then the conjunction equals `NoMove(A)`, because `a ∧ (a ∨ r) = a`. The label is `Public`.
4. Otherwise, the label is the join of all atoms.

Atoms are equal when their collection expressions are alpha-equivalent: the same node kinds and fields, with binders matched in pairs.

**The cover lemma.** `covers(S, P)` holds when a nonempty `S` always has an element that satisfies `P`. The checker inlines the function calls in `P`, splits `P` into its top-level disjuncts, and looks for two of them:

- a disjunct `Q(x)`, where `x` is the filter's binder, and
- a disjunct `not any(S', Lambda(y, Q'))`, where `S'` is alpha-equivalent to `S`, `Q'` with `y` renamed to `x` is alpha-equivalent to `Q(x)`, and `x` does not appear in `S'`.

If some element satisfies `Q`, that element satisfies `P`. If none does, `not any(S', Q')` is true for every element. Either way the filter is not empty when `S` is not empty. The checker stops inlining at 1,000 IR nodes and then does not apply the lemma, which keeps the result sound.

**Fact 4: a flow condition.** The flow position is public: phase labels, turn order, round numbers, and the end of the game. The checker computes the label of each flow condition with the reads of [section 9.4](#94-read-labels) and warns at the condition when the label is not `Public`. The flow conditions are `repeat until C`, `turns ... until C`, `skip when P` for each player, and the condition of each `end when` clause. The flow expressions that are not conditions, `rounds N`, `repeat N`, `turns from E`, `turn E`, `actions: N`, and `simultaneous ... for S`, are checked the same way, because their values are as visible as a condition ([Q31](#132-settled-by-the-second-answers)). The outcome of an end clause, `winner E`, `rank by`, or `score E`, is not checked, because players see it only when the match is over.

**Fact 5: a simultaneous submission becomes void.** At the reveal every player sees each submission, and the engine logs each one that is void ([SPEC.md section 12.6](SPEC.md#126-simultaneous-resolution)). Whether a submission is void depends on its arguments, which every player sees at the reveal, and on the reads of the action's option set in the state at its resolution. For each `Simultaneous` node `N` and each action `A` that it lists, the checker computes `Void(A)` from the reads in the domains, the `where` filters, and `when` of `A`, with `current` as the submitter. The reads and labels are those of [section 9.7](#97-the-option-rule-e0802), including reads inside called functions.

The engine offers each participant only the moves that are legal in the state of the node, so every submission is legal when it is made ([SPEC.md section 12.6](SPEC.md#126-simultaneous-resolution)). It becomes void only when a read of its option set changes before its resolution. Between the reveal and the last resolution, only the bodies of the resolved submissions run, with what they call and start. So the checker collects `Writes(N)`, the places that these bodies can change:

- the variable or field that each `set` stores into, a field by its component or zone and its name,
- each zone family for which a raise set holds `enter`, `leave`, or `shuffled` ([section 6.1](#61-raise-sets)).

The bodies are those of the actions that `N` lists, the procedures they call, and each trigger that one of their raise sets, or `action_done`, can match ([section 6.2](#62-matching)). The checker adds triggers until no trigger is added. A read touches `Writes(N)` when it reads a variable or field in `Writes(N)`, the elements, count, or a cell of a zone in `Writes(N)`, or a field, `.location`, or `.position` of a piece whose origin holds such a zone ([section 9.3](#93-origins-of-pieces)).

When no read of `A` touches `Writes(N)`, no submission of `A` can become void, and `Void(A)` is `Public`. Otherwise `Void(A)` is the join of the labels of every read of `A`. For an action with `after`, the reads of `A` include its trial reads ([section 9.7](#97-the-option-rule-e0802)), because its trial runs again at the resolution. The join keeps the reads that do not touch `Writes(N)`, because a changed public read can combine with an unchanged hidden one. When `Void(A)` is not `Public`, the checker warns at the node, names `A`, and points at the witness read in a note.

For example, a per-player `var gold: int = 5, owner_only` and `simultaneous action buy(x in market where .cost <= current.gold)`, whose body moves `x` out of `market`, give `Void(buy) = Owner(Current)`, because of `current.gold`. The other players would learn from a void `buy` that the buyer could not pay, so the checker warns. In `sealed_bids.kmj`, the domain `0..current.coins` of `bid` reads only the public `coins`, so `Void(bid) = Public` and the node has no `W0804`. A node whose actions store only into variables that no listed action reads, raise no event, and start no trigger has `Public` for every `Void(A)`, and no `W0804`.

**Fact 6: a turn ends by `end turn`.** Every player sees when a turn ends. For each `EndTurn` statement, the checker computes `W(end turn) = base(body) ⊔ path(end turn)`, with `base` and `path` as in fact 1. No player is asked, so no player label joins. When `W(end turn)` is not `Public`, the checker warns at the statement, with the witness read in a note. For example, `if card.kind == assassin: end turn` warns when `card` is in a `hidden` zone. It does not warn after `reveal card to players`, because every player then knows the face ([section 9.6](#96-knowledge-in-effect-bodies)).

### 9.10 Functions called from views (E0803)

A view may call a rules function only when every read in it is public ([SPEC.md section 15.2](SPEC.md#152-view-scope)). For each `Call` in a view expression, the checker evaluates the body of the function with each parameter bound to a `Public` value of `Unknown` origin. A read with a label other than `Public` is `E0803`. A face field of a `shown to` zone has a `Group` label, so a function that reads one is `E0803`, even for a `me` in the set. The diagnostic points at the call and names the read in a note. A function that reads `current` is `E0301` from stage 8 instead ([section 7.4](#74-checks)). A function whose body calls `can_act`, directly or through another function, is `E0803`, with the call of `can_act` in the note, because a view cannot run the search on the full state ([section 2.5](#25-built-in-names-e0103)).

In `honeycomb.kmj`, `territory(p)` reads the cells of `board` and `.top?.owner`, which are public. So `Counter(territory(p))` is valid.

### 9.11 Worked examples

**The `peek` variant of [SPEC.md section 17](SPEC.md#17-static-checks-and-error-messages).** `action peek(p in others(current) where any(p.hand, .effect == thief))`, with `d = Current`.

| Read | Label | Visible to `current` |
| --- | --- | --- |
| The elements of `others(current)` | `Public` | Yes |
| The elements of `p.hand`, inside `any` | `Public` | Yes |
| `.effect` of an element of `p.hand`. The origin is `(hand, Binder(p))` and `hand` is `owner_only`. | `Owner(Binder(p))` | No. `Binder(p)` is not `Current`, and no fact joins them. |

The checker reports `E0802` at `p.hand`, with the label "`p.hand` is `owner_only` and `p` is not `current`".

**`play` in `gem_market.kmj`.** The domain is `current.hand where (o.effect != trade or can_trade()) and (o.effect != thief or can_rob())`.

| Read | Label |
| --- | --- |
| The elements of `current.hand` | `Public` |
| `o.effect`, origin `(hand, Current)` | `Owner(Current)` |
| Inside `can_trade()`: the elements of `market`, `.cost` from the public `market`, `current.coins` | `Public` |
| Inside `can_rob()`: the elements of `others(current)`, `.vault.count` | `Public` |

Every label is visible to `Current`, so `play` has no `E0802`. For fact 2, `NoMove(play)` is `Empty(current.hand) ∨ Opaque(Owner(Current))`, and `NoMove(swap)` is `Empty(current.hand)`, because `subsets(current.hand, 1..2)` starts at 1. Absorption applies with `A = swap`, so the label is `Public` and the `turns` node has no `W0804`.

**The `thief` asks in `play`.** The body starts with `move o to order_discard`. `order_discard` is a public stack, so `know(o)` becomes `Public`, and the `match o.effect` that follows has the label `Public`.

| Ask | `d` | Options | `W(ask)` | `public_options` |
| --- | --- | --- | --- | --- |
| `play.victim` | `Current` | `others(current) where .vault.count > 0`: `Public` | `Public ⊔ Public ⊔ label(current) = Public` | `true` |
| `play.loot` | `Binder(victim)` | `victim.vault`, the elements of a public zone: `Public` | `Public ⊔ Public ⊔ val(victim) = Public`, since the answer of `play.victim` is a player, so `val(victim) = ans(others(current) where ...) = Public` | `true` |

If the body ran `match o.effect` before the move, `know(o)` would still be `Owner(Current)`. Every ask in `play` would then get `W0804`, because the other players would learn the effect of a card they had not seen.

No ask of `play` follows a branch on an answer. `play.loot` depends on the answer of `play.victim` only through its asked player, and that answer is a player, which every viewer receives. `loot` is a gem of a public vault, and nothing after it asks. So `play.victim` and `play.loot` have no `W0804`.

**Branches on an answer.** Two variants of a turn action show where the answer rule warns.

| Body | Second ask | `path` | `W0804` |
| --- | --- | --- | --- |
| `let b = ask current: pick 1 from Bonus`, then `if b == cash:` | `ask left_of(current): pick 1 from market` | `val(b) = Public`, because an enum member reaches every viewer as itself | No |
| `let c = ask current: pick 1 from current.hand`, then `if c.effect == thief:` | The same | `know(c) = Owner(Current)`, because the others see `c` only as a handle | Yes |

In the second variant, the other players learn which handle `current` chose, but not its face. Whether the second ask happens would show them the face.

**`set_bonus` in `gem_market.kmj`.** The trigger is `on enter(g, p.vault)`. The origin of `g` is `(vault, Binder(p))`, a public zone, so `g.color` is `Public`. `p.claimed` is a public variable and `count(p.vault, ...)` reads a public zone. So `base = label(when) = Public`, the ask has no `W0804`, and `set_bonus.bonus` gets `public_options`.

**`play` in `lead_and_follow.kmj`.** The domain is `current.hand where follows(c)`. After inlining, `follows(c)` has three disjuncts: `leader.played.count == 0`, `c.suit == lead_card().suit`, and `not any(current.hand, .suit == lead_card().suit)`. The second and third match the cover lemma, with `S = current.hand`. So `NoMove(play) = Empty(current.hand)`, the label is `Public`, and the `turns` node has no `W0804`. Without the lemma, the suits in the hand would make the label `Owner(Current)`.

## 10. View checks

### 10.1 Views and extends (E0903, E0909)

[SPEC.md section 15.10](SPEC.md#1510-views-for-screen-sizes) defines `extends` and the view `when`.

- Two views with one name are `E0105`.
- `extends P` names a view (`E0102`). A view with `extends` declares a `layout` and nothing else. A missing layout, or a `look`, `on`, or `prompt` line, is `E0903`.
- `P` itself has no `extends` (`E0909`). That also rules out cycles.
- A view `when` reads only `width`, `height`, and literals, which operators may combine. Any other read, such as state, an option, `me`, or a function call, is `E0911`.
- `width` and `height` outside a view `when` are `E0102`.

The effective view of a child is the child's layout with the parent's looks, bindings, and prompts. The checks below run on effective views. A diagnostic in an inherited item points at the parent's line and names the child in a note.

### 10.2 Layout structure (E0901, E0906, E0907, E0908)

The checker resolves each layout node from the top.

1. A name with an argument list is a part call. It must name a built-in part or a custom part (`E0102`).
2. A name with children and no argument list is a slot when the parent is a container that declares slots. Only `Table` declares slots: `top`, `bottom`, `left`, `right`, and `center`. Every child of `Table` must be one of these slots. Any other child of `Table`, including a known part, is `E0901`, with the help listing the slots.
3. Outside `Table`, a name with children is a container (`Row`, `Column`, `Stack`, `Free`) or a part with children. `Row:` with children is the container. `Row(zone)` is the zone part and takes no children.
4. Children of a part are allowed only for `PlayerArea` ([builtin-parts.md section 4](builtin-parts.md#4-value-and-status-parts)). Children of any other part, custom parts included, are `E0906`.
5. `as NAME` names an instance. Two instances with one name in one layout are `E0908`, and so is `as` inside a layout `for each`, because it would name several instances.
6. A layout that can show more than one `Prompt` or more than one `ActionBar` at once is `E0907`. The two branches of one layout `if` may each hold one, and a layout `for each` may hold none ([Q32](#132-settled-by-the-second-answers)).

### 10.3 Part calls (E0905, E0912)

The props of a built-in part come from [builtin-parts.md](builtin-parts.md). The props of a custom part come from its declaration ([SPEC.md section 16.1](SPEC.md#161-declaration)).

- A part takes at most one positional argument, and it comes first. A positional argument to a part without one, including every custom part, is `E0905`.
- A named argument that is not a prop of the part is `E0905`. The help names the closest prop.
- A prop without a default that the call leaves out is `E0912`. Every prop of a custom part is required ([SPEC.md section 16.1](SPEC.md#161-declaration)).
- Each argument checks against the prop type ([section 10.5](#105-view-expressions)). A mismatch is `E0201`.
- A child of `Free` also accepts `x`, `y`, `w`, and `h` of type `int` ([SPEC.md section 15.3](SPEC.md#153-layout)). Outside `Free`, these are `E0905` unless the part declares them ([builtin-parts.md](builtin-parts.md#free)).

A custom part declaration is checked once. A prop name is neither a reserved keyword (`E0107`) nor a built-in name (`E0103`), by [sections 2.5](#25-built-in-names-e0103) and [2.6](#26-keywords-e0107). Prop and event parameter types are Komaji types, `text`, or `color` (`E0201`). `fallback` names a built-in part that takes no children (`E0201`), and its arguments read only props and literals (`E0102`).

### 10.4 Looks (E0910)

| Target | Rule |
| --- | --- |
| `look T as` | `T` is a component (`E0102`). The subject has type `Piece({T})`. Every field reads as its own type, because a face look draws only visible pieces. |
| `look T back as` | The same subject. A face field or variable field that is not public is `E0201`, with the label "only public fields can appear in a `back` look". |
| `look Cell of Z as` | `Z` is a spatial zone (`E0201`). The subject has type `Cell(Some(Z))`. |
| `look Corner of Z as`, `look Side of Z as` | `Z` is a hex zone that declares corners or sides (`E0201`). The subject has type `Corner(Z)` or `Side(Z)`. |

The template must draw the target, by the table in [builtin-parts.md section 6](builtin-parts.md#6-look-templates). A custom part can draw every target. A template that cannot draw the target is `E0910`, and so is a second look for one target in one effective view. The props follow [section 10.3](#103-part-calls-e0905-e0912).

### 10.5 View expressions

The checker types view expressions with the rules of [section 4](#4-typing-rules), with these changes ([SPEC.md section 15.2](SPEC.md#152-view-scope)).

- `me` has type `Player`. `current` has type `Opt(Player)`. `timer` has type `Timer`.
- The view members of `Player` are available ([section 4.5](#45-member-access)).
- A string literal has type `Str`. In a `text` or `display` position it checks as `Text`. A `{expr}` part makes an `Interp`, whose mode is `asset` when the prop type is `string` and `text` otherwise.
- An expression inside `{}` has type `Int`, `Bool`, an enum, or `Opt` of one of them ([SPEC.md section 3.6](SPEC.md#36-literals)). Any other type is `E0201`.
- A `display` prop accepts `Text`, `Int`, an enum, or `Opt` of one of them. A `color` prop accepts `Color` or a string literal. The string is `#rrggbb` or one of the theme color names of [builtin-parts.md section 1.2](builtin-parts.md#12-prop-types). Any other string is `E0201`. A conditional `a if c else b` is accepted by a prop when the prop accepts both `a` and `b`.
- The `group_by` prop of `Row` reads each piece of the row through the implicit subject, as a look does, and has type `Int`, `Bool`, or an enum. A field that is not public is `E0201`, as in a `back` look ([section 10.4](#104-looks-e0910)), because the row also groups handles.
- A call to a rules function is checked by [section 9.10](#910-functions-called-from-views-e0803). A call of `can_act` is `E0101` ([section 2.5](#25-built-in-names-e0103)).

**Fields that may be hidden from `me`.** For a field read `x.f` in a view, where `f` is a face field or a variable field that is not public, the checker computes `face(x)` with the origins of [section 9.3](#93-origins-of-pieces) and the facts of [section 9.2](#92-player-terms). When `face(x)` is not visible to `me`, the field reads as `Opt(T)`. A face look is the exception, as [section 10.4](#104-looks-e0910) says.

| Expression in a view | `face(x)` | Type of `.suit` |
| --- | --- | --- |
| `first(me.hand).suit` | `Owner(me)` | `Suit` |
| `first(p.hand).suit` with `p` from `for each p in others(me)` | `Owner(Binder(p))` | `Suit?` |
| `market[0]?.color` with a public `market` | `Public` | `Color?`, from `?.` only |
| `deck.top?.suit` with a hidden `deck` | `Secret` | `Suit?` |

Variables follow the same rule ([SPEC.md section 15.2](SPEC.md#152-view-scope)). `PlayerVar(p, v)` for an `owner_only` variable `v` reads as `Opt(T)` unless the term of `p` is `me`. A `shown to` variable reads as `Opt(T)` unless its `Group` label is visible to `me`. A `hidden` variable always reads as `Opt(T)`.

### 10.6 Gesture bindings and prompts (W0904)

| Item | Checks |
| --- | --- |
| `on G -> A(args)` | `A` is an action (`E0102`). There are at most as many arguments as parameters (`E0201`). Each argument checks against the element type of its parameter (`E0201`). |
| `tap x in S`, `drag a in S to b in T` | `S` and `T` are collections of pieces or cells, with zones coerced by `Elements` (`E0201`). `x`, `a`, and `b` get the element type. |
| `select xs in S, confirm TEXT` | As `tap`, and `xs` has type `List` of the element type. `TEXT` checks as `Text`. |
| `button TEXT` | `TEXT` checks as `Text`. |
| `inst.event(names)` | `inst` names an instance of a custom part in the layout of the declaring view (`E0102`). `event` is an event of that part (`E0102`). The names match the event parameters in number (`E0201`) and take their types. |
| `prompt for A: TEXT` | `A` is an action (`E0102`). `TEXT` checks as `Text`. |
| `prompt for O.N: TEXT` | `O.N` is an ask full name (`E0102`). |

In an effective child view, an inherited `inst.event` binding whose instance is not in the child layout is `W0904` ([SPEC.md section 15.10](SPEC.md#1510-views-for-screen-sizes)). The binding is then inactive in that view, and [section 11.3](#113-unreachable-actions-w0902) treats the action as unbound.

### 10.7 Display table

Stage 11 builds a display table for each effective view. [Section 11.3](#113-unreachable-actions-w0902) uses it. For each zone declaration, the table says whether a part displays elements of the zone, and for a per-player zone, for which players: `Me`, `Others`, or both.

| Layout node | Displays |
| --- | --- |
| `Grid`, `HexGrid`, `Graph` of `Z` | The cells and pieces of `Z`, with the corners and sides of a hex zone |
| `Hand`, `Row` of `Z` | The pieces of `Z` |
| `Deck`, `Pile` of `Z` | The top piece of `Z`, which counts as displaying `Z` |
| `Card(e)` | The origin zones of `e` |
| `PlayerArea(p)` | The player `p`, for the options of an ask over players ([builtin-parts.md](builtin-parts.md#playerarea)) |
| `PlayerArea(p)` without children | The generated parts of `p`'s per-player zones ([SPEC.md section 15.9](SPEC.md#159-generated-ui)) |
| A view without a layout | The generated layout of [SPEC.md section 15.9](SPEC.md#159-generated-ui) |
| Any part of a `count_only` zone | Nothing |

The player of a per-player zone expression is classified by its term. `me` is `Me`. A binder of `for each p in others(me)` is `Others`. A binder of `for each p in players` is both. Any other player expression displays nothing that the table can record.

## 11. Reachability

### 11.1 Unfinished flows (W0701)

The checker warns `W0701` when the flow can finish while no end clause holds ([SPEC.md section 11](SPEC.md#11-end-conditions)). It computes a formula `F` that holds when the flow finishes, from the last node of the flow.

| Last node | `F` |
| --- | --- |
| `repeat until C` | `C` |
| `turns ... until C` without `once` | `C ∨ NoMoveAll`, where `NoMoveAll` is the no-move formula of the node |
| `turns` without `until` and without `once` | `NoMoveAll` |
| `phase` | `F` of its last child |
| Anything else | `true` |

A clause with `after` or with `reads_current` is never checked at the finish, because no phase finishes there and no turn runs ([SPEC.md section 11](SPEC.md#11-end-conditions)). So only the other clauses count. The checker puts `C` in negation normal form and splits it into its top-level disjuncts. Each disjunct is a case of `F`, so `repeat until A or B` has the cases `A` and `B`. An end clause `E` holds at a case `D` when its condition, in negation normal form, has a top-level disjunct that is `flow_done` or `true`, or that is alpha-equivalent to `D` or to the whole `C`. So `end when A` and `end when B` together match `repeat until A or B`, and so does one `end when A or B`. For `NoMoveAll`, the checker also accepts this pattern: the node allows exactly one action, the action has one parameter, no `when`, and the domain `Z where P` with `Z` an expression that does not read `current`, and `E` has a disjunct `all(Z, ¬P)` or `not any(Z, P)` after negation normal form. `F` with several cases, such as `C ∨ NoMoveAll`, needs a clause that holds at each case. When no clause holds at the finish, the checker warns at the `flow` line and names the formula it could not match.

In `tic_tac_toe.kmj`, `place(c in board where .empty)` and `end when all(board, not .empty): draw` match the pattern. In `honeycomb.kmj`, `not (.empty and not .blocked)` normalizes to `not .empty or .blocked`, which matches `end when all(board, not .empty or .blocked)`. `gem_market.kmj` has two allowed actions, so the pattern does not apply. Its clause `end when flow_done` holds at the finish, so the game has no `W0701`.

### 11.2 Actions never allowed (W0702)

A turn action is allowed when some `Turns` or `Turn` node lists it in `allow` or `free`, or some such node has no `allow`. A simultaneous action is allowed when some `Simultaneous` node lists it. Any other action is `W0702` at its name. The note lists the `turns` and `simultaneous` nodes with their lines, as in the sample of [SPEC.md section 17](SPEC.md#17-static-checks-and-error-messages).

### 11.3 Unreachable actions (W0902)

For each effective view and each allowed action `A`, the checker decides whether the player can invoke `A` ([SPEC.md section 15.9](SPEC.md#159-generated-ui)).

1. **Bound.** `A` is reached when the view has an active binding to `A` whose gesture can fire and whose missing parameters can be prompted. A `tap`, `drag`, or `select` can fire when the display table displays each source zone. A `button` can always fire. An `inst.event` binding can fire when the instance exists.
2. **Generated.** When the view has no binding to `A`, the generated binding reaches `A` when every parameter can be prompted.
3. **Inactive.** When every binding to `A` is inactive, as after `W0904`, step 2 applies.

A parameter can be prompted when its element type is an enum, `Player`, `Int`, or `Bool`, because the prompt shows such options as buttons, or an integer range as a slider ([SPEC.md section 15.6](SPEC.md#156-highlighting-and-blocking)). A parameter of pieces, cells, or lists of them can be prompted when the display table displays its source zone. The source zone is the zone under `Filter`, `sort_by`, `subsets`, `bags`, and `Elements`, with `current` read as `Me`, since the deciding player of a turn or simultaneous action is the viewer. When the domain has no source zone, the checker treats the parameter as promptable, because it cannot tell. In a `per` node, the first parameter of a listed action needs no prompt, because the element fixes it ([SPEC.md section 15.5](SPEC.md#155-gesture-bindings)).

When `A` is not reached, the checker warns `W0902` at the action, and names the view and the zone that no part displays.

## 12. Error codes

This table lists every code of [SPEC.md section 17](SPEC.md#17-static-checks-and-error-messages), in the same order and with the same wording. The stage column refers to [section 1.1](#11-stages).

| Code | Stage | Check | Section |
| --- | --- | --- | --- |
| `E0001` | 1 | A lexical error, such as a tab in indentation or an unclosed string. | [1.1](#11-stages) |
| `E0002` | 2 | A syntax error. | [1.1](#11-stages) |
| `E0003` | 5 | An IR document does not match the schema, or a recorded type differs from the computed one. | [4.3](#43-bidirectional-checking-and-coercions) |
| `E0004` | 2, 5 | The header or the file structure is wrong: a missing or unknown header key, a bad value, no `flow` or two, or two `setup` blocks. | [4.10](#410-declarations) |
| `E0101` | 3 | `rules` names something that only views can see, or a view calls `can_act`, which only rules can call. | [2.3](#23-lookup-of-a-bare-name) |
| `E0102` | 3, 5, 11 | A name is unknown. | [2.3](#23-lookup-of-a-bare-name) |
| `E0103` | 3 | A declaration shadows a built-in name. A per-player variable, zone, or option, a component field, or a cell field has the name of a built-in member of its owner, such as `seat`, `location`, or `top`. A custom part prop has a built-in name. | [2.5](#25-built-in-names-e0103) |
| `W0106` | 3 | An identifier mixes scripts. | [2.11](#211-mixed-scripts-w0106) |
| `E0104` | 3 | A bare enum member name is ambiguous, or an enum member has the name of a declaration in the `rules` namespace. | [2.7](#27-enum-members-e0104) |
| `E0105` | 3, 5 | Two declarations in one namespace have the same name. | [2.1](#21-namespaces) |
| `E0107` | 2, 3 | A reserved keyword is used as a name that expressions or statements refer to. | [2.6](#26-keywords-e0107) |
| `E0108` | 3 | Two asks have the same full name. | [2.9](#29-asks-e0108-e0601) |
| `E0109` | 6 | A variable initializer reads a variable declared after it, directly or through a function. | [5.3](#53-initializer-order-e0109) |
| `E0110` | 3 | A local name hides another local name, a `rules` declaration, or an enum member. | [2.8](#28-local-scopes-e0110) |
| `E0201` | 5, 11 | A type mismatch, including `.` on an optional value. | [4](#4-typing-rules) |
| `E0202` | 4 | `.name` or `it` is used where no subject exists. | [3.1](#31-implicit-subject) |
| `E0203` | 5 | A `match` does not cover every member. | [4.8](#48-statements) |
| `E0204` | 5 | A literal is outside the range type it is stored into. | [4.9](#49-range-entry) |
| `E0206` | 4 | `as` is written outside the collection argument of a built-in with per-element arguments, outside the source of a `where`, and outside the start value of `reduce`, or on the filter of an action domain, or the start value of `reduce` has no `as`. | [3.1](#31-implicit-subject) |
| `E0207` | 5 | A value that must be constant reads state or calls a function: enum data, a field default, or an option default. | [4.10](#410-declarations) |
| `E0208` | 5 | The target of `set` is not a place that can be set, such as an option, a face field, a local name, or a list element. | [4.8](#48-statements) |
| `E0209` | 5 | Two `match` cases name the same member. | [4.8](#48-statements) |
| `E0210` | 5 | A constant expression faults when the checker evaluates it, such as `1 // 0` in enum data. | [4.10](#410-declarations) |
| `W0205` | 9 | A store into a range-typed place can clamp. | [8.2](#82-range-stores-w0205) |
| `E0301` | 8 | `current` is used where no player is current. | [7.4](#74-checks) |
| `E0302` | 5 | An action parameter has no finite domain. | [4.10](#410-declarations) |
| `E0303` | 5 | A simultaneous action is in `allow` or `free`, or a turn action is in a `simultaneous` node. | [4.10](#410-declarations) |
| `E0305` | 8 | `end turn` can run where no turn is running. | [7.4](#74-checks) |
| `E0306` | 8 | The trial of an action with `after` can ask, roll, take `random`, shuffle, draw from a stack with `refill`, or call `can_act`. | [7.4](#74-checks) |
| `E0307` | 5 | An action of a `simultaneous` node with `per` has no first parameter that accepts the elements of the `per` set. | [4.10](#410-declarations) |
| `W0304` | 9 | A decision can have more move tree nodes than the move budget. | [8.5](#85-decision-bounds-w0304) |
| `E0402` | 8 | `setup` contains an `ask`, or can start a trigger that contains one. | [7.4](#74-checks) |
| `E0501` | 6 | A function or procedure calls itself, directly or indirectly, or the domains and `when` of an action reach `can_act` of that action. | [5.1](#51-call-graph-e0501) |
| `E0601` | 3 | An `ask` is inside an unnamed trigger, or directly in a `do` block outside every phase. | [2.9](#29-asks-e0108-e0601) |
| `W0602` | 7 | Triggers can raise each other in a cycle. | [6.3](#63-trigger-cycles-w0602) |
| `W0701` | 12 | The flow can finish while no end clause holds. | [11.1](#111-unfinished-flows-w0701) |
| `W0702` | 12 | An action is never allowed: no `turns` node allows it and no `simultaneous` node lists it. | [11.2](#112-actions-never-allowed-w0702) |
| `E0801` | 5 | An `owner_only` global zone holds a component without an `owner` field. | [4.10](#410-declarations) |
| `E0802` | 10 | An action's or ask's options depend on information the deciding player cannot see. | [9.7](#97-the-option-rule-e0802) |
| `E0803` | 10 | A view calls a rules function that reads non-public state or calls `can_act`. | [9.10](#910-functions-called-from-views-e0803) |
| `E0805` | 5 | A global variable is declared `owner_only`. | [4.10](#410-declarations) |
| `E0806` | 6 | A `shown to` set or a `lobby` condition reads something that the lobby does not fix or reads `owner` where it has no owner, or a `shown to` set is not a list of players. | [5.4](#54-seat-sets-and-lobby-conditions-e0806) |
| `W0804` | 10 | Hidden information decides whether an `ask` happens, whether a turn ends for lack of a legal move or by `end turn`, whether a player is left out of a simultaneous node or an element is dropped from a sheet, whether a simultaneous submission becomes void, or any flow expression, such as `repeat until`, `skip when`, `end when`, `rounds N`, `actions: N`, or `turns from E`. Other players can see each of these. | [9.9](#99-observable-facts-w0804) |
| `E0901` | 11 | A layout uses an unknown slot. | [10.2](#102-layout-structure-e0901-e0906-e0907-e0908) |
| `W0902` | 12 | An action has no gesture binding and no generated binding can reach it. | [11.3](#113-unreachable-actions-w0902) |
| `E0903` | 11 | A view with `extends` declares something other than `layout`. | [10.1](#101-views-and-extends-e0903-e0909) |
| `E0905` | 11 | A part call passes a prop that the part does not declare. | [10.3](#103-part-calls-e0905-e0912) |
| `E0906` | 11 | A layout gives children to a part that takes none. | [10.2](#102-layout-structure-e0901-e0906-e0907-e0908) |
| `E0907` | 11 | A layout can show more than one `Prompt` or more than one `ActionBar` at once. The two branches of one `if` may each hold one. A layout `for each` may hold none. | [10.2](#102-layout-structure-e0901-e0906-e0907-e0908) |
| `E0908` | 11 | Two instances in one layout share an `as` name, or `as` appears inside a layout `for each`. | [10.2](#102-layout-structure-e0901-e0906-e0907-e0908) |
| `E0909` | 11 | A view extends a view that itself extends another. | [10.1](#101-views-and-extends-e0903-e0909) |
| `E0910` | 11 | A look template cannot draw its target, or one target has two looks. | [10.4](#104-looks-e0910) |
| `E0911` | 11 | A view `when` condition reads something other than `width`, `height`, and literals. | [10.1](#101-views-and-extends-e0903-e0909) |
| `E0912` | 11 | A part call leaves out a required prop. | [10.3](#103-part-calls-e0905-e0912) |
| `W0904` | 11 | An inherited binding names an instance the child layout does not have. | [10.6](#106-gesture-bindings-and-prompts-w0904) |

## 13. Questions for SPEC

The first draft of this document asked SPEC.md 29 questions. SPEC.md, [grammar.ebnf](grammar.ebnf), the examples, and the companion documents now answer all of them, and the body of this document follows the answers. No question is open.

### 13.1 Resolved

| # | Question | Answer | Where |
| --- | --- | --- | --- |
| Q1 | Who owns an ask written directly in a flow `do` block? | The enclosing phase. Outside every phase it is `E0601`. | [SPEC.md 7.1](SPEC.md#71-ask) |
| Q2 | May a local reuse an outer local, a rules name, or an enum member? | No, `E0110`. | [SPEC.md 6.3](SPEC.md#63-implicit-subject) |
| Q3 | Is the `E0104` rule for a member named like a rules name checked at the use or at the declaration? | At the declaration, because the rule is stated on the member name. | [SPEC.md 5](SPEC.md#5-rules-declarations) |
| Q4 | May a declaration take the name of a built-in member, such as `seat` or `top`? | No, `E0103`. | [SPEC.md 3.5](SPEC.md#35-keywords) |
| Q5 | Can a pattern or a `prompt for` line name a reserved keyword, and can a pattern be an integer? | Both take `any_name`, and a pattern can be an integer literal. | [SPEC.md 10.2](SPEC.md#102-patterns), [grammar.ebnf](grammar.ebnf) |
| Q7 | Is `default:` evaluated per element? | No. A named argument is evaluated once, in the enclosing scope. | [SPEC.md 6.3](SPEC.md#63-implicit-subject) |
| Q8 | Does `is` narrow? | No in draft 0.2. Since draft 0.3, `x is C` narrows a local to a piece of `C` where it is true. | [SPEC.md 4.3](SPEC.md#43-components-and-pieces) |
| Q9 | Which types do `==` and `<` take? | `==` and `!=` take one scalar type, optional or not. The ordering operators take integers only. | [SPEC.md 6.1](SPEC.md#61-precedence) |
| Q10 | Is `?.` valid on a value that is not optional? | No, `E0201`. | [SPEC.md 6.1](SPEC.md#61-precedence) |
| Q11 | What does `end turn` do outside a turn? | It is `E0305`. In a `turn_start` trigger it ends the turn before the first decision. | [SPEC.md 7](SPEC.md#7-effects) |
| Q12 | Who is current in a `turn_start` or `turn_end` trigger? | The player of that turn. | [SPEC.md 8.3](SPEC.md#83-turns), [12.4](SPEC.md#124-resolving-a-move) |
| Q13 | Who sees a cell field? | Every viewer, unless the zone is `count_only`. | [SPEC.md 14.1](SPEC.md#141-zone-visibility) |
| Q14 | Who receives a `revealed` event? | Every viewer. Only the players in the reveal set see the piece. | [SPEC.md 14.1](SPEC.md#141-zone-visibility) |
| Q15 | Does `W0804` cover flow conditions? | Yes. | [SPEC.md 17](SPEC.md#17-static-checks-and-error-messages) |
| Q16 | Does the move budget count tree nodes or legal moves? | Tree nodes. | [SPEC.md 18](SPEC.md#18-limits) |
| Q17 | Is `W0701` in `gem_market.kmj` intended? | No. The example adds `end when flow_done`. | [gem_market.kmj](../../examples/gem_market.kmj) |
| Q18 | Are the `W0205` warnings in the examples intended? | One is. `tricks` in `lead_and_follow.kmj` and `coins` in `gem_market.kmj` have type `int`, so they cannot clamp. `sealed_bids.kmj` keeps `coins` and `bid` as `0..20` and has one expected `W0205`, at `set buyer.coins -= top`, and no `W0304` ([section 8.6](#86-worked-examples)). | [SPEC.md 19](SPEC.md#19-reference-examples) |
| Q19 | How does a view type a variable hidden from `me`? | As `T?`. | [SPEC.md 15.2](SPEC.md#152-view-scope) |
| Q20 | What may a view `when` read? | Only `width`, `height`, and literals (`E0911`). | [SPEC.md 15.10](SPEC.md#1510-views-for-screen-sizes) |
| Q21 | May `extends` chain? | No, one level (`E0909`). | [SPEC.md 15.10](SPEC.md#1510-views-for-screen-sizes) |
| Q22 | What is `round_number` outside `rounds`? | 0. | [SPEC.md 6.4](SPEC.md#64-built-in-names) |
| Q23 | Are all props of a custom part required, and may `as` appear in a layout `for each`? | Every prop is required (`E0912`). `as` in a layout `for each` is `E0908`. | [SPEC.md 16.1](SPEC.md#161-declaration), [17](SPEC.md#17-static-checks-and-error-messages) |
| Q24 | Which theme color names exist? | Seven names, listed with the prop types. | [builtin-parts.md 1.2](builtin-parts.md#12-prop-types) |
| Q25 | Do children of `Free` take `w` and `h`? | Yes. | [builtin-parts.md](builtin-parts.md#free) |
| Q26 | May `shuffle` take a spatial zone? | No, `E0201`. | [SPEC.md 7](SPEC.md#7-effects) |
| Q27 | Is a member in two `match` cases an error? | Yes, `E0209`. | [SPEC.md 17](SPEC.md#17-static-checks-and-error-messages) |
| Q28 | Where is `ActionBar` defined? | With the decision parts. | [builtin-parts.md 5](builtin-parts.md#5-decision-parts) |
| Q29 | How does the IR hold options and `public_options`? | `rules.options`, `OptionRef`, and `Ask.public_options`. | [ir-schema.md 1.2](ir-schema.md#12-rules), [7.2](ir-schema.md#72-ask) |

### 13.2 Settled by the second answers

| # | Answer | SPEC.md |
| --- | --- | --- |
| Q6 | Range-typed arguments, function results, and list elements are not stores. A literal in the range is accepted, a literal outside it is `E0204`, and any other `Int` is `E0201`. | [section 4.9](SPEC.md#49-subtyping-and-conversions) |
| Q30 | `x == none` with a non-optional `x` is `E0201`. | [section 4.9](SPEC.md#49-subtyping-and-conversions) |
| Q31 | Every flow expression counts for `W0804`, conditions and numbers alike. | [section 17](SPEC.md#17-static-checks-and-error-messages) |
| Q32 | The two branches of one layout `if` may each hold one `Prompt` and one `ActionBar`. A layout `for each` may hold none. Anything else is `E0907`. | [section 17](SPEC.md#17-static-checks-and-error-messages) |
