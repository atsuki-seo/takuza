# Open questions

This file lists every choice that the drafts made without a final decision. Draft 0.2 settled most language questions, and draft 0.3 settled the rest: no entry in the language sections is open or deferred. Each entry starts with its status: decided in 0.1, 0.2, or 0.3, changed in 0.2 or 0.3, deferred, or open. Open entries remain only in the Platform section. Each entry gives the provisional choice, the reason for it, the alternatives, and the place in [specs/komaji/SPEC.md](../../specs/komaji/SPEC.md) or [docs/architecture.md](../architecture.md) that depends on it. Entries are grouped by area. The first group holds the points where the fixed design rules pulled against each other.

## Conflicts between fixed rules

### Stable piece ids against hidden information

The fixed design says parts have identifiers so that the client can animate them. A stable id on a hidden card lets a client follow the card through a shuffle.

- **Status.** Decided in 0.1.
- **Choice.** A viewer sees a hidden piece as a handle. The handle changes when the piece enters a container the viewer cannot see, when its zone is shuffled, and when a reveal ends. It stays the same while the piece stays in one hidden container. SPEC.md section 14.3.
- **Why.** Animation still works for every move, and a shuffle breaks every link between old and new handles.
- **Alternatives.** Change the handle on every move of a hidden piece, which also hides which card in an opponent's hand they just drew. Or let each zone declare whether its hidden pieces keep handles.
- **Revisit when.** A game needs hands that the owner can rearrange in secret, such as a game where the position of a card in a hand matters.

### The legal move set leaks information

The fixed design asks the engine to list and highlight every legal move. If legality depends on hidden data, the highlight shows that data.

- **Status.** Decided in 0.1.
- **Choice.** The option visibility rule: everything that decides a player's options must be visible to that player. The checker proves it statically and treats reveals as absent. SPEC.md section 14.6, error `E0802`.
- **Why.** It closes the leak at compile time, and it fits the requirement for static analysis.
- **Alternatives.** Check at run time against the deciding player's projection, which accepts more games but cannot be checked before publishing. Or let an action opt in with a keyword when the leak is part of the game design.
- **Revisit when.** A real game needs a legality test on revealed cards. The rule then needs flow-sensitive tracking of reveals.

### Replays need the seed, and the seed predicts hidden cards

The state must be a function of the setup, the seed, and the history. A client that knows the seed can compute the deck order.

- **Status.** Decided in 0.1.
- **Choice.** The seed stays on the server during the match. The server publishes its SHA-256 at the start and the seed at the end. The random stream is ChaCha20, because players can see dice results and a plain generator would let them rebuild its state. SPEC.md section 12.7.
- **Why.** Replay works after the match, and players can verify that the server did not change the results.
- **Alternatives.** A commit-reveal scheme where every player adds randomness, which removes the need to trust the server. It costs a round trip at every random event, so the draft leaves it out.

### Example file headers against "no comments"

TASK.md asks each example to begin with a note on what it tests. The project owner asked for no comments.

- **Status.** Decided in 0.1.
- **Choice.** The examples contain no comments. The feature list for each example is the table in SPEC.md section 19.
- **Alternatives.** One header comment per file. Or a header key such as `demonstrates:` that tools read and players never see.

## Syntax

### Blocks end their header line with a colon

- **Status.** Decided in 0.1.
- **Choice.** Every block header ends with `:`, as in Python. The one inline form is `ask P: pick ...`, plus `end when C: outcome`.
- **Why.** The parser never has to guess where an expression ends and a block starts.
- **Alternatives.** Drop the colon and rely on the line break alone.

### Keywords

- **Status.** Changed in 0.2.
- **Choice.** 28 reserved keywords: the words that can appear in an expression or start a statement. The other keywords are contextual and are names everywhere else. Every word, reserved or not, can be a field, member, prop, named-argument, phase, trigger, or event name. SPEC.md section 3.5.
- **Why.** The first draft reserved all 95 keywords. Parsing the examples against the grammar found clashes with natural names: `label`, `flow`, `turn`, `rank`, `reveal`, and `slots`. The independent review found more in the spec text: `.zone`, `.cell`, `shuffle`, `reveal`, and `roll`. With contextual keywords, `rank: 1..10` and `phase reveal:` are valid again, and the examples use them.
- **Cost.** The parser decides keywords from the position, so error messages need care at the boundary. `tools/grammar_cases/` holds accepted and rejected cases for that boundary.
- **Alternatives.** Reserve every keyword, as draft 0.1 did.

### Implicit subject

- **Status.** Decided in 0.1.
- **Choice.** `.field` and `it` refer to the element in `where`, query built-ins, `look`, `rank by`, and `skip when`. `S as x` names an element without changing the subject. SPEC.md section 6.3.
- **Why.** The example query `max_by(players, .score)` from the design notes reads well. A leading dot keeps bare names unambiguous.
- **Alternatives.** Bare names, as in `cells where empty`, which collide with variables. Or explicit lambdas such as `c => c.empty`, which are longer.

### A zone stands for its elements

- **Status.** Decided in 0.1.
- **Choice.** In a collection position, a container zone means its pieces, a spatial zone means its cells, and a cell means its pieces. SPEC.md section 4.8.
- **Why.** `pick 1 from market` and `place(c in board where .empty)` need no `.pieces` or `.cells`.
- **Alternatives.** Always write `.pieces` and `.cells`. That is clearer to new readers and longer everywhere.

### Destinations use `to`

- **Status.** Decided in 0.1.
- **Choice.** `move X to D`, `put T(...) to D`, `draw N from Z to D`. The bottom of a stack is `bottom(z)`.
- **Why.** One preposition for all destinations. `in` is the membership operator, so `put X in c` would be ambiguous. `bottom` as a keyword would break the `bottom:` slot of `Table`.
- **Alternatives.** `onto` for cells and `into` for zones.

### Dice notation

- **Status.** Decided in 0.1. Dice with symbols are deferred.
- **Choice.** `roll d6` and `roll 2 d6`. The checker reads `dK` from a name.
- **Alternatives.** `roll 1..6`, which needs no special name. Or die components with declared faces, for custom dice.
- **Revisit when.** A game needs dice with symbols. Die components are then needed.

### Language codes

- **Status.** Decided in 0.1. Translation files are deferred.
- **Choice.** Lowercase BCP 47 primary subtags as names, with `_` for longer tags: `zh_Hant`.
- **Alternatives.** Quoted tags such as `"zh-Hant"`. Or labels in separate translation files, which suits community translation.

### Local names in functions

- **Status.** Changed in 0.3.
- **Choice.** A `fn` body may be a block after `:` that holds `let` lines and ends with the result expression. Each `let` is evaluated once, in order, and costs only the steps of its expression. The block holds no other statement, so the function stays pure. [SPEC.md section 5.6](../../specs/komaji/SPEC.md#56-functions). Source: [gap summary S12](../research/gaps/summary.md#s12).
- **Alternatives.** Keep single-expression bodies and repeat subexpressions.

### An empty statement

- **Status.** Changed in 0.3.
- **Choice.** `pass` alone on a statement line does nothing, so a block such as a `match` case can have no effect. `pass` is a contextual keyword, the one word that starts a statement and is not reserved. Anywhere else it is an ordinary name. [SPEC.md section 3.5](../../specs/komaji/SPEC.md#35-keywords) and [section 7](../../specs/komaji/SPEC.md#7-effects). Source: [gap summary S13](../research/gaps/summary.md#s13).
- **Why.** `catan.kmj` and `go.kmj` name an action `pass`. A reserved `pass` would break them, and a call `pass()` never stands alone on its line, so the grammar has one reading for each line.
- **Alternatives.** Keep `if` chains, which lose the coverage check of `match`.

### Naming the element of a filter

- **Status.** Changed in 0.3.
- **Choice.** `S as x where P` names the element of the filter `x`, so that `P` can name it inside a nested built-in. As with `as` on a built-in argument, the subject in `P` does not change. An action domain cannot use it, because the parameter already names the element (`E0206`). [SPEC.md section 6.3](../../specs/komaji/SPEC.md#63-implicit-subject) and [CHECKER.md section 3.2](../../specs/komaji/CHECKER.md#32-where-and-parameter-names). Source: [gap summary S22](../research/gaps/summary.md#s22).
- **Why.** `as` already names an element without changing the subject, so the filter reuses that rule instead of adding a second one.
- **Alternatives.** Keep a helper function.

## Types

### Integer width and range violations

- **Status.** Changed in 0.2.
- **Choice.** `int` is signed 32-bit, and overflow is a rule fault. A store into a range-typed place clamps to the nearest bound. The engine records each clamp in the match diagnostics, and the checker warns (`W0205`) where a store can clamp. SPEC.md section 4.1.
- **Why.** A rule fault voids the match. If a player can cause a fault on purpose, such as hoarding coins past `99`, they can void any match they are losing. The independent review found this case in `gem_market.kmj`. Clamping removes the lever, and the diagnostics still show the creator where it happened.
- **Alternatives.** A rule fault on every range violation, as draft 0.1 did. It hides no bug, but it lets players grief.

### Map keys

- **Status.** Decided in 0.1.
- **Choice.** `map K to V` exists, with keys limited to `bool`, enums, ranges, and `Player`. Every key has a value from the start.
- **Why.** `harvest_hall.kmj` needs resource stocks addressed by a chosen resource.
- **Alternatives.** Leave maps out and use one variable per key, which breaks "sell 2 of the resource the player chooses".

### No strings in rules state

- **Status.** Decided in 0.1.
- **Choice.** Rules state holds no strings. Text exists only in labels and views.
- **Why.** Display names and translations stay out of the deterministic state.

### Cell types of a named zone

- **Status.** Changed in 0.3.
- **Choice.** `Cell of Z` is the type of a cell of spatial zone `Z`, and it can stand wherever a type is written. `.position` has the type `Cell of Z?` when `Z` is the only spatial zone that can hold a piece of the type, and `Cell?` otherwise. A plain `Cell` still names a cell of no known zone. [SPEC.md section 4.5](../../specs/komaji/SPEC.md#45-cells), [section 4.3](../../specs/komaji/SPEC.md#43-components-and-pieces), and [CHECKER.md section 4.1](../../specs/komaji/CHECKER.md#41-well-formed-types). Source: [gap summary S04](../research/gaps/summary.md#s04).
- **Why.** `look Cell of Z` already names the cells of one zone, so the type reuses its words. It also removes defect D01: `mine` in `honeycomb.kmj` now returns `list of Cell of board`, so `groups(mine(p))` checks.
- **Alternatives.** A built-in `cell_of(x, Z)`. Or infer the zone of a written `Cell` from the body of a function.

### Narrowing with `is`

- **Status.** Changed in 0.3.
- **Choice.** Where `x is C` is true, a local `x` has the type of a piece of `C`, as `x != none` narrows an optional. The false branch is not narrowed. The element type of `S where P` is narrowed by the facts that `P` proves, so `S where it is C` is a list of `C` and `S where it != none` is a list of `T`. [SPEC.md section 4.3](../../specs/komaji/SPEC.md#43-components-and-pieces) and [CHECKER.md section 4.7](../../specs/komaji/CHECKER.md#47-narrowing). Source: [gap summary S07](../research/gaps/summary.md#s07).
- **Why.** One zone can then hold several components, and a rule can still move or read the right one. Locals are never reassigned, so the test stays true for the rest of the branch.
- **Alternatives.** Keep separate zones per component, or one component with optional fields.

### Ranges that fault

- **Status.** Changed in 0.3.
- **Choice.** `strict a..b` has the integers of `a..b`. A store outside the range is a rule fault instead of a clamp. The checker uses the bounds for intervals and decision bounds and gives no `W0205` for the place. [SPEC.md section 4.1](../../specs/komaji/SPEC.md#41-primitive-types) and [CHECKER.md section 8.2](../../specs/komaji/CHECKER.md#82-range-stores-w0205). Source: [gap summary S20](../research/gaps/summary.md#s20).
- **Why.** Clamping is the default, because a player must not be able to fault a match on purpose ([Integer width and range violations](#integer-width-and-range-violations)). Some values stay in range by a law of the rules that the checker cannot see, such as the chips at a poker table. The creator states that law with `strict`, and a broken law is a bug that the fuzzer can find.
- **Alternatives.** Keep `int` and accept `W0304`. Or keep clamping ranges and accept `W0205`.

## Rules semantics

### Ask on too few options

- **Status.** Decided in 0.1.
- **Choice.** `pick N` with fewer than `N` options is a rule fault. The creator guards it with `where`, `when`, or `if`. A pick with exactly one valid answer resolves without asking, but only when the checker proves that the option set reads only public data. Otherwise the engine asks anyway, so that other players cannot tell from the speed of the answer that only one option existed.
- **Alternatives.** Return fewer elements, which forces every caller to handle a short result. Or make a legal action illegal when its effect would hit an impossible ask, which needs look-ahead through other players' choices.

### Parameter names inside their own domain

- **Status.** Decided in 0.1.
- **Choice.** Inside its own `where`, a parameter's name refers to the candidate element, the same as `.` and `it`. SPEC.md section 9.
- **Why.** `o in current.hand where o.effect != trade` reads naturally, and two examples were written that way before the rule existed.

### Ask names

- **Status.** Decided in 0.1.
- **Choice.** An ask is named by its `let` binding and its enclosing action, procedure, or named trigger: `play.victim`. A trigger with an `ask` needs `as NAME`.
- **Alternatives.** A separate name on every ask, such as `ask victim_choice current: ...`.

### Trigger timing and order

- **Status.** Decided in 0.1.
- **Choice.** One first-in, first-out queue. Matching happens when the event is raised, in source order, and the `when` condition is evaluated then. The queue runs after each effect statement of an action body, a flow `do` block, or `setup`. Trigger bodies run to completion, and their events join the end of the queue. SPEC.md section 12.4.
- **Why.** "Whenever X, do Y" happens right after X. The order is fixed and breadth-first. Evaluating the condition at raise time makes threshold triggers such as "the third gem of a color" fire once.
- **Flow events.** The events the flow raises, such as `turn_end`, are drain points too. Their triggers run before the end check that follows. Inside a trigger, `current` is the player who was current when the event was raised.
- **Alternatives.** Run triggers after the whole action, which is simpler but makes "refill the market" wait until after a later ask. Depth-first order, where a trigger's own triggers run inside it. Evaluating the condition when the trigger runs.

### Refill of an empty deck

- **Status.** Decided in 0.1.
- **Choice.** A zone option `refill from Z`. `draw` refills and shuffles in the middle of a draw.
- **Why.** A trigger on "deck is empty" runs only after the `draw` statement, which is too late for `draw 3` from a deck of 2.
- **Alternatives.** Let triggers run inside a statement, which breaks the timing rule above.

### Zone capacity

- **Status.** Decided in 0.1.
- **Choice.** Cells have no capacity. `slots` hold one piece each. Rules enforce other limits with `where`, as `harvest_hall.kmj` does with `capacity(.node)`.
- **Why.** A `capacity` keyword would have taken the name from creators. The first draft hit this clash in `harvest_hall.kmj`.
- **Alternatives.** A capacity option with another keyword, which turns over-filling into a rule fault.

### Graph edges

- **Status.** Changed in 0.2.
- **Choice.** `edge A, B` lines in the zone block declare undirected edges. SPEC.md section 5.3.
- **Alternatives.** Edges loaded from a package file, for maps with hundreds of edges.
- **Revisit when.** A map needs directed edges or edge attributes such as a route length.

### Loops that produce no decision

- **Status.** Decided in 0.1.
- **Choice.** A `turns` node finishes after a full cycle in which every player was skipped or had no legal move. SPEC.md section 8.2.
- **Why.** The review found that the first draft of `harvest_hall.kmj` looped forever with 3 or 4 players. The board filled up while workers stayed in pools, every turn ended at once, and the `until` condition never became true. The move limit cannot stop such a loop, because it makes no moves.
- **Alternatives.** A rule fault when a full cycle makes no move, which tells the creator about the bug instead of hiding it.

### A player with no legal move

- **Status.** Decided in 0.1.
- **Choice.** The turn ends, and the log says so. SPEC.md section 8.3.
- **Why.** The flow always makes progress.
- **Alternatives.** A rule fault, which forces the creator to declare `pass`. Or an `on stuck` handler.

### End checks and `current`

- **Status.** Changed in 0.3.
- **Choice.** End conditions are checked after each full resolution, after each `do` block, after each `turn_end`, after each phase that an `end after` clause names, and when the flow finishes. A clause may read `current`, the player of the running turn. Where no turn runs, a clause that reads `current` does not hold. [SPEC.md section 11](../../specs/komaji/SPEC.md#11-end-conditions) and [section 12.4](../../specs/komaji/SPEC.md#124-resolving-a-move).
- **Why.** A game never ends in the middle of an effect. Draft 0.1 kept `current` out so that a clause meant the same thing at every check point. A clause that reads `current` now holds only inside a turn, so it still has one meaning wherever it is checked, and a game can say "wins on their own turn" without a copy of the player in a variable.
- **Alternatives.** An `end game` effect that ends the game at once.

### Simultaneous submissions

- **Status.** Changed in 0.3.
- **Choice.** A participant may submit again until the node reveals, and the new move replaces the old one. Resolution runs in the order of `for S`, with repeated players dropped after the first, which is seat order from seat 0 for the default `players`. Draft 0.2 always resolved from seat 0 ([defect D10](../research/gaps/summary.md#defects-found-while-porting), fixed with [answers from several players at once](#answers-from-several-players-at-once)). A submission made illegal by an earlier one is void. SPEC.md section 12.6.
- **Why.** At a table, a player can pick up their face-down card and swap it until everyone has committed. Other players learn nothing from a replacement, because the submitted flag does not change.
- **Alternatives.** Final submissions, as draft 0.1 did. Resolve from the first player of the round instead of seat 0. Give the resolving code all submissions at once.

### Limits on replacing a submission

- **Status.** Decided in 0.2.
- **Choice.** Replacements do not count toward the move limit. A participant may replace a submission at most 20 times in one node. SPEC.md section 12.6.
- **Why.** SEMANTICS.md found that counting replacements lets one player replace a submission until the move limit ends the match in a draw.
- **Alternatives.** No cap, with a rate limit on the server instead.

### The move limit during an ask

- **Status.** Decided in 0.2.
- **Choice.** The match ends in a draw at once, even while a resolution waits at an ask. SPEC.md section 18.
- **Alternatives.** Let the suspended resolution finish first. That needs the asked players to keep answering after the limit.

### Repeated elements in an ask

- **Status.** Decided in 0.2.
- **Choice.** The engine drops repeated elements of the option list before it asks, keeping the first of each. SPEC.md section 7.1.
- **Alternatives.** Treat each position as a separate option, which needs the view to show two identical choices.

### Timeouts

- **Status.** Decided in 0.1.
- **Choice.** The engine takes the first legal move in canonical order.
- **Why.** The choice is deterministic, needs no extra syntax, and the creator controls it through domain order.
- **Alternatives.** A declared default move per decision. Or a uniformly random legal move, which needs randomness outside the seed or a second stream.

### Rule faults

- **Status.** Decided in 0.1.
- **Choice.** A fault rolls back the move and stops the match with no result. SPEC.md section 12.10.
- **Why.** The engine offered a move that it cannot resolve, so it cannot continue honestly.
- **Alternatives.** Reject the move and remove it from the legal set, which keeps the match going but hides the bug.

### The default step limit

- **Status.** Decided in 0.3.
- **Choice.** The default limit stays at 100,000 steps per resolution. A game that needs more raises `max_steps` in its header. [SPEC.md section 18](../../specs/komaji/SPEC.md#18-limits). Source: defect D12 of the [gap summary](../research/gaps/summary.md#defects-found-while-porting).
- **Why.** The hand estimates of hold'em, mahjong_calls, chess, go, and diplomacy_orders pass the default. All of them but go raise `max_steps`, up to 2,000,000. The limit guards hosts against rules that run away, and a raised limit in the header shows the cost of a game to its host. The spatial built-ins and `can_act` of draft 0.3 replace many of the board scans behind those estimates, so the games need less than before.
- **Alternatives.** Raise the default to 1,000,000, which lets the heavy games drop `max_steps` but gives every game ten times the room to run away.

### Setup options

- **Status.** Changed in 0.2.
- **Choice.** `option NAME: TYPE = DEFAULT` in `rules`. The lobby chooses each value from the finite type. Options are public and read-only. SPEC.md section 5.8.
- **Why.** Many published games have variants, and the state must be a function of the options, the seed, and the history.

### Seat order

- **Status.** Platform decision. Decided in 0.1.
- **Choice.** The lobby assigns seats. `players[0]` is seat 0. `clockwise` means ascending seat numbers.
- **Alternatives.** Shuffle seats with the seed, so that the first player is random and verifiable.

### Undo

- **Status.** Decided in 0.1.
- **Choice.** No undo. The history only grows.
- **Alternatives.** Undo with the agreement of every player, recorded as a branch in the history.

### Logs

- **Status.** Decided in 0.3.
- **Choice.** The engine builds the log from events, and Komaji has no `log` statement. SPEC.md section 14.4.
- **Why.** A text log would put strings into the rules state, which "No strings in rules state" rules out, and its values would need the information-flow check of CHECKER.md applied to text. The events already carry every change that a log line would describe, each projected for its viewer.
- **Alternatives.** A `log TEXT` effect whose interpolated values the checker tests against the visibility of the log's audience.

### Answers from several players at once

- **Status.** Changed in 0.3.
- **Choice.** The effect `let x = ask each p in S: pick ...` asks every player of `S` at once, in one decision. Each asked player has their own options, move tree, and clock, and `p` names that player in the `where` of `S`, the count, and the options. An answer is final and stays secret until the last one arrives. The engine then shows every answer in the order of `S` and binds `x`, of type `map Player to list of T`, with `[]` for a player outside `S`. No answer is void and no player of `S` is left out. Priority is effect code over the order of `S`, and a passive option first makes a timeout pass. `simultaneous ... for S` now resolves in the order of `S` (defect D10), and SPEC section 9.2 names `ask each` for decisions out of turn (defect D09). No keyword, IR node, or error code is added. [SPEC.md section 7.2](../../specs/komaji/SPEC.md#72-asks-to-several-players), [SPEC.md section 12.6](../../specs/komaji/SPEC.md#126-simultaneous-resolution), [CHECKER.md section 9.7](../../specs/komaji/CHECKER.md#97-the-option-rule-e0802), and [SEMANTICS.md section 5.5](../../specs/komaji/SEMANTICS.md#55-asks). Source: [gap summary S01](../research/gaps/summary.md#s01). Arena report: [several-answers](../research/arena/several-answers.md).
- **Why.** Claim windows, discards on a 7, trade replies, and event windows all need answers that the players give without seeing each other's. One statement inside the effect keeps the turn whole, so mahjong_calls drops its claim node and the four call actions, and the answers stay a local value with no state variable.
- **Alternatives.** Keep asking one player at a time in seat order, which shows each answer before the next. Or split the turn into flow nodes with a `simultaneous` node, which cannot run inside an effect. Or a block `ask each p in S:` that runs statements per answer, which needs state variables to gather the answers. Or `T?` answers that a player may replace until the close, which needs a replacement counter that no source game uses. Or a window that offers one action to the players in order until all pass, which shows each pass before the next choice. The [arena report](../research/arena/several-answers.md) gives the reasons.

### A turn for one named player

- **Status.** Changed in 0.3.
- **Choice.** The flow node `turn E:` gives one turn to the player that `E` names and then finishes. It takes the items of `turns`. `E` is a flow expression, so it cannot read `current`. [SPEC.md section 8.2](../../specs/komaji/SPEC.md#82-turn-order). Source: [gap summary S02](../research/gaps/summary.md#s02).
- **Why.** Calls in mahjong, the active team in codenames, and the active player in pandemic_lite all give one turn to a player out of seat order. A separate node keeps `turns` about seat order.
- **Alternatives.** Keep `turns from E once skip when it != E`. Or let `turns` take a player expression instead of an order.

### Shared turns and actions outside the count

- **Status.** Changed in 0.3.
- **Choice.** The item `free: A, B` of `turns` and `turn` names actions that the turn allows and that `actions: N` does not count. Shared turns are not added. One player of a team makes the team's moves. [SPEC.md section 8.2](../../specs/komaji/SPEC.md#82-turn-order) and [section 8.3](../../specs/komaji/SPEC.md#83-turns). Source: [gap summary S03](../research/gaps/summary.md#s03).
- **Why.** Event cards and similar free plays are common, and a manual counter costs a `when` on every action. A team can let one player move for it, and the lobby can choose that player ([per-player options](#per-player-options)). The talk that decides a team's move is free text, which decision D3 of the draft 0.3 plan keeps out of the language.
- **Alternatives.** A `turns` item `shared by S` that lets every player of `S` make the moves of the turn. Or keep a manual action counter.

### Legality after the move

- **Status.** Changed in 0.3.
- **Choice.** An action may have one clause `after P`, with `P` of type `bool`. The engine runs the body and its triggers on a copy of the state, stops before `action_done`, and evaluates `P` there. The move is legal only when `P` holds. The trial runs inside the candidate check of the complete tuple, so a fault or a step overrun in it makes the move not legal and the match goes on. An accepted move keeps the trial state, so the body runs once, and its records follow the record of the move. The trial may not ask, roll, take `random`, shuffle, draw from a stack with `refill`, or call `can_act` (`E0306`, a new context kind `Trial`). In every read of the trial, which covers `after`, the body, the procedures and functions they call, and the triggers the body starts, a piece keeps the face label of its place before the trial, and no read has a `State` term, so a fact of `when` about a variable does not reach the trial. [CHECKER.md section 9.2](../../specs/komaji/CHECKER.md#92-player-terms) gives the terms. Source of this rule: [interrogate S2](../research/interrogate-secrecy.md). A promotion becomes a parameter, and superko compares the key of the trial state with keys that an `action_done` trigger recorded. [SPEC.md section 9.4](../../specs/komaji/SPEC.md#94-legality-after-the-move), [CHECKER.md sections 7 and 9.7](../../specs/komaji/CHECKER.md#7-context-analysis), and [SEMANTICS.md section 8.2](../../specs/komaji/SEMANTICS.md#82-domains-and-the-canonical-search). Source: [gap summary S05](../research/gaps/summary.md#s05). Arena report: [legality-after-move](../research/arena/legality-after-move.md).
- **Why.** The rule itself becomes the legality test, so chess drops the move threaded through its attack functions as integers, and Go drops the three-way prediction of suicide. The legal set stays a function of the state and the arguments, because the trial reads no stream and no player.
- **Alternatives.** Keep predicting the result in the domain. Or reject the move after the body as a rule fault, which stops the match. Or a negative clause `reject after P`, a statement that aborts the body, an expression `would(A(args), P)`, a trial that is dropped and run again, or a trial that includes the `action_done` triggers. For the labels of the trial, the rule of the place before the trial could hold in `after` only, which lets a body that draws to a public zone show the drawn face. And a `State` term could end at the first `set` of its variable, which needs the checker to follow the stores of every procedure and trigger. The [arena report](../research/arena/legality-after-move.md) gives the reasons.

### Repeated positions

- **Status.** Changed in 0.3.
- **Choice.** A list whose element type is an equality type is an equality type. Two lists are equal when they have the same length and equal elements in order. No built-in tests a repeated position. A game records a position key, built with `values`, in a list variable from an `action_done` trigger, and compares the keys with `==`. Superko compares the key of the trial state of [legality after the move](#legality-after-the-move) with the recorded keys. [SPEC.md section 6.1](../../specs/komaji/SPEC.md#61-precedence). Source: [gap summary S06](../research/gaps/summary.md#s06).
- **Why.** A built-in `repeated(z)` needs the contents of a zone at every decision point in the state, which grows the state encoding for two games. A list variable keeps the history in the game's own state, and the game decides what a position is, such as the side to move and the castling rights in chess.
- **Alternatives.** A built-in `repeated(z)` over the earlier contents of a zone. Or leave repetition to the move limit.

### Per-player options

- **Status.** Changed in 0.3.
- **Choice.** An `option` inside `per player` has one value for each seat, which the lobby sets before the match starts. Rules and views read it as a member of the player, such as `p.team`, and no effect changes it. Its values are part of the match options, and they take one entry in `State.options`, a map from player to value, so a game without one encodes as before. A `lobby` condition, such as one spymaster for each team, must hold before the lobby starts the match, and it reads only what the lobby fixes (`E0806`). [SPEC.md section 5.8](../../specs/komaji/SPEC.md#58-options) and [ir-schema.md section 14.5](../../specs/komaji/ir-schema.md#145-match-options). Source: [gap summary S09](../research/gaps/summary.md#s09). Arena report: [seat-visibility](../research/arena/seat-visibility.md).
- **Why.** `codenames.kmj` derived teams from seat parity and roles from seat numbers, so the lobby had to seat players to match. A seat set of [visibility for a set of seats](#visibility-for-a-set-of-seats) can read a per-player option, so the key follows the role. Without a lobby condition, the lobby could start a match that the rules cannot play.
- **Alternatives.** Derive teams and roles from seat numbers. Or a built-in `team` member of every player, which puts the vocabulary of one game into the language.

### Cooperative results

- **Status.** Changed in 0.3.
- **Choice.** The end outcome `score E` gives every player rank 1 and records the integer `E` as the shared score in the match result. Where a player or a collection of players is expected, a list literal is a `list of Player`, so `winner []` is a shared loss. [SPEC.md section 3.6](../../specs/komaji/SPEC.md#36-literals) and [section 11](../../specs/komaji/SPEC.md#11-end-conditions). Source: [gap summary S10](../research/gaps/summary.md#s10).
- **Why.** A cooperative game ends with one result for the whole table, and the score is the result. This also removes defect D02 of the gap summary.
- **Alternatives.** Keep `rank by` with equal keys, which drops the score, and a function that returns an empty list.

### Where end clauses are checked

- **Status.** Changed in 0.3.
- **Choice.** `end after P when C: OUTCOME` is checked only when phase `P` finishes, after its `phase_end` triggers. Clauses without `after` keep their check points. An end clause may read `current`, as [End checks and `current`](#end-checks-and-current) says. [SPEC.md section 11](../../specs/komaji/SPEC.md#11-end-conditions). Source: [gap summary S11](../research/gaps/summary.md#s11).
- **Why.** A poker hand or a round has a natural end, and a condition that holds mid-hand, such as one player holding every chip outside the pot, must wait for it. Naming the phase keeps the condition plain.
- **Alternatives.** Keep a global `active` variable and conditions that hold only between hands.

### Collection built-ins

- **Status.** Changed in 0.3.
- **Choice.** Four built-ins and several keys for three existing ones, with no grammar change and no new error code. `values(S, f)` maps to a list, `distinct(S)` drops repeats, and `concat(a, b, ...)` joins two or more collections, so `concat([p], others(p))` gives the seats from `p`. `reduce(S, init as a, f)` folds, with the accumulator named by `as` on the start value. The accumulator is a scalar or an optional scalar, never a collection, so every list stays bounded by its sources. `max_by`, `min_by`, and `sort_by` take several keys, compared as `rank by` compares them. [SPEC.md sections 6.3 and 6.5](../../specs/komaji/SPEC.md#65-built-in-functions). Source: [gap summary S15](../research/gaps/summary.md#s15). Arena report: [collection-builtins](../research/arena/collection-builtins.md).
- **Why.** The name `fold` is not used, because holdem declares `action fold`. A named accumulator lets a nested `reduce` read the outer one.
- **Alternatives.** An implicit name `acc` for the accumulator. `top_by(S, k1, k2, ...)` and list-valued sort keys, which would remove the base-15 packing of the poker hand but add an order on lists that only that game needs. A built-in `seats_from(p)`. One built-in per need, or none.

### Spatial built-ins

- **Status.** Changed in 0.3.
- **Choice.** `between(a, b)` lists the cells strictly between two cells on one line of a grid or one axis of a hex zone. `neighbors(S)` lists the cells next to `S` and not in it. `group_of(c, S)` is the group of `groups(S)` that holds `c`. `distance` also works on graph zones, as the edges of a shortest path. `longest_trail(S, P)` is the length of the longest trail through `S` that passes only cells where `P` holds. SEMANTICS.md gives the step cost of each. [SPEC.md section 6.5](../../specs/komaji/SPEC.md#65-built-in-functions) and [SEMANTICS.md section 4.4](../../specs/komaji/SEMANTICS.md#44-built-in-functions). Source: [gap summary S16](../research/gaps/summary.md#s16).
- **Why.** Each one replaces a scan of the whole board inside every candidate move, and the engine can do the same work over the adjacency lists it already has. Longest Road needs the longest trail, which no fold over groups can give.
- **Alternatives.** Keep whole-board scans, which cost steps in every candidate move.

### Corners, sides, and edge sets

- **Status.** Changed in 0.3.
- **Choice.** A hex zone may declare `corners of T` and `sides of T`. `Z.corners` and `Z.sides` are then cells of types `Corner of Z` and `Side of Z`. They hold pieces, take cell fields of their own block, and are adjacent by sides and by corners. `corners(x)` and `sides(x)` lead between hexes, corners, and sides. A graph zone may put an edge in a named set with `edge A, B in E`, and `adjacent(c, E)` follows only that set. The `Graph` part can draw one set with `edges:`. [SPEC.md section 4.5](../../specs/komaji/SPEC.md#45-cells), [section 5.3](../../specs/komaji/SPEC.md#53-zones), and [builtin-parts.md](../../specs/komaji/builtin-parts.md#graph). Source: [gap summary S17](../research/gaps/summary.md#s17).
- **Why.** Catan-like boards build on corners and sides, and a war game moves armies and fleets over one map. Enums of corners and paths and a second empty zone stood for both, with over a hundred `edge` lines. The decision wrote `edge a - b in sea` and `adjacent(c, Z, sea)`. Draft 0.3 keeps the comma of `edge A, B`, so no existing line changes, and leaves out `Z`, because `c` already names its zone.
- **Alternatives.** Keep enums and extra graph zones that stand for corners, sides, and second adjacencies. Or let a graph zone name an enum of edge kinds, with one kind on each edge.

### Orders for each unit

- **Status.** Changed in 0.3.
- **Choice.** `simultaneous A, B per E [for S]` collects from each participant one sheet with one order for each element of `E`. `E` has the participant as the subject, as `skip when` and `rank by` do, so it reads no `current`. Every listed action takes the element as its first argument, and an action whose first parameter does not accept the elements is `E0307`. An element with no legal order is dropped, and a participant with no element left is left out. Each order is checked on its own against the state of the node, with a step budget of its own, and one illegal order rejects the whole sheet. A replacement replaces the whole sheet. The sheets resolve in the order of the participants, and the orders of a sheet in list order, each checked and resolved or voided on its own. The move tree has one subtree per element, so it grows with the sum and not the product, and a submission cannot express a rule between two orders. The timeout sheet takes the first legal order of each element. The client keeps a draft sheet that a gesture edits one order at a time, and never prompts for the element. Every simultaneous node now checks the end conditions once, after its last submission resolves (defect D11). No keyword or IR node is added. `Simultaneous` gains `per`, and a `submit` in a `per` node carries `orders`. [SPEC.md section 9.3](../../specs/komaji/SPEC.md#93-simultaneous-actions), [SPEC.md section 12.6](../../specs/komaji/SPEC.md#126-simultaneous-resolution), [CHECKER.md section 8.5](../../specs/komaji/CHECKER.md#85-decision-bounds-w0304), and [SEMANTICS.md section 7.6](../../specs/komaji/SEMANTICS.md#76-simultaneous). Source: [gap summary S18](../research/gaps/summary.md#s18). Arena report: [orders-per-unit](../research/arena/orders-per-unit.md).
- **Why.** Diplomacy gives one secret order to each unit, for a number of units that changes during the match. Fixed slots need filler values and a cap, and the move tree is their product. One sheet per participant keeps every rule of 0.2 for a submission: one clock, one counter, and 20 replacements. Checking the end once per node keeps an end clause from reading the results of only some submissions.
- **Alternatives.** Keep fixed order slots. Or let a player submit several moves in one simultaneous node, which fixes neither how many nor that each unit gets one. Or `per u in E` on the first action parameter with one submission per unit, which adds partial sheets and a replacement count per unit to every simultaneous frame. Or `per E` read with `current` as the participant, which needs an exception to `E0301`. Or a sheet-level `when`, which makes the tree a product again. The [arena report](../research/arena/orders-per-unit.md) gives the reasons.

### Testing for a legal move

- **Status.** Changed in 0.3.
- **Choice.** The built-in `can_act(A, p)` is true when action `A` has at least one legal move with `p` as the current player. The engine decides it with the canonical search and counts every step of the search. An option set that reaches `can_act` of its own action is `E0501`. [SPEC.md section 6.5](../../specs/komaji/SPEC.md#65-built-in-functions) and [CHECKER.md section 5.1](../../specs/komaji/CHECKER.md#51-call-graph-e0501). Source: [gap summary S19](../research/gaps/summary.md#s19).
- **Why.** The engine already runs this search for every turn. A rules copy of the move test repeats the domains and cannot stop at the first legal move.
- **Alternatives.** Keep rescanning every move with functions.

### Testing one move

- **Status.** Decided in 0.3.
- **Choice.** No form tests one move. `can_act(A, p)` tests an action. A game narrows the domains of the action with a variable and then calls `can_act`, as `chess.kmj` does with `ep_probe` to test for an en passant capture. [SPEC.md section 6.5](../../specs/komaji/SPEC.md#65-built-in-functions).
- **Why.** The narrowing covers the one case in the stress games, and `can_act` stays the same search that the engine already runs for a decision.
- **Alternatives.** `can_act(A(args), p)`, which tests the move with the given arguments.

### Asks for an ordering

- **Status.** Changed in 0.3.
- **Choice.** `ask P: pick order from S` answers with every element of `S` once, in the order the player chooses. The move tree offers one position per level, so it has `S.count` levels. The count `order` is the bare word, read by the checker, so the grammar needs no new keyword and keeps one reading for every line. [SPEC.md section 7.1](../../specs/komaji/SPEC.md#71-ask) and [section 13.1](../../specs/komaji/SPEC.md#131-the-move-tree). Source: [gap summary S21](../research/gaps/summary.md#s21).
- **Why.** Several games put cards back in any order. One `pick 1` per card commits each choice at once and shows each step to the table. `order` is a common name, as in `chess.kmj` and `diplomacy_orders.kmj`, so a reserved or contextual keyword would either break those games or give `pick order from S` two parses.
- **Alternatives.** Keep one `pick 1` ask per element. Or make `order` a keyword and rename the games that use it as a name.

### Multiset domains

- **Status.** Changed in 0.3.
- **Choice.** `bags(S, a..b)` lists every multiset of elements of `S` with a size from `a` to `b`, each as a list in the order of `S`. It can stand as an action domain, like `subsets`, and the checker bounds it by the number of multisets. [SPEC.md section 6.5](../../specs/komaji/SPEC.md#65-built-in-functions) and [CHECKER.md section 8.4](../../specs/komaji/CHECKER.md#84-collection-bounds). Source: [gap summary S23](../research/gaps/summary.md#s23).
- **Why.** An offer of two wool and a grain names a multiset of resources. `subsets` of the cards in a hand lists equal offers once per pair of equal cards, and a list of counts per resource has no finite domain.
- **Alternatives.** Keep offers of one item.

### Precision of `W0804`

- **Status.** Changed in 0.3.
- **Choice.** Fact 5 of `W0804` collects the places that the bodies of the node's actions, the procedures they call, and the triggers they can start can write. An action whose option set reads none of them cannot go void, so it does not warn. Collections get a lower bound `low(S)`, and an `Empty(S)` atom with `low(S)` at least 1 is false. A zone has a lower bound above 0 only when no statement takes a piece out of it. [CHECKER.md section 8.4](../../specs/komaji/CHECKER.md#84-collection-bounds) and [section 9.9](../../specs/komaji/CHECKER.md#99-observable-facts-w0804). Source: [gap summary S24](../research/gaps/summary.md#s24).
- **Why.** A submission is legal when it is made, so only a write between the reveal and its resolution can void it. The rule came from the claim node of the first `mahjong_calls.kmj`, which warned although no call could go void. That node is gone. `discard` now asks the other players with `ask each` ([Answers from several players at once](#answers-from-several-players-at-once)), and fact 1 gives that ask `Public`, because every player sees who is asked. The discard turn still warns under fact 2. The deal empties every hand, so the hand has no lower bound, and the `when` of `discard` adds an atom that absorption cannot match. A lower bound that follows the flow would need invariants across loops, which the checker does not compute.
- **Alternatives.** Keep the warnings, which an author cannot silence.

### A move another player refuses

- **Status.** Decided in 0.3.
- **Choice.** The specs do not change. A move that needs another player's consent asks that player with an enum such as `Consent` ([SPEC.md section 7.1](../../specs/komaji/SPEC.md#71-ask)), and the body does nothing on a refusal. A game that gives the action back on a refusal names the sharing actions in `free:` ([SPEC.md section 8.3](../../specs/komaji/SPEC.md#83-turns)) and counts the actions by hand. Source: [gap summary S27](../research/gaps/summary.md#s27).
- **Why.** The answer is public before the move would be undone. Undoing a move after it has shown an answer makes the meaning of the history and the execution model harder, because the history would hold a move with no effect on the state but with effects on what players know. One source game needs it, and `free:` with a hand count expresses it. The `after` clause of [legality after the move](#legality-after-the-move) cannot express it either, because the refusal is a later private answer.
- **Alternatives.** `cancel`, an answer that removes the move that asked, as if it had not been made. Or keep the consent ask and accept that a declined share uses an action, as `pandemic_lite.kmj` does.

### Free negotiation and table talk

- **Status.** Decided in 0.3.
- **Choice.** Out of scope, by decision D3 of the draft 0.3 plan: free text cannot be enumerated as moves. The specs do not change. Trades are fixed offers, and clues come from fixed sets, as in `catan.kmj`, `codenames.kmj`, `diplomacy_orders.kmj`, and `pandemic_lite.kmj`. Table talk stays outside the rules. Source: [gap summary S28](../research/gaps/summary.md#s28).
- **Alternatives.** Free text in the rules state, which breaks enumerable moves.

### Answers that cannot change the result

- **Status.** Decided in 0.3.
- **Choice.** Out of scope, by decision D3 of the draft 0.3 plan: a short timed window is a real-time mechanic. The specs do not change. Every opponent answers every claim window, so that the set of players asked leaks nothing, as in `mahjong_calls.kmj`. A client setting may answer for a player who turned it on, outside the language. Source: [gap summary S29](../research/gaps/summary.md#s29).
- **Alternatives.** Ask only the players who can call, which shows who holds a call.

### The cost of checking a move

- **Status.** Changed in 0.3.
- **Choice.** The check of a move runs before `apply` accepts it, outside the resolution, and the resolution counts from the accepted move. Each act move, each order of a sheet, and each answer is one candidate check, on a step counter of its own with a budget equal to the step limit. A check that runs past its budget makes the move not legal, and the match goes on. When a simultaneous node reveals, each order is checked again in the same way, and an order whose check runs past its budget is void. A check charges what the canonical search charges in the candidate checks of the same tuple: the domains, `where`, `when`, and the trial of `after`. A test of membership in a domain and the check of an answer charge nothing. [SPEC.md section 12.8](../../specs/komaji/SPEC.md#128-step-limit), [section 13.2](../../specs/komaji/SPEC.md#132-how-each-construct-becomes-finite), [SEMANTICS.md section 8.4](../../specs/komaji/SEMANTICS.md#84-validating-a-move), and [section 9.2](../../specs/komaji/SEMANTICS.md#92-the-procedure). Source: [interrogate D1](../research/interrogate-determinism.md).
- **Why.** SEMANTICS.md put validation both inside the resolution and outside it, and called a `resolution_spent` that it never defined. Inside the resolution, a legal move with an expensive check and a cheap body faulted the match, and so did a timeout sheet of legal orders. Validation also charged one step for each comparison, so the move tree could list a move that validation rejected.
- **Alternatives.** Keep validation inside the resolution and turn a step overrun there into a rejection, which still lets an expensive check and a long body fault together. Or charge each comparison in the search and the move tree as well, which charges them for tests they never make.

### Budgets of nested checks

- **Status.** Changed in 0.3.
- **Choice.** A candidate check inside another one, such as the search of `can_act` inside `when`, gets the smaller of its own budget, the steps so far plus the step limit, and the budget of the outer check. A step overrun past the outer budget fails the outer check as a whole. [SEMANTICS.md section 8.2](../../specs/komaji/SEMANTICS.md#82-domains-and-the-canonical-search) and [SPEC.md section 13.2](../../specs/komaji/SPEC.md#132-how-each-construct-becomes-finite). Source: [interrogate D2](../research/interrogate-determinism.md).
- **Why.** The nested check replaced the outer budget with a new one. So `when heavy and can_act(B, current)` ran past its budget and stayed legal, while the same clause with its operands swapped was not legal.
- **Alternatives.** Narrow the budget but let a nested overrun only make the nested check false, which lets `not can_act(B, current)` stay legal after the outer budget ran out. Or forbid `can_act` in `where` and `when`, which also forbids a legal test that some games need, such as a move that must leave the opponent a reply.

### A step budget for each page of the move tree

- **Status.** Changed in 0.3.
- **Choice.** A page of the move tree runs within one step budget equal to the step limit, and the integers that a lazy range produces count toward it. Every candidate check in the page gets at most what is left of it. When the budget runs out, the page returns the children it has found and reports that more follow. `start` is a position among the candidates of the node, not a count of children, and the page reports the `start` of the next page, so each page goes on where the last one stopped. A candidate that runs past the budget of a whole page is not listed, so every page moves on. A page follows the canonical search, so it stops at the same candidate in every engine. The client protocol gains `start` in `expand` and `next` in `tree`. [SEMANTICS.md section 8.3](../../specs/komaji/SEMANTICS.md#83-the-move-tree), [SPEC.md section 13.4](../../specs/komaji/SPEC.md#134-budget), and [contracts.md section 1](../../specs/takuza/contracts.md#1-the-engine-library). Source: [interrogate D3](../research/interrogate-determinism.md).
- **Why.** A page charged nothing to any resolution and had no bound of its own. A domain of two million integers with a rare `where` ran a page for many times the step limit, and the checker only warns about such a decision (`W0304`).
- **Alternatives.** Keep `start` as a count of children, which makes every page run the candidates before it again, so the children past one budget of work appear on no page. Or give each child its own budget, which bounds a child but not a page with many candidates that fail.

### Steps of stored collections

- **Status.** Changed in 0.3.
- **Choice.** `coerce` charges 1 for each element of each list, set, and map that it walks. So every store, a `set`, an initializer, or the field values of `put`, charges the number of elements in the value it writes, nested ones included. `insert` and `append` walk only the new element. `put` charges the elements of the field values for each piece, and a cell field default charges them for each cell. A list literal charges 1 for each item. [SPEC.md section 12.8](../../specs/komaji/SPEC.md#128-step-limit), [SEMANTICS.md section 4.2](../../specs/komaji/SEMANTICS.md#42-steps), [section 4.6](../../specs/komaji/SEMANTICS.md#46-stores-and-clamping), and [section 5.3](../../specs/komaji/SEMANTICS.md#53-statements). Source: [interrogate D4](../research/interrogate-determinism.md).
- **Why.** A store, its coercion, and a list literal charged no element steps. `values(a, i => b)` returns `n` lists of `n` elements for `n` visits, so one resolution within the step limit stored a value of tens of tebibytes, and every engine had to encode and hash it.
- **Alternatives.** Charge the store for each element and `coerce` again for each integer that it clamps, which charges a list of integers twice for one walk. Or charge `values` and `concat` for the nested elements of their results instead of the store, which still leaves a store of a shared list unbounded. That charge was added later beside the store charge, for the locals ([Steps of nested values](#steps-of-nested-values)).

### Steps of nested values

- **Status.** Changed in 0.3.
- **Choice.** A node or statement that builds a list, set, or map charges the deep count of each value that it puts into it and did not build itself: an item of a list literal, an element of a source or an argument, the value of `MapFill`, or the result of a lambda. The deep count of a value is its elements, nested ones included. A store still charges the deep count of each copy that it writes. Binding a local charges nothing more. [SPEC.md section 12.8](../../specs/komaji/SPEC.md#128-step-limit), [SEMANTICS.md section 4.2](../../specs/komaji/SEMANTICS.md#42-steps), [section 4.6](../../specs/komaji/SEMANTICS.md#46-stores-and-clamping), [section 5.3](../../specs/komaji/SEMANTICS.md#53-statements), and [section 8.2](../../specs/komaji/SEMANTICS.md#82-domains-and-the-canonical-search). Source: [interrogate D7](../research/interrogate-determinism.md).
- **Why.** Binding a local is not a store, so the store charge of D4 does not reach the locals. `let b = values(a, i => a)` and `let c = values(a, i => b)` charge about `5n` steps and hold `n³` elements. A resolution that stops at an ask keeps them in `exec.frames`, which the state hash covers. So one resolution within the step limit left tens of tebibytes for every engine to encode. `subsets` of a list of lists did the same with `n²` steps. With the nesting charge, every value that a local, an ask, or a flow frame holds was paid for when it was built, and a result of scalars costs what it cost before.
- **Alternatives.** Charge only when a value is built and drop the store charge, which leaves a loop that stores one built value under many keys unbounded. Charge only when a value enters a place, a store or a local, and not when it is built, which needs a charge at every holder of the state, such as the remaining elements of a `for each`, the options of an ask, and the elements of a `per` node, and misses any that a later change adds. Or charge each local binding as well, which charges `let b = values(...)` twice. A frame holds one local per binder of its block, and the frames on the stack are bounded by the source, so the copies that locals hold stay within a bound that the source sets.

### The moment of an element charge

- **Status.** Changed in 0.3.
- **Choice.** A statement adds its element charge one element at a time, just before the work on that element. `put`, `move`, `remove`, `reveal`, `draw`, `roll`, and the set operations that take a collection all do so. `shuffle` and `random` charge their count at once, before they start. So a fault in the middle of a statement leaves the same steps in every engine. [SEMANTICS.md section 4.2](../../specs/komaji/SEMANTICS.md#42-steps) and [section 5.3](../../specs/komaji/SEMANTICS.md#53-statements). Source: [interrogate D5](../research/interrogate-determinism.md).
- **Why.** The element charges of `put`, `move`, `remove`, and `reveal` named no moment, and `draw` charged after each piece. The steps of a check stay charged after a candidate fault, so `put 9000 token to shelf` into three slots cost three steps in one engine and 9,000 in another, and only one of them reached the step limit.
- **Alternatives.** Charge the whole count before the statement starts, as an expression charges before it builds a collection, which charges pieces that a fault keeps from being made.

### Steps of `longest_trail`

- **Status.** Changed in 0.3.
- **Choice.** At each trail of two or more cells, `longest_trail(S, P)` evaluates `P` on the last cell before it looks at the adjacency list, also when no cell can extend the trail. When `P` holds, it reads the adjacency list and charges its size at every read, also when no cell of it extends the trail. [SEMANTICS.md section 4.4](../../specs/komaji/SEMANTICS.md#44-built-in-functions). Source: [interrogate D6](../research/interrogate-determinism.md).
- **Why.** The text left open whether `P` runs at a trail that cannot grow and whether a read that adds no cell is charged. The four readings charged 21 to 33 steps for a row of three cells.
- **Alternatives.** Evaluate `P` and charge the list only when a cell can extend the trail, which makes the engine find the next cells before it may charge for them.

## Visibility

### Owner of pieces in global zones

- **Status.** Decided in 0.1.
- **Choice.** In a global `owner_only` zone, each piece's `owner` field decides who sees it. SPEC.md section 14.1.
- **Why.** It allows boards where each player sees only their own pieces.

### What waiting players see

- **Status.** Decided in 0.1.
- **Choice.** Other players see only "waiting for Alice", not the ask name or prompt. The checker warns when whether an ask happens depends on hidden data (`W0804`).
- **Alternatives.** Show the prompt to everyone, which helps new players follow the game but leaks branches.

### What other players can infer

- **Status.** Decided in 0.1.
- **Choice.** Every player sees when a turn ends because the player had no legal move, and when a player is left out of a simultaneous node. The checker warns (`W0804`) when hidden information decides either fact.
- **Why.** At a real table these facts are public too: a player who cannot follow suit has to show it. Making it an error would reject many card games.
- **Alternatives.** An error, or a rule that the engine always asks the player to confirm a pass, which hides the reason but not the outcome.

### The seed inside the state

- **Status.** Decided in 0.1.
- **Choice.** The state holds the random stream key. Snapshots are stored encrypted, a state is never sent to a client, and state hashes reach clients only after the match. SPEC.md section 12.1.
- **Why.** `apply(state, move)` must be a pure function. A hash of a small hidden state could be matched by trying every possible state.
- **Alternatives.** Keep the key outside the state and pass it to `apply`, which keeps snapshots free of secrets.

### Visibility for a set of seats

- **Status.** Changed in 0.3.
- **Choice.** A zone or a variable may be `shown to S`. The seat set `S` is a `list of Player` that reads only what the lobby fixes, with `owner` as the owner of the declaration (`E0806`). The engine evaluates it once when the match starts, and it never changes. A player in `S` sees every piece with every field, and every other player sees handles. `public`, `hidden`, and `owner_only` are seat sets too. A move between two `hidden`, `owner_only`, or `shown to` containers keeps the reveal set and adds the seats that saw the piece. A spectator sees only what every seat sees. The checker adds the label `Group(g)` between `Public` and `Secret`, and two different groups join to `Secret`. It proves that the deciding player is in a set from distinct facts, value facts of per-player options, and public guards in `when`. The enum cover keeps `W0804` off a clue that names a value of the hand. `hanabi.kmj` shows each hand `shown to others(owner)`, and a clue names a color or a number. `codenames.kmj` shows the key `shown to players where .role == spymaster`. [SPEC.md section 14.1](../../specs/komaji/SPEC.md#141-zone-visibility), [SPEC.md section 14.7](../../specs/komaji/SPEC.md#147-spectators), [CHECKER.md section 9.1](../../specs/komaji/CHECKER.md#91-labels), and [SEMANTICS.md section 11.2](../../specs/komaji/SEMANTICS.md#112-visibility-of-a-piece). Source: [gap summary S08](../research/gaps/summary.md#s08). Arena report: [seat-visibility](../research/arena/seat-visibility.md).
- **Why.** Hanabi and Codenames both name a fixed group of seats. With reveals, the checker cannot prove what a seat sees, so a clue that read the hand was `E0802`, and a move or a shuffle dropped the key without a diagnostic. A set fixed at the start keeps the labels static and the handle rules of SPEC.md section 14.3 as they are. A spectator who saw a Hanabi hand could tell its owner what it holds, and the delayed full-information stream still shows the whole table.
- **Alternatives.** Keep `hidden` zones with reveals, which the checker ignores. Or let the option rule track reveals. Or `others_only`, which fits Hanabi and not Codenames. Or a set that can change during the match, which needs new handles for every piece at each change. Or atom sets in the labels, which join more precisely than any source game needs. Or spectators who see what a player who owns nothing sees, which shows every Hanabi hand. The [arena report](../research/arena/seat-visibility.md) gives the reasons.

### Reveals across hidden moves

- **Status.** Changed in 0.3.
- **Choice.** A move between two containers that are each `hidden`, `owner_only`, or `shown to` keeps the reveal set of the piece, and adds the owner of the piece in the old container when that container is `owner_only`, or its seat set when that container is `shown to`. [Visibility for a set of seats](#visibility-for-a-set-of-seats) added `shown to` to this rule. A shuffle still clears the set, and so does a move from or to any other zone. The piece still gets a new epoch, so only the viewers who cannot see it get a new handle. [SPEC.md section 14.1](../../specs/komaji/SPEC.md#141-zone-visibility), [section 14.3](../../specs/komaji/SPEC.md#143-piece-identity-in-projections), and [SEMANTICS.md section 5.4](../../specs/komaji/SEMANTICS.md#54-moving-a-piece). Source: [gap summary S14](../research/gaps/summary.md#s14).
- **Why.** At a table, a card that passes face down from one hand to another stays known to everyone who saw it, and to the player who held it. The King of `love_letter.kmj` trades two hands, and a third player who saw one of the cards with a Priest keeps that knowledge. A shuffle still hides every card, because nobody can follow one through it.
- **Alternatives.** Keep clearing the reveal set, and reveal the piece again by hand. Or keep the set without adding the old owner, so the player who gave the card needs a reveal to remember it.

### Tokens of pieces in variables

- **Status.** Changed in 0.3.
- **Choice.** A token is made from the handle key, the viewer, the place, the piece id, and the store count of the place. Each variable slot, piece field, and cell field has a store count in the state, 0 when the place is created, and each `set` adds 1. So a token changes only when a `set` writes its place, and never when the piece moves or its zone is shuffled. A removed piece in a record has the store count 0. [SEMANTICS.md section 4.6](../../specs/komaji/SEMANTICS.md#46-stores-and-clamping), [section 11.4](../../specs/komaji/SEMANTICS.md#114-project), and [SPEC.md section 14.3](../../specs/komaji/SPEC.md#143-piece-identity-in-projections). Source: [interrogate S3](../research/interrogate-secrecy.md).
- **Why.** The token held the epoch of the piece, which changes exactly when the piece moves or its zone is shuffled. A viewer who saw the token of a public variable change at the moment a hidden card was drawn learned which card the variable held. The store count changes only through the `set`, which the rules write for a public variable in plain sight.
- **Alternatives.** A token without a count, which shows that a `set` stored the same hidden piece again. A count that grows only when the value changes, which shows the same. One store count for the whole state, which would show a `set` of a hidden variable through every public token.

### Reveals into count_only zones

- **Status.** Changed in 0.3.
- **Choice.** In an effect body, `reveal X to players` makes the face of `X` known for the rest of the body only when the origin of `X` at the reveal holds no `count_only` zone. That origin holds the destinations of the earlier moves of `X` in the body. [CHECKER.md section 9.6](../../specs/komaji/CHECKER.md#96-knowledge-in-effect-bodies) and [SPEC.md section 14.6](../../specs/komaji/SPEC.md#146-the-option-visibility-rule). Source: [interrogate S5](../research/interrogate-secrecy.md).
- **Why.** The checker read the origin where `X` was bound. After `move c to vault` with a `count_only` vault, the reveal showed nothing, and the checker still treated the face as public.
- **Alternatives.** Make a reveal of a piece that can be in a `count_only` zone an error, which also rejects a reveal on a branch where the piece stayed in a hand. Or show a piece in a `count_only` zone to the reveal set, which [SPEC.md section 14.1](../../specs/komaji/SPEC.md#141-zone-visibility) does not do.

### Scalar answers of asks

- **Status.** Changed in 0.3.
- **Choice.** Every viewer receives the answer of an ask of enum members, integers, booleans, or players, or lists of these, as itself. So the values such an ask can choose from, and its count, must be `Public`, even when the asked player may see them (`E0802`). A top-level `where` on the options is left out, because it only limits what the asked player may choose. With `pick order`, the `where` counts too, because the answer holds every option. An ask of pieces keeps the test of the asked player. [CHECKER.md section 9.7](../../specs/komaji/CHECKER.md#97-the-option-rule-e0802) and [SPEC.md section 14.5](../../specs/komaji/SPEC.md#145-decisions-in-projections). Source: [interrogate S4](../research/interrogate-secrecy.md).
- **Why.** The option rule tested the values against the asked player only. `pick order from current.codes` with an `owner_only` list passed, and its answer sent the whole list to every viewer.
- **Alternatives.** Count the `where` too, which rejects the trade reply of `catan.kmj` and the calls of `mahjong_calls.kmj`, where a player chooses to show that they hold the tiles. Or project a scalar answer to the asked player only, which hides a public declaration, such as a trade reply, from the table.

### Identity of hidden pieces in option sets

- **Status.** Changed in 0.3.
- **Choice.** A comparison of two pieces, `in` on a piece, `.location`, `.position`, and `is` have the label of the place of the piece: `Secret` in a `hidden` or `count_only` zone, `Owner(t)` in an `owner_only` zone, `Group(S)` in a `shown to S` zone, and `Public` in a `public` zone, joined over the origin. A variable of piece type has the origin `Unknown`. In an effect body, a `move` or `draw` adds its destination to the origin of each local it can take, for the reads after it. [CHECKER.md section 9.4](../../specs/komaji/CHECKER.md#94-read-labels), [section 9.6](../../specs/komaji/CHECKER.md#96-knowledge-in-effect-bodies), [SPEC.md section 14.3](../../specs/komaji/SPEC.md#143-piece-identity-in-projections), and [section 14.6](../../specs/komaji/SPEC.md#146-the-option-visibility-rule). Source: [interrogate S1](../research/interrogate-secrecy.md).
- **Why.** These reads were `Public`. A public variable, a local bound before a shuffle, or a comparison of pieces let the legal moves follow a hidden card through a shuffle or into a `count_only` zone, although the projection gives the card a new handle or a token there.
- **Alternatives.** Keep the reads `Public` until the zone of the piece is shuffled, which every player can follow for a handle but not for a token, and which needs the checker to know which handle a viewer holds. Or forbid piece variables in option sets, which also rejects a variable that names a piece of a public board.

## Views

### Inheritance scope

- **Status.** Fixed by the design notes.
- **Choice.** `view mobile extends desktop` may declare only `layout`. SPEC.md section 15.10.
- **Why.** The design notes fix it this way. It keeps the rules of play identical on every screen.
- **Alternatives.** Allow a child to add or replace `on` bindings, because drag works poorly on small screens.

### Breakpoints

- **Status.** Decided in 0.1.
- **Choice.** Each view has a `when` condition on `width`. The creator sets the threshold, and the player can force a view in the client settings.
- **Interpretation.** TASK.md says the threshold can be changed in settings. This draft reads "settings" as the creator's source and the player's forced view. If a player must be able to change the number itself, named breakpoints are needed.
- **Alternatives.** Named breakpoints in the header, such as `breakpoints: mobile 720`, which a lobby setting can change.

### Tap and select on the same elements

- **Status.** Changed in 0.2.
- **Choice.** A tap runs the `tap` binding. A long press or a secondary click starts selection mode for the `select` binding. SPEC.md section 15.5.
- **Why.** Photo apps and file managers use the same gesture split, so players know it.
- **Alternatives.** A checker error, or a mode switch in the view.

### Where buttons appear

- **Status.** Changed in 0.2.
- **Choice.** `on button TEXT` puts the button in the action bar. The layout places the action bar with an `ActionBar` part. Without one, the action bar sits under the `Prompt`.
- **Alternatives.** A `Button` part in the layout that a binding names, like a custom part instance.

### View access to rules functions

- **Status.** Decided in 0.1.
- **Choice.** A view may call a rules `fn` only when every read in it is public (`E0803`).
- **Alternatives.** Allow reads that are visible to `me`, which needs the checker to prove visibility for `me` as it does for the deciding player.

### `can_act` in views

- **Status.** Changed in 0.3.
- **Choice.** `can_act` is a rules-only built-in. A view that calls it is `E0101`, and a view that calls a rules `fn` that calls it is `E0803`. [CHECKER.md section 2.5](../../specs/komaji/CHECKER.md#25-built-in-names-e0103), [section 9.10](../../specs/komaji/CHECKER.md#910-functions-called-from-views-e0803), and [SPEC.md section 15.2](../../specs/komaji/SPEC.md#152-view-scope). Source: [interrogate S6](../research/interrogate-secrecy.md).
- **Why.** `can_act(play, p)` for another player reads the hand of `p` through the option set of `play`. The view has only the projection of `me`, so the client cannot compute the value, and a host that computed it would send `me` a fact about that hand. No source game calls `can_act` in a view.
- **Alternatives.** Allow it when the label of the option set is `Public` for `me`, which needs the client to run the legal move search on its projection. Or let the host send `can_act` of the viewer's own actions, which the move tree of the decision already gives.

### Types for text and colors in views

- **Status.** Changed in 0.2.
- **Choice.** Views have the types `text` and `color`. A color is a seat color, a theme color name, or `"#rrggbb"`. Custom part props can use both types. SPEC.md section 15.2.

### Positions of graph nodes

- **Status.** Changed in 0.2.
- **Choice.** `Graph(board, layout: "layouts/board.json")` reads node positions from a package file. The studio has an editor that places nodes over the background image.
- **Why.** Positions are art, not rules, and a map with many nodes does not fit in view source.
- **Alternatives.** A `positions:` prop with a map literal in the view.

### Drops and taps that overlap

- **Status.** Decided in 0.1.
- **Choice.** A drag onto an unnamed container zone drops on any part that shows the zone, even when it is empty. A tap on a piece on a cell goes to the piece binding when both are live. SPEC.md section 15.5.
- **Alternatives.** A view-level priority list of bindings.

### Two taps or two drags on one element

- **Status.** Changed in 0.3.
- **Choice.** When several `tap` bindings are live on one element, the first in written order runs. A binding is live only when it produces a legal move with the element, so one without a legal move never takes the tap. Generated bindings come after every written binding, in the order of their actions. The same rule holds for several `drag` bindings that are live on one dragged piece and one drop target. [SPEC.md section 15.5](../../specs/komaji/SPEC.md#155-gesture-bindings). Source: defect D07 of the [gap summary](../research/gaps/summary.md#defects-found-while-porting).
- **Why.** Generated bindings make the overlap common, and `go.kmj`, `catan.kmj`, and `pandemic_lite.kmj` all met it. `diplomacy_orders.kmj` binds two drags from one unit to one province, one for a move and one for a retreat. Written order is visible in the source, and the legal-move test keeps a binding from blocking the one that would work.
- **Alternatives.** A checker error for two `tap` bindings on one source, which forbids common views. Or a menu that asks which action to run, which adds a step to every tap.

### Animation without a visible place

- **Status.** Changed in 0.2.
- **Choice.** The piece slides to or from the `PlayerArea` of the zone's owner. For a global zone, or when that `PlayerArea` is not shown, it fades. A `count_only` zone animates only its count. SPEC.md section 15.8.

### Size of children in `Free`

- **Status.** Changed in 0.2.
- **Choice.** Optional `w:` and `h:` in layout units. Without them, the child takes its natural size. SPEC.md section 15.3.

### Track

- **Status.** Decided in 0.3.
- **Choice.** `Track` keeps the props of [builtin-parts.md](../../specs/komaji/builtin-parts.md#track). pandemic_lite.kmj shows its outbreak count with `Track(outbreaks.count, length: 9, title: ...)`.
- **Why.** The entry waited for an example, and the stress games of draft 0.3 gave one.
- **Alternatives.** Leave scoring tracks to `Counter` and custom parts.

### Parts found missing by the stress games

- **Status.** Changed in 0.3.
- **Choice.** A `Text` part with a positional `display` value and a `color` prop. A slider with a confirm button in `Prompt` for an argument or a `pick 1` over an integer range. A `flip` prop on `Grid` and `HexGrid` that turns the zone by 180 degrees. `PlayerArea` displays its player as an element, so the options of an ask over players are live on the shown areas. A `group_by` prop on `Row` that draws pieces with equal keys together and reads only public fields. [builtin-parts.md](../../specs/komaji/builtin-parts.md), [SPEC.md section 15.6](../../specs/komaji/SPEC.md#156-highlighting-and-blocking), [section 15.7](../../specs/komaji/SPEC.md#157-prompts), and [CHECKER.md section 10.5](../../specs/komaji/CHECKER.md#105-view-expressions). Source: [gap summary S25](../research/gaps/summary.md#s25).
- **Why.** Each is a common table element that the stress games built from stand-ins: roles and clue words in counter titles, a custom bet slider whose fallback lost the binding, a board seen from one side only, target players chosen from buttons, and one flat row of melds. `codenames.kmj`, `chess.kmj`, `holdem.kmj`, and `mahjong_calls.kmj` now use the new parts and props. `love_letter.kmj` needs no change, because its asks over players become live on the areas it already shows.
- **Alternatives.** Leave each to a custom part.

### Optional values in views

- **Status.** Changed in 0.3.
- **Choice.** A `display` prop and a string interpolation accept an optional value, and `none` draws nothing. A `display` prop that receives `none` does not fall back to its default. Interpolation is defined for `int`, in decimal, for `bool`, as `true` or `false`, and for enums, and any other type is `E0201`. [SPEC.md section 3.6](../../specs/komaji/SPEC.md#36-literals), [CHECKER.md section 10.5](../../specs/komaji/CHECKER.md#105-view-expressions), and [builtin-parts.md section 1.2](../../specs/komaji/builtin-parts.md#12-prop-types). Source: [gap summary S26](../research/gaps/summary.md#s26). This also fixes defect D06 of the summary.
- **Why.** A field never narrows, so a view cannot test an optional field and then show it. `hanabi.kmj` now keeps its clues as `Color?` and `(1..5)?` fields, with no integer stand-ins.
- **Alternatives.** Keep integer stand-ins for optional values.

## Custom parts

### Parts as look templates

- **Status.** Changed in 0.2.
- **Choice.** builtin-parts.md section 7 defines how a look passes the piece to a custom part. A custom look gets no pointer input, because the zone part around it handles gestures. A view shows at most 64 custom look instances at once, and further pieces use the fallback. SPEC.md section 15.4.
- **Open.** Whether one frame per zone part can draw all its pieces, which would remove the limit.

### Text props for custom parts

- **Status.** Changed in 0.2.
- **Choice.** Custom part props can have the view type `text`. The host resolves the text to the player's language before it sends the props.

## Platform

### Full-information spectators

- **Status.** Open, platform.
- **Choice.** Spectators get the public projection. A match may offer a delayed full-information stream. architecture.md section 5.
- **Open.** The right default delay, and whether eliminated players may watch with full information.

### Bot determinization

- **Status.** Open, platform.
- **Open.** A bot samples hidden states that match its projection. To fill hidden zones, the sampler must know which pieces exist. In most games the created pieces follow from `setup` and the IR. In games that create pieces during play, the sampler needs a public record of what was created. A projected `enter` event from a `put` already gives that record, but the draft does not say whether it reveals the component type of a piece created into a hidden zone.

### Watchdog and budgets

- **Status.** Open, platform.
- **Choice.** A 2-second heartbeat. The memory budget is not set yet.
- **Revisit when.** The client prototype can measure typical parts.

### Implementation languages

- **Status.** Decided.
- **Choice.** Rust for the engine, compiler, language server, bots, and all server services. TypeScript for the client, studio, and custom parts. [spec/tech-stack.md](tech-stack.md).
- **Why.** One Rust engine runs natively on servers and as WebAssembly in browsers. In the benchmark it ran about 3 times as fast as the same interpreter in TypeScript, and about 1.8 times as fast as WebAssembly.
- **Alternatives.** TypeScript for everything. TypeScript first and Rust later. Elixir for match hosting.
- **Revisit when.** Writing Rust slows development more than the speed gain is worth, or one region needs a cluster of match hosts.

### Interpreter design

- **Status.** Open, implementation.
- **Open.** The benchmark used a tree-walking interpreter that allocates a list for every filter. Compiling the IR to flat bytecode, and reusing buffers, would be faster. Measure before choosing, with the benchmark in [bench/interpreter/](../../bench/interpreter/) as the starting point.

### Lobby and registry language

- **Status.** Decided.
- **Choice.** Rust, like the match host.
- **Alternatives.** TypeScript on Node for these simple services, with types generated from the Rust definitions.

### Mobile apps

- **Status.** Open, platform.
- **Open.** The client starts as a progressive web app. A native shell, such as Tauri 2 or Capacitor, waits until app-store distribution is needed.

### Engine performance

- **Status.** Open, implementation.
- **Open.** architecture.md section 9 estimates that 100,000 steps take a few milliseconds. It is a guess until the first engine runs the examples.

### Move encoding

- **Status.** Decided.
- **Choice.** JSON messages in this draft.
- **Alternatives.** A binary encoding for mobile networks, with the same meaning.
