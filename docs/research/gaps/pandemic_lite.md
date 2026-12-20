# Pandemic (simplified)

Pandemic is a cooperative game. The players are a team that travels a map of cities, treats disease cubes, and collects city cards to discover cures. After each player's four actions, the player draws two cards from a player deck that hides epidemic cards, and then the infection deck places more cubes. A fourth cube of one color in a city causes an outbreak that spreads to the neighbours and can chain. Event cards in the player deck can be played at any time without spending an action. Everyone wins together with the last cure. Everyone loses together at the eighth outbreak, when a color runs out of cubes, or when the player deck cannot be drawn. The example is [examples/pandemic_lite.kmj](../../../examples/pandemic_lite.kmj), with a smaller map and fewer roles ([Shortened rules](#shortened-rules)).

| Id | Mechanic | Class | Criterion | Workaround in the example | Proposal | New construct | Decision |
| --- | --- | --- | --- | --- | --- | --- | --- |
| G1 | Event cards played at any time, also on another player's turn and between the steps of a turn | spec-change | common-and-finite | A window opens after each action and at the two points of the infect step, and asks every holder of an event at once. An event cannot interrupt a draw or the middle of an action, a player over the hand limit must discard an event and cannot play it instead, and every holder answers every window. | A window statement that offers one named action to every player with a legal move of it, in a fixed order, until all pass. A game opens a window at each step where its rules allow a reaction. | `ask each p in players where`, `on action_done(_, _) when not lost():` | [S01](summary.md#s01) |
| G2 | Playing an event does not use one of the four actions | spec-change | common-and-finite | None after draft 0.3. | A turn item that names the actions which `actions: N` does not count. | `free: play_event` | [S03](summary.md#s03) |
| G3 | One player's turn followed by fixed steps that ask players and start chain reactions | spec-change | common-and-finite | None after draft 0.3. | A flow node that gives one turn to one player, with the items of `turns`, so that the steps after it are plain `do` blocks. | `turn active:` | [S02](summary.md#s02) |
| G4 | Several kinds of piece in one place: cubes and pawns on one map, and city, event, and epidemic cards in one deck and hand | spec-change | common-and-finite | City, event, and epidemic cards are still one `PlayerCard` component with a `kind` field and optional `city` and `event` fields, read through `?.` or through a `let` and `!= none`. | Let `x is C` narrow a local to a piece of `C`, as `x != none` narrows, and give `S where it is C` the element type of `C`. | `is Cube`, `is Pawn` | [S07](summary.md#s07) |
| G5 | The city a pawn stands on | spec-change | common-and-finite | None after draft 0.3. | Type `.position` as a cell of `Z` when `Z` is the only spatial zone that can hold the piece's component. | `.position?.node` | [S04](summary.md#s04) |
| G6 | Everyone loses together | spec-change | common-and-finite | None after draft 0.3. | Check `winner E` against `list of Player` when `E` is a list literal. | `winner []` | [S10](summary.md#s10) |
| G7 | Sharing a card needs the other player's agreement | covered | - | `give` and `take` ask the other player with a `Consent` enum. A declined share still uses one of the four actions, and the declined move stays in the history as a move. | Let an answer reject the move that asked, so that the state returns to the moment before the move, as for a rule fault but without stopping the match. | `cancel` | [S27](summary.md#s27) |
| G8 | Look at the top cards of a deck and put them back in any order (Forecast) | spec-change | common-and-finite | None after draft 0.3. | An ask whose answer is an ordering of a collection. It has `S.count!` answers, and the move tree offers one position at a time. | `pick order from` | [S21](summary.md#s21) |
| G9 | Players talk freely to plan their moves | out-of-scope | free-text | None. Players talk outside the rules. | None | - | [S28](summary.md#s28) |
| G10 | Everyone wins together with the last cure | covered | - |  |  |  | [S33](summary.md#s33) |
| G11 | Open hands that every player sees | covered | - |  |  |  | [S30](summary.md#s30) |
| G12 | Outbreak chain reaction, where each city breaks out at most once per chain | covered | - |  |  |  | [S35](summary.md#s35) |
| G13 | Epidemic cards spread through the player deck, one in each pile | covered | - |  |  |  | [S34](summary.md#s34) |
| G14 | Epidemic: infect the bottom card of the infection deck, then put the shuffled discard on top | covered | - |  |  |  | [S34](summary.md#s34) |
| G15 | Roles with passive abilities and changed costs | covered | - |  |  |  | [S32](summary.md#s32) |

The covered rows work as follows.

- G10 is `end when won(): winner players`.
- G11 declares `hand` `public`, so no option set reads hidden data and no `E0802` or `W0804` can arise from the hands.
- G12 puts an `Outbreak` marker on the outbreak track, and an `enter` trigger on that track infects the neighbours. `infect_one` places no fourth cube. It adds the city to `outbroken` and puts the marker, so the next city of the chain sees the right count at once. The trigger raises itself, so the checker gives one expected `W0602` ([CHECKER section 6.3](../../../specs/komaji/CHECKER.md#63-trigger-cycles-w0602)). The chain ends because every marker adds a new city to `outbroken`.
- G13 uses two setup zones, `stock` and `pile`: `draw` a share into `pile`, `put` one epidemic, `shuffle`, and `move pile to player_deck`.
- G14 takes the bottom card with `first(infection_deck)`, because a stack lists its pieces from the bottom. `shuffle infection_discard` and `move infection_discard to infection_deck` put the discard on top.
- G15 stores the role in a per-player `var role: Role?`. The Medic's passive removal is an `enter` trigger on `world` that tests `m is Pawn`, and a test in `infect_one`. The Scientist's cost is `need(p)`. Roles are dealt with `random 1 from Role where not any(players as q, q.role == it)` for each player. `random 2 from Role` would give the roles in enum order, so seat 0 would always get the first role of the subset.

## Shortened rules

- The map has 12 cities in 3 colors instead of 48 cities in 4. The edge from Washington to Madrid stands in for the edge from New York to Madrid. A smaller map does not change any mechanic.
- Each color has 12 cubes instead of 24.
- The player deck has two city cards per city, and a cure takes 4 cards, 3 for the Scientist. The real game has one card per city and cures with 5, 4 for the Scientist. With 4 cities per color and one card each, a single discarded card would make a cure impossible.
- The roles are the Medic, the Scientist, the Researcher, and the Operations Expert. The Operations Expert's flight from a station is left out. The other three roles of the base game are left out.
- The limit of 6 research stations is left out.
- The infection deck has 12 cards, so it can run out. It declares `refill from infection_discard`, and an epidemic that finds it empty moves the discard back first. In the real game the deck of 48 cards does not run out.
- The `epidemics` option goes from 3 to 5. The real game uses 4 to 6.
- Seat 0 starts. The real game starts with the player who holds the most populous city.
- Events have the timing that G1 describes.

## Hand trace

No engine exists, so these traces follow the game file through the specification by hand.

### Move 1: an infection card starts an outbreak chain

Two players. Miami and Bogota hold 3 yellow cubes each, Mexico City holds 1, and Atlanta, Washington, and Sao Paulo hold none. No disease is cured. The flow is in the `do` block of phase `infect`, nobody holds an event, `quiet` is false, and `rate()` is 2. The top infection card is Miami.

1. `event_window()` evaluates `players where any(p.hand, .kind == event_card)` to an empty list. An `ask each` over an empty list binds an empty map and asks nobody ([SPEC section 7.2](../../../specs/komaji/SPEC.md#72-asks-to-several-players)).
2. `for each k in 1..rate()` takes the snapshot `[1, 2]` ([SEMANTICS section 5.3](../../../specs/komaji/SEMANTICS.md#53-statements)).
3. `infect_card()` draws Miami to `infection_discard`, binds `card`, clears `outbroken`, and calls `infect_one(miami, yellow)`. Miami has 3 yellow cubes, so the procedure adds Miami to `outbroken` and puts marker `o1` on `outbreaks`. `put` raises `enter(o1, outbreaks)`, and the trigger on `outbreaks` joins the queue ([SEMANTICS section 6.1](../../../specs/komaji/SEMANTICS.md#61-raising-an-event)).
4. The `put` statement is done, so the queue drains before the next statement ([SEMANTICS section 6.2](../../../specs/komaji/SEMANTICS.md#62-drain-points)). The trigger body visits `adjacent(world[miami])` by cell index: Atlanta, Washington, Mexico City, Bogota ([SEMANTICS section 1.4](../../../specs/komaji/SEMANTICS.md#14-seats-zone-instances-and-cells)). Atlanta and Washington get 1 yellow cube each, and Mexico City goes to 2. Each cube raises `enter(cube, world)`, which queues the Medic trigger. Bogota has 3, so it joins `outbroken` and marker `o2` is put. A trigger body has no drain point, so the three Medic triggers and `o2` wait in the queue in that order ([SPEC section 12.4](../../../specs/komaji/SPEC.md#124-resolving-a-move)).
5. The three Medic triggers find `m is Pawn` false and do nothing. `o2` runs. `adjacent(world[bogota])` is Miami, Mexico City, Sao Paulo. Miami is in `outbroken`, so it gets nothing. Mexico City goes to 3 and Sao Paulo to 1.
6. The second card of the step runs only now, with the chain finished.

The result is two outbreaks, 5 yellow cubes taken from `supply`, and Miami, Bogota, and Mexico City at 3. This matches the rules of the game. The breadth-first order gives the same result as the order a table would use, because a city breaks out once its count would pass 3, whichever neighbour sends the cube. The same code in an `on turn_end` trigger would put both infection cards before either chain spreads, which is why the steps are `do` blocks (G3).

### Move 2: an event card outside the action count, and the event windows (G1, G2, G3)

Three players. `active` is seat 1, who has spent three of four actions and holds One Quiet Night. Seat 2 holds Airlift. Seat 0 holds no event.

1. `turn active:` gave seat 1 one turn ([SPEC section 8.2](../../../specs/komaji/SPEC.md#82-turn-order)). Seat 1 plays `play_event(one quiet night)`. `resolve_event` discards the card and sets `quiet`. `play_event` is in `free`, so stage `Body` does not add 1 to `done` ([SEMANTICS section 7.5](../../../specs/komaji/SEMANTICS.md#75-turns)). `done` stays 3.
2. Stage `Body` raises `action_done`, and the trigger `on action_done(_, _) when not lost()` runs `event_window()`. Only seat 2 holds an event, so the `ask each` asks seat 2 alone, with `pick up to 1` over one card. [SEMANTICS section 5.5](../../../specs/komaji/SEMANTICS.md#55-asks) computes `lo = 0`, `hi = 1`, `m = 1`. Two answers are possible, so the engine waits for seat 2, even though the hand is public. Seat 2 answers `[]`.
3. Stage `Done` checks the end clauses, and stage `Choose` finds `done` below 4. Seat 1 plays `treat`. `done` becomes 4. The trigger opens the window again, and seat 2 answers `[]` again. At stage `Choose` the limit is reached, so the turn ends ([SPEC section 8.3](../../../specs/komaji/SPEC.md#83-turns)). The `Single` frame pops after its end check.
4. Phase `draw` draws two cards. Assume no epidemic and no hand over 7.
5. Phase `infect` calls `event_window()`, and seat 2 is asked a third time. `quiet` is true, so the step clears it and draws no infection card. `active` becomes seat 2. `repeat until won() or lost()` runs again, and `turn active:` gives seat 2 the next turn.

The trace disagrees with the game in two places. In the real game seat 2 could have played Airlift during seat 1's action, for example to bring the Medic to a city before seat 1 treats it, and here seat 2 can play it only between actions and at the fixed windows (G1). Seat 2 is asked at every window while holding an event, which adds three decisions in this turn that the real game does not have.

### Move 3: Forecast puts four cards back in a chosen order (G8)

Seat 0 plays Forecast. `resolve_event` draws the top four infection cards to the hidden `forecast_row` and reveals them to seat 0. `ask p: pick order from forecast_row` has 4! = 24 answers. The move tree has one level per position, so seat 0 picks one card at a time ([SPEC section 13.1](../../../specs/komaji/SPEC.md#131-the-move-tree)). The options are the pieces of a hidden zone, which are public as handles, so the ask passes the option rule ([CHECKER section 9.8](../../../specs/komaji/CHECKER.md#98-public-options)). Other players receive the answer as four handles and learn no city ([SPEC section 14.5](../../../specs/komaji/SPEC.md#145-decisions-in-projections)).

`move back to infection_deck` moves the cards in the order of the answer, and a stack receives each one on top ([SPEC section 7](../../../specs/komaji/SPEC.md#7-effects)). So the last card of the answer ends on top, as the label says. Both zones are hidden, so the reveal to seat 0 lasts, and seat 0 still knows the four cards in the deck, as at a real table.

A timeout answers every option in option order ([SEMANTICS section 12](../../../specs/komaji/SEMANTICS.md#12-timeouts)). `forecast_row` lists its cards from the bottom, and the first card drawn is at the bottom. So the timeout answer puts the old top card back first, and the four cards come back in reverse order. The rule does not say what a player who does not choose does, so this is not a disagreement, but keeping the order would be the natural default.

### Move 4: the eighth outbreak ends the game for everyone (G6)

Seven markers are on `outbreaks`. In phase `infect` the first infection card makes an outbreak, and `outbreaks.count` becomes 8, so `lost()` holds.

1. The `do` block goes on. The second infection card still runs, and the block still moves `active` on. [SPEC section 12.4](../../../specs/komaji/SPEC.md#124-resolving-a-move) checks the end clauses only at fixed points, and a `do` block reaches one at its stage `After` ([SEMANTICS section 7.4](../../../specs/komaji/SEMANTICS.md#74-do)).
2. At that check, `won()` is false and `lost()` is true, so the second clause ends the game with `winner []` ([SEMANTICS section 7.7](../../../specs/komaji/SEMANTICS.md#77-end-checks)). The checker types `[]` there as an empty `List(Player)` ([CHECKER section 4.3](../../../specs/komaji/CHECKER.md#43-bidirectional-checking-and-coercions)), and an empty collection makes every player lose ([SPEC section 11](../../../specs/komaji/SPEC.md#11-end-conditions)).

The trace disagrees with the game in one place. Pandemic ends at once at the eighth outbreak, and here the rest of the block runs first. The result is the same, because no statement in a `do` block can make the team win. When the eighth outbreak comes from an epidemic in phase `draw`, the `not lost()` tests in `event_window` and `enforce_limit` keep the engine from asking anyone before the end check.

### Move 5: the last cure (G10)

Seat 0 stands in Atlanta, which has a station. Blue and yellow are cured, and seat 0, who is not the Scientist, holds four black city cards. `discover_cure` lists `subsets(current.hand where .kind == city_card, 4..4)` and keeps the subsets for which `cure_ok` holds ([SPEC section 13.2](../../../specs/komaji/SPEC.md#132-how-each-construct-becomes-finite)). The four black cards are a legal move. The body discards them and adds black to `cured`.

Stage `Body` raises `action_done` before stage `Done` checks the end clauses ([SEMANTICS section 7.5](../../../specs/komaji/SEMANTICS.md#75-turns)). The trigger's `when not lost()` holds, so `event_window()` runs first, and every player who holds an event is asked once more. After the last answer, stage `Done` checks the end clauses, `won()` holds, and `winner players` makes every player win. The result matches the game, but the window after the winning action is a decision that the real game does not have. A guard of `not lost() and not won()` on the trigger would remove it.

## Facts found while writing

- Fixed in draft 0.3. A type written `Cell` had no zone, so `groups` over it was `E0201`. `Cell of Z` is now a type ([SPEC section 4.5](../../../specs/komaji/SPEC.md#45-cells)), and `mine` in `honeycomb.kmj` returns `list of Cell of board`.
- Fixed in draft 0.3. [SPEC section 15.5](../../../specs/komaji/SPEC.md#155-gesture-bindings) now says that the first of several live `tap` bindings on one element runs, and that generated bindings come after the written ones.
- Fixed in draft 0.3. [SPEC section 15.5](../../../specs/komaji/SPEC.md#155-gesture-bindings) now says that a tap in a `Stack` goes to the topmost child with a live element under the pointer. The game no longer stacks two `Graph` parts, because one zone `world` holds both cubes and pawns (G4).
- [CHECKER section 10.5](../../../specs/komaji/CHECKER.md#105-view-expressions) accepts a `Color` or a string literal in a `color` prop. A color chosen by an enum value, as `"#2f6fdb" if .color == blue else ...`, is a conditional and not a literal, so its type is unclear. The cubes show their color as a title instead.
- Fixed in draft 0.3. [ir-schema section 9](../../../specs/komaji/ir-schema.md#9-triggers-and-event-patterns) now says that the piece binder of `enter` and `leave` ranges over the components of the pattern's zone. So `m` in `on enter(m, world)` is a `Cube` or a `Pawn`, and `m is Pawn` narrows it.
