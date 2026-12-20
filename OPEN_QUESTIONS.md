# Open questions

This file lists every choice that draft 0.1 made without a final decision. Each entry gives the provisional choice, the reason for it, the alternatives, and the place in [spec/SPEC.md](spec/SPEC.md) or [spec/PLATFORM.md](spec/PLATFORM.md) that depends on it. Entries are grouped by area. The first group holds the points where the fixed design rules pulled against each other.

## Conflicts between fixed rules

### Stable piece ids against hidden information

The fixed design says parts have identifiers so that the client can animate them. A stable id on a hidden card lets a client follow the card through a shuffle.

- **Choice.** A viewer sees a hidden piece as a handle. The handle changes when the piece enters a container the viewer cannot see, when its zone is shuffled, and when a reveal ends. It stays the same while the piece stays in one hidden container. SPEC.md section 14.3.
- **Why.** Animation still works for every move, and a shuffle breaks every link between old and new handles.
- **Alternatives.** Change the handle on every move of a hidden piece, which also hides which card in an opponent's hand they just drew. Or let each zone declare whether its hidden pieces keep handles.
- **Revisit when.** A game needs hands that the owner can rearrange in secret, such as a game where the position of a card in a hand matters.

### The legal move set leaks information

The fixed design asks the engine to list and highlight every legal move. If legality depends on hidden data, the highlight shows that data.

- **Choice.** The option visibility rule: everything that decides a player's options must be visible to that player. The checker proves it statically and treats reveals as absent. SPEC.md section 14.6, error `E0802`.
- **Why.** It closes the leak at compile time, and it fits the requirement for static analysis.
- **Alternatives.** Check at run time against the deciding player's projection, which accepts more games but cannot be checked before publishing. Or let an action opt in with a keyword when the leak is part of the game design.
- **Revisit when.** A real game needs a legality test on revealed cards. The rule then needs flow-sensitive tracking of reveals.

### Replays need the seed, and the seed predicts hidden cards

The state must be a function of the setup, the seed, and the history. A client that knows the seed can compute the deck order.

- **Choice.** The seed stays on the server during the match. The server publishes its SHA-256 at the start and the seed at the end. The random stream is ChaCha20, because players can see dice results and a plain generator would let them rebuild its state. SPEC.md section 12.7.
- **Why.** Replay works after the match, and players can verify that the server did not change the results.
- **Alternatives.** A commit-reveal scheme where every player adds randomness, which removes the need to trust the server. It costs a round trip at every random event, so the draft leaves it out.

### Example file headers against "no comments"

TASK.md asks each example to begin with a note on what it tests. The project owner asked for no comments.

- **Choice.** The examples contain no comments. The feature list for each example is the table in SPEC.md section 19.
- **Alternatives.** One header comment per file. Or a header key such as `demonstrates:` that tools read and players never see.

## Syntax

### Blocks end their header line with a colon

- **Choice.** Every block header ends with `:`, as in Python. The one inline form is `ask P: pick ...`, plus `end when C: outcome`.
- **Why.** The parser never has to guess where an expression ends and a block starts.
- **Alternatives.** Drop the colon and rely on the line break alone.

### Keywords are reserved

- **Choice.** All 95 keywords in SPEC.md section 3.5 are reserved, even in field and prop names.
- **Why.** The lexer stays simple. Running the examples through a parser built from the grammar found five clashes in the first draft: `label`, `flow`, `turn`, `rank`, and `reveal`. A sixth, `slots`, followed. The examples were changed to `title:`, `flow_done`, `turn_number`, `value`, and `offer`. The independent review found more clashes in the spec text itself, and they were renamed: the members `.zone` and `.cell` became `.location` and `.position`, and the events `shuffle`, `reveal`, and `roll` became `shuffled`, `revealed`, and `rolled`.
- **Alternatives.** Contextual keywords, which let `rank` be a field name. That costs a more complex lexer and more ambiguous error messages.
- **Revisit when.** Creators report that common board-game words are unusable. `rank`, `turn`, and `round` are the likely ones.

### Implicit subject

- **Choice.** `.field` and `it` refer to the element in `where`, query built-ins, `look`, `rank by`, and `skip when`. `S as x` names an element without changing the subject. SPEC.md section 6.3.
- **Why.** The example query `max_by(players, .score)` from the design notes reads well. A leading dot keeps bare names unambiguous.
- **Alternatives.** Bare names, as in `cells where empty`, which collide with variables. Or explicit lambdas such as `c => c.empty`, which are longer.

### A zone stands for its elements

- **Choice.** In a collection position, a container zone means its pieces, a spatial zone means its cells, and a cell means its pieces. SPEC.md section 4.8.
- **Why.** `pick 1 from market` and `place(c in board where .empty)` need no `.pieces` or `.cells`.
- **Alternatives.** Always write `.pieces` and `.cells`. That is clearer to new readers and longer everywhere.

### Destinations use `to`

- **Choice.** `move X to D`, `put T(...) to D`, `draw N from Z to D`. The bottom of a stack is `bottom(z)`.
- **Why.** One preposition for all destinations. `in` is the membership operator, so `put X in c` would be ambiguous. `bottom` as a keyword would break the `bottom:` slot of `Table`.
- **Alternatives.** `onto` for cells and `into` for zones.

### Dice notation

- **Choice.** `roll d6` and `roll 2 d6`. The checker reads `dK` from a name.
- **Alternatives.** `roll 1..6`, which needs no special name. Or die components with declared faces, for custom dice.
- **Revisit when.** A game needs dice with symbols. Die components are then needed.

### Language codes

- **Choice.** Lowercase BCP 47 primary subtags as names, with `_` for longer tags: `zh_Hant`.
- **Alternatives.** Quoted tags such as `"zh-Hant"`. Or labels in separate translation files, which suits community translation.

## Types

### Integer width and range violations

- **Choice.** `int` is signed 32-bit. Overflow and storing a value outside a range type are rule faults. The checker warns (`W0205`) when an increment can push a value past its range. The examples use `int` for values that only grow, such as coins in `gem_market.kmj`.
- **Why.** Silent clamping hides bugs that the fuzzer would otherwise find.
- **Risk.** A rule fault voids the match. If a player can reach a fault on purpose, for example by hoarding coins past `99`, that player can void any match they are losing. The review found this in the first draft of `gem_market.kmj`.
- **Alternatives.** Saturating arithmetic for range types, which is convenient for "lose up to 2 coins".

### Map keys

- **Choice.** `map K to V` exists, with keys limited to `bool`, enums, ranges, and `Player`. Every key has a value from the start.
- **Why.** `harvest_hall.kmj` needs resource stocks addressed by a chosen resource.
- **Alternatives.** Leave maps out and use one variable per key, which breaks "sell 2 of the resource the player chooses".

### No strings in rules state

- **Choice.** Rules state holds no strings. Text exists only in labels and views.
- **Why.** Display names and translations stay out of the deterministic state.

## Rules semantics

### Ask on too few options

- **Choice.** `pick N` with fewer than `N` options is a rule fault. The creator guards it with `where`, `when`, or `if`. A pick with exactly one valid answer resolves without asking, but only when the checker proves that the option set reads only public data. Otherwise the engine asks anyway, so that other players cannot tell from the speed of the answer that only one option existed.
- **Alternatives.** Return fewer elements, which forces every caller to handle a short result. Or make a legal action illegal when its effect would hit an impossible ask, which needs look-ahead through other players' choices.

### Parameter names inside their own domain

- **Choice.** Inside its own `where`, a parameter's name refers to the candidate element, the same as `.` and `it`. SPEC.md section 9.
- **Why.** `o in current.hand where o.effect != trade` reads naturally, and two examples were written that way before the rule existed.

### Ask names

- **Choice.** An ask is named by its `let` binding and its enclosing action, procedure, or named trigger: `play.victim`. A trigger with an `ask` needs `as NAME`.
- **Alternatives.** A separate name on every ask, such as `ask victim_choice current: ...`.

### Trigger timing and order

- **Choice.** One first-in, first-out queue. Matching happens when the event is raised, in source order, and the `when` condition is evaluated then. The queue runs after each effect statement of an action body, a flow `do` block, or `setup`. Trigger bodies run to completion, and their events join the end of the queue. SPEC.md section 12.4.
- **Why.** "Whenever X, do Y" happens right after X. The order is fixed and breadth-first. Evaluating the condition at raise time makes threshold triggers such as "the third gem of a color" fire once.
- **Flow events.** The events the flow raises, such as `turn_end`, are drain points too. Their triggers run before the end check that follows. Inside a trigger, `current` is the player who was current when the event was raised.
- **Alternatives.** Run triggers after the whole action, which is simpler but makes "refill the market" wait until after a later ask. Depth-first order, where a trigger's own triggers run inside it. Evaluating the condition when the trigger runs.

### Refill of an empty deck

- **Choice.** A zone option `refill from Z`. `draw` refills and shuffles in the middle of a draw.
- **Why.** A trigger on "deck is empty" runs only after the `draw` statement, which is too late for `draw 3` from a deck of 2.
- **Alternatives.** Let triggers run inside a statement, which breaks the timing rule above.

### Zone capacity

- **Choice.** Cells have no capacity. `slots` hold one piece each. Rules enforce other limits with `where`, as `harvest_hall.kmj` does with `capacity(.node)`.
- **Why.** A `capacity` keyword would have taken the name from creators. The first draft hit this clash in `harvest_hall.kmj`.
- **Alternatives.** A capacity option with another keyword, which turns over-filling into a rule fault.

### Graph edges

- **Choice.** A `graph E` zone has one node per enum member and no edges in this draft.
- **Alternatives.** Edge lines in the zone block, such as `edge forest - quarry`, or edges loaded from a package file for large maps.
- **Revisit when.** The first route-building example. It needs `adjacent` and `connected` on graphs.

### Loops that produce no decision

- **Choice.** A `turns` node finishes after a full cycle in which every player was skipped or had no legal move. SPEC.md section 8.2.
- **Why.** The review found that the first draft of `harvest_hall.kmj` looped forever with 3 or 4 players. The board filled up while workers stayed in pools, every turn ended at once, and the `until` condition never became true. The move limit cannot stop such a loop, because it makes no moves.
- **Alternatives.** A rule fault when a full cycle makes no move, which tells the creator about the bug instead of hiding it.

### A player with no legal move

- **Choice.** The turn ends, and the log says so. SPEC.md section 8.3.
- **Why.** The flow always makes progress.
- **Alternatives.** A rule fault, which forces the creator to declare `pass`. Or an `on stuck` handler.

### End checks and `current`

- **Choice.** End conditions are checked after each full resolution, after each `do` block, after each `turn_end`, and when the flow finishes. They cannot read `current`.
- **Why.** A game never ends in the middle of an effect. Without `current`, the clause means the same thing at every check point.
- **Alternatives.** An `end game` effect that ends the game at once.

### Simultaneous submissions

- **Choice.** A submission is final. Resolution runs in seat order from seat 0. A submission made illegal by an earlier one is void. SPEC.md section 12.6.
- **Alternatives.** Let players change their submission until the last one arrives. Resolve from the first player of the round instead of seat 0. Give the resolving code all submissions at once, which suits auctions and is how `sealed_bids.kmj` works around it, through the `bid` variable and `settle()`.

### Timeouts

- **Choice.** The engine takes the first legal move in canonical order.
- **Why.** The choice is deterministic, needs no extra syntax, and the creator controls it through domain order.
- **Alternatives.** A declared default move per decision. Or a uniformly random legal move, which needs randomness outside the seed or a second stream.

### Rule faults

- **Choice.** A fault rolls back the move and stops the match with no result. SPEC.md section 12.10.
- **Why.** The engine offered a move that it cannot resolve, so it cannot continue honestly.
- **Alternatives.** Reject the move and remove it from the legal set, which keeps the match going but hides the bug.

### Setup options

- **Choice.** The only setup option is the player count.
- **Alternatives.** Declared options such as `option variant: Variant = basic` in the header, chosen in the lobby and part of the initial setup. Many published games have variants.

### Seat order

- **Choice.** The lobby assigns seats. `players[0]` is seat 0. `clockwise` means ascending seat numbers.
- **Alternatives.** Shuffle seats with the seed, so that the first player is random and verifiable.

### Undo

- **Choice.** No undo. The history only grows.
- **Alternatives.** Undo with the agreement of every player, recorded as a branch in the history.

### Logs

- **Choice.** The engine builds the log from events. Komaji has no `log` statement.
- **Alternatives.** A `log TEXT` effect whose interpolated values the checker tests against the visibility of the log's audience.

## Visibility

### Owner of pieces in global zones

- **Choice.** In a global `owner_only` zone, each piece's `owner` field decides who sees it. SPEC.md section 14.1.
- **Why.** It allows boards where each player sees only their own pieces.

### What waiting players see

- **Choice.** Other players see only "waiting for Alice", not the ask name or prompt. The checker warns when whether an ask happens depends on hidden data (`W0804`).
- **Alternatives.** Show the prompt to everyone, which helps new players follow the game but leaks branches.

### What other players can infer

- **Choice.** Every player sees when a turn ends because the player had no legal move, and when a player is left out of a simultaneous node. The checker warns (`W0804`) when hidden information decides either fact.
- **Why.** At a real table these facts are public too: a player who cannot follow suit has to show it. Making it an error would reject many card games.
- **Alternatives.** An error, or a rule that the engine always asks the player to confirm a pass, which hides the reason but not the outcome.

### The seed inside the state

- **Choice.** The state holds the random stream key. Snapshots are stored encrypted, a state is never sent to a client, and state hashes reach clients only after the match. SPEC.md section 12.1.
- **Why.** `apply(state, move)` must be a pure function. A hash of a small hidden state could be matched by trying every possible state.
- **Alternatives.** Keep the key outside the state and pass it to `apply`, which keeps snapshots free of secrets.

### Full-information spectators

- **Choice.** Spectators get the public projection. A match may offer a delayed full-information stream. PLATFORM.md section 9.
- **Open.** The right default delay, and whether eliminated players may watch with full information.

### Bot determinization

- **Open.** A bot samples hidden states that match its projection. To fill hidden zones, the sampler must know which pieces exist. In most games the created pieces follow from `setup` and the IR. In games that create pieces during play, the sampler needs a public record of what was created. A projected `enter` event from a `put` already gives that record, but the draft does not say whether it reveals the component type of a piece created into a hidden zone.

## Views

### Inheritance scope

- **Choice.** `view mobile extends desktop` may declare only `layout`. SPEC.md section 15.10.
- **Why.** The design notes fix it this way. It keeps the rules of play identical on every screen.
- **Alternatives.** Allow a child to add or replace `on` bindings, because drag works poorly on small screens.

### Breakpoints

- **Choice.** Each view has a `when` condition on `width`. The creator sets the threshold, and the player can force a view in the client settings.
- **Interpretation.** TASK.md says the threshold can be changed in settings. This draft reads "settings" as the creator's source and the player's forced view. If a player must be able to change the number itself, named breakpoints are needed.
- **Alternatives.** Named breakpoints in the header, such as `breakpoints: mobile 720`, which a lobby setting can change.

### Tap and select on the same elements

- **Open.** A view that binds both `tap` and `select` to one hand has a conflict. `gem_market.kmj` avoids it by playing with `drag`. Options: a long press starts selection mode. A view-level mode switch. A checker error.

### Where buttons appear

- **Choice.** `on button TEXT` puts the button in the client's action bar.
- **Alternatives.** Let the layout place a `Button` part that the binding names, as with custom part instances.

### View access to rules functions

- **Choice.** A view may call a rules `fn` only when every read in it is public (`E0803`).
- **Alternatives.** Allow reads that are visible to `me`, which needs the checker to prove visibility for `me` as it does for the deciding player.

### Types for text and colors in views

- **Choice.** [builtin-parts.md](spec/builtin-parts.md) uses the prop types `string`, `text`, `display`, and `color`. SPEC.md section 4 does not define them, and views have no color literals.
- **Alternatives.** Add `text` and `color` to the view type system with literals such as `#e04040`. Or let colors come only from seat colors and named theme colors.

### Positions of graph nodes

- **Open.** `Graph(board, background: "art/board.png")` cannot line nodes up with the image, because nodes have no positions. Options: positions in the zone block in rules, which mixes layout into rules. A `positions:` prop with a map literal in the view. A layout file in the package.

### Drops and taps that overlap

- **Choice.** A drag onto an unnamed container zone drops on any part that shows the zone, even when it is empty. A tap on a piece on a cell goes to the piece binding when both are live. SPEC.md section 15.5.
- **Alternatives.** A view-level priority list of bindings.

### Animation without a visible place

- **Open.** SPEC.md section 15.8 does not say what animates when the old or new place of a piece is not shown by any part, or when the piece enters a `count_only` zone. A likely answer: slide to or from the edge of the screen nearest the player that owns the zone.

### Size of children in `Free`

- **Open.** `Free` gives positions but no sizes. Options: `w:` and `h:` props in layout units, or each part's natural size.

### Track

- **Open.** The platform list requires `Track`, but no example uses it. Its props in builtin-parts.md are provisional until a racing or scoring-track example exists.

## Custom parts

### Watchdog and budgets

- **Choice.** A 2-second heartbeat. The memory budget is not set yet.
- **Revisit when.** The client prototype can measure typical parts.

### Parts as look templates

- **Choice.** builtin-parts.md section 7 defines how a look passes the piece to a custom part.
- **Open.** One sandboxed frame per instance means one frame per piece when a custom part is a look template. Options: one frame per zone part that draws all its pieces, or a limit on the number of look instances. Pointer input on those frames must also reach the zone part around them.

### Text props for custom parts

- **Open.** Prop types are Komaji types, so a custom part cannot take a localized caption as a prop. parts-api.d.ts passes enum labels in the mount message. Options: allow `text` as a prop type, or let the part ask the host for labels by key.

## Platform

### Implementation languages

- **Choice.** Rust for the engine, compiler, language server, bots, and all server services. TypeScript for the client, studio, and custom parts. [spec/TECH_STACK.md](spec/TECH_STACK.md).
- **Why.** One Rust engine runs natively on servers and as WebAssembly in browsers. In the benchmark it ran about 3 times as fast as the same interpreter in TypeScript, and about 1.8 times as fast as WebAssembly.
- **Alternatives.** TypeScript for everything. TypeScript first and Rust later. Elixir for match hosting.
- **Revisit when.** Writing Rust slows development more than the speed gain is worth, or one region needs a cluster of match hosts.

### Interpreter design

- **Open.** The benchmark used a tree-walking interpreter that allocates a list for every filter. Compiling the IR to flat bytecode, and reusing buffers, would be faster. Measure before choosing, with the benchmark in [bench/interpreter/](bench/interpreter/) as the starting point.

### Lobby and registry language

- **Choice.** Rust, like the match host.
- **Alternatives.** TypeScript on Node for these simple services, with types generated from the Rust definitions.

### Mobile apps

- **Open.** The client starts as a progressive web app. A native shell, such as Tauri 2 or Capacitor, waits until app-store distribution is needed.

### Engine performance

- **Open.** PLATFORM.md section 14 estimates that 100,000 steps take a few milliseconds. It is a guess until the first engine runs the examples.

### Move encoding

- **Choice.** JSON messages in this draft.
- **Alternatives.** A binary encoding for mobile networks, with the same meaning.
