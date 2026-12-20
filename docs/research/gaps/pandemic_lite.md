# Pandemic (simplified)

Pandemic is a cooperative game. The players are a team that travels a map of cities, treats disease cubes, and collects city cards to discover cures. After each player's four actions, the player draws two cards from a player deck that hides epidemic cards, and then the infection deck places more cubes. A fourth cube of one color in a city causes an outbreak that spreads to the neighbours and can chain. Event cards in the player deck can be played at any time without spending an action. Everyone wins together with the last cure. Everyone loses together at the eighth outbreak, when a color runs out of cubes, or when the player deck cannot be drawn. The example is [examples/pandemic_lite.kmj](../../../examples/pandemic_lite.kmj), with a smaller map and fewer roles ([Shortened rules](#shortened-rules)).

| Id | Mechanic | Class | Criterion | Workaround in the example | Proposal | New construct | Decision |
| --- | --- | --- | --- | --- | --- | --- | --- |
| G1 | Event cards played at any time, also on another player's turn and between the steps of a turn | spec-change | common-and-finite | `play_event` on the own turn, and `event_window`, which asks each holder of an event in seat order with `pick up to 1`, once at the start of the infect step and once between the infect and intensify parts of an epidemic. No event can be played during another player's actions or draws. A player over the hand limit must discard an event and cannot play it instead. Every holder is asked at every window, also when they have no wish to play. | A window statement that offers one named action to every player with a legal move of it, in a fixed order, until all pass. A game opens a window at each step where its rules allow a reaction. | `offer play_event` | [S01](summary.md#s01) |
| G2 | Playing an event does not use one of the four actions | spec-change | common-and-finite | No `actions:` line. A global `actions_left` that the eight regular actions test with `when ready()` and decrease, a `finish` action that ends the turn while the player still holds an event, and a reset at the end of the infect step. | A turn item that names the actions which `actions: N` does not count. | `free: play_event` | [S03](summary.md#s03) |
| G3 | One player's turn followed by fixed steps that ask players and start chain reactions | spec-change | common-and-finite | `repeat until` over three phases. The action phase is `turns from active once skip when it != active`, and the draw and infect steps are `do` blocks. A global `active` moves on with `left_of`. An `on turn_end` trigger cannot hold these steps, because a trigger body has no drain points, so an outbreak chain would run only after every infection card of the step. | A flow node that gives one turn to one player, with the items of `turns`, so that the steps after it are plain `do` blocks. | `turn active:` | [S02](summary.md#s02) |
| G4 | Several kinds of piece in one place: cubes and pawns on one map, and city, event, and epidemic cards in one deck and hand | spec-change | common-and-finite | Two graph zones over one `City` enum, `world` for cubes and `pawns` for pawns, drawn on top of each other with `Stack`. Only `world` declares edges, so movement reads `adjacent(world[...])` and converts with `.node`. One `PlayerCard` component with a `kind` field and optional `city` and `event` fields, read through `?.` or through a `let` and `!= none`. | Let `x is C` narrow a local to a piece of `C`, as `x != none` narrows, and give `S where it is C` the element type of `C`. | `is CityCard`, `is Cube` | [S07](summary.md#s07) |
| G5 | The city a pawn stands on | spec-change | common-and-finite | `fn here(p)` searches every city with `first(pawns where any(it, .owner == p)).node`. `.position` has type `Cell?` without a zone, and a cell field, `.node`, or `adjacent` on such a cell is `E0201`. | Type `.position` as a cell of `Z` when `Z` is the only spatial zone that can hold the piece's component. | `.position?.node` | [S04](summary.md#s04) |
| G6 | Everyone loses together | spec-change | common-and-finite | `fn nobody() -> list of Player = []` and `winner nobody()`. `winner []` cannot be typed, because `[]` needs an expected list type and `winner E` accepts a `Player` or any collection. | Check `winner E` against `list of Player` when `E` is a list literal. | `winner []` | [S10](summary.md#s10) |
| G7 | Sharing a card needs the other player's agreement | spec-change | common-and-finite | `give` and `take` ask the other player with a `Consent` enum. On a decline the action gives back its point of `actions_left`, which works only because of the counter of G2. The declined move stays in the history as a move. | Let an answer reject the move that asked, so that the state returns to the moment before the move, as for a rule fault but without stopping the match. | `cancel` | [S27](summary.md#s27) |
| G8 | Look at the top cards of a deck and put them back in any order (Forecast) | spec-change | common-and-finite | Draw 4 to a hidden `forecast_row`, reveal it to the player, then ask `pick 1` four times and put each card back on the deck. The player cannot change an earlier choice. Each reveal ends when the card moves back, so the client stops showing the order the player just chose. | An ask whose answer is an ordering of a collection. It has `S.count!` answers, and the move tree offers one position at a time. | `pick order from` | [S21](summary.md#s21) |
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
- G15 stores the role in a per-player `var role: Role?`. The Medic's passive removal is an `enter` trigger on `pawns` and a test in `infect_one`. The Scientist's cost is `need(p)`. Roles are dealt with `random 1 from Role where not any(players as q, q.role == it)` for each player. `random 2 from Role` would give the roles in enum order, so seat 0 would always get the first role of the subset.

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

1. `event_window()` asks nobody, because no hand holds an event.
2. `for each k in 1..rate()` takes the snapshot `[1, 2]` ([SEMANTICS section 5.3](../../../specs/komaji/SEMANTICS.md#53-statements)).
3. `infect_card()` draws Miami to `infection_discard`, binds `card`, clears `outbroken`, and calls `infect_one(miami, yellow)`. Miami has 3 yellow cubes, so the procedure adds Miami to `outbroken` and puts marker `o1` on `outbreaks`. `put` raises `enter(o1, outbreaks)`, and the trigger on `outbreaks` joins the queue ([SEMANTICS section 6.1](../../../specs/komaji/SEMANTICS.md#61-raising-an-event)).
4. The statement is done and no trigger runs, so the queue drains before the next statement ([SEMANTICS section 6.2](../../../specs/komaji/SEMANTICS.md#62-drain-points)). The trigger body visits `adjacent(world[miami])` in enum order: Atlanta, Washington, Mexico City, Bogota. Atlanta and Washington get 1 yellow cube each, and Mexico City goes to 2. Bogota has 3, so it joins `outbroken` and marker `o2` is put. A trigger body has no drain point, so `o2` waits in the queue.
5. The body ends and `o2` runs. `adjacent(world[bogota])` is Miami, Mexico City, Sao Paulo. Miami is in `outbroken`, so it gets nothing. Mexico City goes to 3 and Sao Paulo to 1.
6. The second card of the step runs only now, with the chain finished.

The result is two outbreaks, 5 yellow cubes taken from `supply`, and Miami, Bogota, and Mexico City at 3. This matches the rules of the game. The breadth-first order of [SPEC section 12.4](../../../specs/komaji/SPEC.md#124-resolving-a-move) gives the same result as the order a table would use, because a city breaks out once its count would pass 3, whichever neighbour sends the cube. The same code in an `on turn_end` trigger would put both infection cards before either chain spreads, which is why the steps are `do` blocks (G3).

### Move 2: an event card outside the action count, and the event window

Three players. `active` is seat 1, who has spent all four actions and holds One Quiet Night. Seat 2 holds Airlift.

1. The `turns` node of phase `actions` started at seat 1 ([SEMANTICS section 7.5](../../../specs/komaji/SEMANTICS.md#75-turns)). At stage `Choose`, every regular action fails `when ready()`. `play_event` and `finish` are legal. Seat 1 plays `play_event`, and `resolve_event` discards the card and sets `quiet`. Stage `Done` adds 1 to `done`, but the node has no `actions:` line, so the turn goes on ([SPEC section 8.3](../../../specs/komaji/SPEC.md#83-turns)). Seat 1 now holds no event, so `finish` is not legal either. The search finds no legal move, emits `NoLegalMove`, and ends the turn. That fact is public ([CHECKER section 9.9](../../../specs/komaji/CHECKER.md#99-observable-facts-w0804)).
2. At stage `Position`, seat 2 and seat 0 are skipped by `skip when it != active`. After seat 0, `positions` is 3, so `once` pops the node.
3. Phase `draw` draws two cards. Assume no epidemic and no hand over 7.
4. Phase `infect` calls `event_window()`. Seat 0 holds no event. Seat 1 holds none now. Seat 2 holds Airlift, so the ask `event_window.chosen` runs with `pick up to 1` over one card. [SEMANTICS section 5.5](../../../specs/komaji/SEMANTICS.md#55-asks) computes `lo = 0`, `hi = 1`, `m = 1`. Two answers are possible, so the engine waits for seat 2 ([SPEC section 7.1](../../../specs/komaji/SPEC.md#71-ask)). Seat 2 answers `[]`.
5. `quiet` is true, so the step clears it and draws no infection card. `active` becomes seat 2 and `actions_left` becomes 4.

The trace disagrees with the game in two places. In the real game seat 2 could have played Airlift during seat 1's actions, for example to bring the Medic to a city before seat 1 treats it, and here seat 2 can play it only at a window (G1). Seat 2 is asked at every window while holding an event, which adds decisions that the real game does not have.

### Move 3: the eighth outbreak ends the game for everyone

Seven markers are on `outbreaks`. In phase `infect` the first infection card makes an outbreak, and `outbreaks.count` becomes 8, so `lost()` holds.

1. The `do` block goes on. The second infection card still runs, and the block still moves `active` on. [SPEC section 12.4](../../../specs/komaji/SPEC.md#124-resolving-a-move) checks the end clauses only at fixed points, and a `do` block reaches one at its stage `After` ([SEMANTICS section 7.4](../../../specs/komaji/SEMANTICS.md#74-do)).
2. At that check, `won()` is false and `lost()` is true, so the second clause ends the game with `winner nobody()` ([SEMANTICS section 7.7](../../../specs/komaji/SEMANTICS.md#77-end-checks)). `nobody()` is empty, so every player loses ([SPEC section 11](../../../specs/komaji/SPEC.md#11-end-conditions)).
3. `winner []` would say the same, but [CHECKER section 4.3](../../../specs/komaji/CHECKER.md#43-bidirectional-checking-and-coercions) types `[]` only against an expected list or set, and [CHECKER section 4.10](../../../specs/komaji/CHECKER.md#410-declarations) expects `Player` or any collection for `winner E` (G6).

The trace disagrees with the game in one place. Pandemic ends at once at the eighth outbreak, and here the rest of the block runs first. The result is the same, because no statement in a `do` block can make the team win. When the eighth outbreak comes from an epidemic in phase `draw`, the `not lost()` tests in `event_window` and `enforce_limit` keep the engine from asking anyone before the end check.

### Move 4: the last cure

Seat 0 stands in Atlanta, which has a station. Blue and yellow are cured, and seat 0, who is not the Scientist, holds four black city cards. `discover_cure` lists `subsets(current.hand where .kind == city_card, 4..4)` and keeps the subsets for which `cure_ok` holds ([SPEC section 13.2](../../../specs/komaji/SPEC.md#132-how-each-construct-becomes-finite)). The four black cards are a legal move. The body discards them and adds black to `cured`. Stage `Done` of the `turns` node checks the end clauses, and `won()` holds, so `winner players` makes every player win ([SEMANTICS section 7.5](../../../specs/komaji/SEMANTICS.md#75-turns)). This matches the game.

## Facts found while writing

- A type written `Cell` in the source has no zone ([ir-schema section 3](../../../specs/komaji/ir-schema.md)), and [CHECKER section 4.6](../../../specs/komaji/CHECKER.md#46-built-in-functions) rejects `Cell(None)` in `groups`. So `territory(p) = max_of(groups(mine(p)), ...)` in `honeycomb.kmj`, where `mine` returns `list of Cell`, is `E0201` by the letter. This game avoids the question by returning a `City` and indexing the zone.
- [SPEC section 15.5](../../../specs/komaji/SPEC.md#155-gesture-bindings) says which binding wins between a piece and its cell, and between `tap` and `select`. It says nothing about two `tap` bindings that are live on one element. The generated bindings of [SPEC section 15.9](../../../specs/komaji/SPEC.md#159-generated-ui) make this common, because every action whose first parameter ranges over a displayed zone gets a `tap` on it. Pandemic has four ways to move to a city. The view binds every action by hand to avoid the case.
- [builtin-parts.md](../../../specs/komaji/builtin-parts.md) defines `Stack` as children drawn on top of one another. It does not say which part takes a tap where two `Graph` parts overlap, or whether the cells of the upper part hide those below. This view puts `pawns` on top and asks every city choice over `pawns`.
- [CHECKER section 10.5](../../../specs/komaji/CHECKER.md#105-view-expressions) accepts a `Color` or a string literal in a `color` prop. A color chosen by an enum value, as `"#2f6fdb" if .color == blue else ...`, is a conditional and not a literal, so its type is unclear. The cubes show their color as a title instead.
- The type of the piece binder of an `enter` or `leave` pattern is `{"comp": [...]}` in [ir-schema section 9](../../../specs/komaji/ir-schema.md#9-triggers-and-event-patterns), without saying which components. This game, like `gem_market.kmj`, assumes the components of the pattern's zone, so that `o.city` and `m.owner` type.
