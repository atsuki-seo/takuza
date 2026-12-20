# Catan

Catan is a trading and building game for three or four players on a board of 19 hexes. Each turn the active player rolls two dice. Every hex whose number token matches the total produces one resource card for each adjacent settlement and two for each adjacent city. A roll of 7 makes every player with more than seven cards discard half, and the roller moves the robber, which blocks a hex and steals one random card from a player beside it. Players spend cards to build roads on the sides of hexes, settlements and cities on their corners, and development cards. They trade with the bank, through harbors, and with each other. The first player to reach 10 victory points on their own turn wins. [catan.kmj](../../../examples/catan.kmj) writes the base game in Komaji draft 0.2. Its board geometry is 271 lines of generated enum data and `edge` lines, because a `hex` zone has no corners and no sides.

| Id | Mechanic | Class | Criterion | Workaround in the example | Proposal | New construct | Decision |
| --- | --- | --- | --- | --- | --- | --- | --- |
| G1 | Building on the corners and sides of hexes | spec-change | common-and-finite | Three enums with constant data stand for the board: `Hex` (19 members with `q`, `r`, and six corners), `Corner` (54 members with a harbor), and `Path` (72 members with two corners). Settlements sit on `graph Corner` and roads on `graph Path`. The road graph repeats the corner data as 126 `edge` lines, so that `groups` can see which roads touch. The `Graph` part then draws those 126 lines between road midpoints, which the printed board does not have. | Give a `hex` zone two more sets of cells, `Z.corners` and `Z.sides`, that hold pieces and take cell fields. Two sides are adjacent when they share a corner, and two corners when a side joins them. Add the built-ins `corners(c)` and `sides(c)` for a hex cell and `ends(s)` for a side. | `land.corners`, `land.sides`, `ends(` | [S17](summary.md#s17) |
| G2 | Longest Road | built-in | common-and-finite | `road_len` takes the largest connected group of a player's roads with `groups`. It counts branches as length and does not split a road where another player's settlement sits on it. | Add `longest_trail(S, P)`: the most cells of `S` in one sequence of adjacent cells that uses each cell once and passes only through joints where `P` holds. Its cost is bounded by `S.count`, which is at most 15 roads here. | `longest_trail(` | [S16](summary.md#s16) |
| G3 | Upgrading a settlement to a city | spec-change | common-and-finite | A cell of `town` holds `Settlement or City`, and `x is T` does not narrow a type ([SPEC section 4.3](../../../specs/komaji/SPEC.md#43-components-and-pieces)). So the settlement on the cell cannot move into a zone `of Settlement`. The supply zone is declared `of Settlement or City` instead, and a constant field `size` tells the two apart. | Let `x is T` narrow a local of a piece type to `Piece(T)` in the true branch, as `x != none` narrows an optional ([CHECKER section 4.7](../../../specs/komaji/CHECKER.md#47-narrowing)). | `if s is Settlement:` | [S07](summary.md#s07) |
| G4 | Rules about a robber hex or a corner passed to a function | spec-change | common-and-finite | A parameter typed `Cell` has no zone, so a function cannot read `.q`, `.node`, or a cell field of it ([CHECKER section 4.5](../../../specs/komaji/CHECKER.md#45-member-access)). The functions take enum members (`Corner`, `Path`, `Hex`) or the coordinates `spot.q, spot.r` instead, and `Hex` repeats every hex's `q` and `r`. | Allow `Cell of Z` in type positions, as `look Cell of Z` already names the cells of one zone. | `Cell of land` | [S04](summary.md#s04) |
| G5 | Every player discards at once on a 7, and every player answers a trade offer | spec-change | common-and-finite | `for each p in players` asks the players one by one in seat order, and the offer asks `others(current)` one by one. Later players wait for earlier ones and see their answers before they choose. | Add `ask each p in S: pick ...`, which opens one ask for every player of `S` at once, keeps the answers secret until all are in, and binds a `map Player to T`, in the way a `simultaneous` node collects moves ([SPEC section 12.6](../../../specs/komaji/SPEC.md#126-simultaneous-resolution)). | `ask each` | [S01](summary.md#s01) |
| G6 | Trade offers of several resources, such as two wool and a grain for an ore | built-in | common-and-finite | `offer` gives one resource for one other resource, with 1 to 4 cards on each side. `subsets(current.hand, ...)` would list every equal pair of cards as a different offer, and no domain lists the multisets of an enum. | Add `bags(S, a..b)`: every multiset of elements of `S` with a size from `a` to `b`, each as a sorted `list of T`. | `bags(Resource, 1..` | [S23](summary.md#s23) |
| G7 | A player wins only on their own turn | spec-change | common-and-finite | An `end when` clause cannot read `current` ([SPEC section 11](../../../specs/komaji/SPEC.md#11-end-conditions)). A `turn_start` trigger copies the player into the public variable `active`, and the clause reads `vp(active)`. | Allow `current` in `end when`, as the player of the running turn, with the clause false at a check point where no turn runs. | `winner current` | [S11](summary.md#s11) |
| G8 | Choosing among resources that the bank still holds | spec-change | common-and-finite | Inside `Resource where any(bank, .kind == it)`, `it` names the card, not the resource ([SPEC section 6.3](../../../specs/komaji/SPEC.md#63-implicit-subject)). A one-line function `in_bank(res)` carries the outer element instead. | Allow `S as x where P`, so that `P` can name the element of `S` inside a nested built-in. | `Resource as res where` | [S22](summary.md#s22) |
| G9 | Open negotiation and counteroffers | out-of-scope | free-text | Not written. Only the active player makes fixed offers, and the others accept or decline. | None. D3 keeps trades to fixed offers. | - | [S28](summary.md#s28) |
| G10 | Dice production with the bank shortage rule | covered | - | | | | [S34](summary.md#s34) |
| G11 | The robber: discard half on a 7, move the robber, steal a random card | covered | - | | | | [S34](summary.md#s34) |
| G12 | Building costs, the distance rule, and roads that connect | covered | - | | | | [S32](summary.md#s32) |
| G13 | Development cards that stay hidden, wait a turn, and are played one per turn | covered | - | | | | [S30](summary.md#s30) |
| G14 | Fixed trade offers that the other players accept or decline, and bank and harbor trades | covered | - | | | | [S32](summary.md#s32) |
| G15 | Founding in snake order, with resources from the second settlement | covered | - | | | | [S31](summary.md#s31) |
| G16 | A random board with number tokens dealt in spiral order | covered | - | | | | [S34](summary.md#s34) |
| G17 | Largest Army | covered | - | | | | [S33](summary.md#s33) |

## Shortened rules

- The nine harbors sit at fixed coastal positions with a fixed order of types. The positions follow a regular spacing around the coast and are not copied from the printed frame.
- The number tokens follow the spiral of the variable set-up from one fixed corner. The starting corner is not chosen at random.
- The first player is chosen at random, which stands for the roll for the highest number.
- Longest Road is approximated, as G2 says.
- Offers trade one resource for one other resource, with at most 4 cards on each side, as G6 says. Only the active player offers, which the rules also require.
- Discards on a 7 and answers to an offer come in seat order, as G5 says.
- The five-and-six player extension is not written.

## Hand trace

Each trace follows [catan.kmj](../../../examples/catan.kmj) from a state in the `play` phase with three players, A at seat 0, B at seat 1, and C at seat 2.

### An 8 is rolled

A starts a turn. The `turn_start` trigger sets `active` to A and clears `rolled` and `dev_played` ([SEMANTICS section 7.5](../../../specs/komaji/SEMANTICS.md#75-turns)). Only `roll_dice` and `play_dev` have `when` clauses that hold. A picks `roll_dice()`.

`let dice = roll 2d6` takes `1 + uniform(6)` twice ([SEMANTICS section 10.2](../../../specs/komaji/SEMANTICS.md#102-uniform-shuffle-roll-and-random)) and raises `rolled(8)` ([SPEC section 10.1](../../../specs/komaji/SPEC.md#101-events)). Say the dice are 3 and 5. `die_one` and `die_two` store them, and the two `Die` parts show them. The sum is not 7, so `produce(8)` runs.

Suppose the center hex `h18` holds fields with the token 8 and no robber. A has a city on its corner `v29` and C a settlement on `v23`. For `grain`, `gain(A, grain, 8)` sums `held(A, it)` over the six corners of `h18`, which is the `size` 2 of A's city. `gain(C, grain, 8)` is 1. The total of 3 is below the 19 grain cards in `bank`, so `grant` moves two grain cards to A's hand and one to C's hand. Each `move` raises `leave` and `enter` ([SEMANTICS section 5.4](../../../specs/komaji/SEMANTICS.md#54-moving-a-piece)). B sees the cards enter the `owner_only` hands as new handles ([SPEC section 14.3](../../../specs/komaji/SPEC.md#143-piece-identity-in-projections)). The other four resources owe nothing.

The body ends. The turn reaches stage `Done` and checks the end clauses ([SEMANTICS section 7.7](../../../specs/komaji/SEMANTICS.md#77-end-checks)). A has fewer than 10 points, so the turn goes on, now with the build, trade, and `pass` actions legal. The trace agrees with the rule.

### A fixed offer

A holds three wool and picks `offer(wool, 2, ore, 1)`. The domain of `give_n` reads `current.hand`, and the deciding player owns it ([CHECKER section 9.7](../../../specs/komaji/CHECKER.md#97-the-option-rule-e0802)).

The body clears `takers` and asks B, then C, because `others(A)` starts after A. B's ask offers `Reply where it == decline or has(B, ore, 1)`. The option set reads B's own hand, so it passes the option rule with B as the deciding player. It is not public ([CHECKER section 9.8](../../../specs/komaji/CHECKER.md#98-public-options)), so the engine asks B even when B has no ore and only `decline` is left ([SPEC section 7.1](../../../specs/komaji/SPEC.md#71-ask)). Other players see only that the engine waits for B. B declines. Every viewer receives the answer record ([SPEC section 14.5](../../../specs/komaji/SPEC.md#145-decisions-in-projections)), so C knows B's answer before C answers. C accepts, and `takers` becomes `[C]`.

`ask current: pick 1 from takers` has one option, and `takers` is a public variable, so the engine answers it without asking ([SEMANTICS section 5.5](../../../specs/komaji/SEMANTICS.md#55-asks)). `swap` moves two wool from A to C and one ore from C to A.

The trace agrees with the fixed-offer rule of D3. It differs from the table in one point. At a real table B and C answer together, and here C sees B's answer first. G5 records this.

### A player reaches 10 points

A has three settlements, two cities, and Longest Road, and holds no `victory_point` card. So `shown_vp(A)` and `vp(A)` are both 3 + 4 + 2 = 9. A builds a settlement.

`build_settlement(c)` checks `open_spot(c.node)` and a road of A on one of `paths_at(c.node)`, then pays one brick, lumber, wool, and grain through `hand_over`, and moves a settlement from `settlement_supply` to `c`. `5 - A.settlement_supply.count` grows by 1, so `vp(A)` becomes 10. At stage `Done`, `end_check` evaluates `vp(active) >= 10` with no current player ([SEMANTICS section 7.7](../../../specs/komaji/SEMANTICS.md#77-end-checks)). `active` is A, so the clause holds and the outcome is `winner A` ([SPEC section 11](../../../specs/komaji/SPEC.md#11-end-conditions)). B and C lose.

`vp` reads the face field `kind` of the cards in `A.devs`, which is `owner_only`. So the checker warns `W0804` on this clause ([CHECKER section 9.9](../../../specs/komaji/CHECKER.md#99-observable-facts-w0804)): a hidden victory point card can end the game. That is the rule of Catan, where the winner shows the card, so the warning is expected.

The trace agrees with the rule. G7 is why `active` exists: without it, the clause could not say "on their own turn".

### Longest Road on a branching network (G2)

A owns the roads on `e26`, `e35`, `e42`, `e41`, and `e43`. They form a Y around the corner `v29`: `v17` to `v23` to `v29` to `v34` to `v28`, and a branch from `v29` to `v35`. A builds `e43` last and calls `update_road(A)`.

`road_len(A)` evaluates `groups(road_map where .top?.owner == A)` ([SPEC section 6.5](../../../specs/komaji/SPEC.md#65-built-in-functions)). The 126 `edge` lines join `e43` to `e35` and `e42` through `v29`, so the five roads form one group of 5. `road_len(A)` is 5, and A takes Longest Road with 2 points.

The rule of Catan counts the longest single path, which is 4 here (`e26`, `e35`, `e42`, `e41`). So A takes the title one road early. The trace disagrees with the rule. Say B later reaches `v34` with a road on `e50` and builds a settlement there. The rule then cuts A's road at `v34`, and A's longest path is 3 (`e26`, `e35`, `e43`). `groups` uses the static adjacency of the zone and still counts 5. G2 records both differences.

### A 7 with a discard and the robber (G5)

B rolls a 7. In `roll_dice`, `for each p in players` visits A, B, and C from seat 0. A holds 9 cards, so `ask A: pick 4 from A.hand` suspends the action ([SPEC section 12.5](../../../specs/komaji/SPEC.md#125-ask-suspension-and-resumption)). The condition `p.hand.count > 7` reads only a count, which is public, so whether the ask happens shows nothing hidden ([CHECKER section 9.9](../../../specs/komaji/CHECKER.md#99-observable-facts-w0804)). A's answer moves four cards to `bank`. B and C hold 7 or fewer and are not asked.

`rob()` asks B for a cell of `land where .empty`, which leaves out the robber's own hex. `move land.pieces to spot` moves the robber. `marks` keeps the other players with cards and a building on a corner of the hex, read through `on_hex(it, spot.q, spot.r)` because a function cannot take a cell of `land` (G4). `random 1 from victim.hand` picks the card, and nobody but the server sees the choice until the card enters B's hand.

The trace agrees with the rule, except that the discards come one player at a time (G5).

### A knight played before the roll

`play_dev` moves the card to the public zone `played` before `match d.kind`. So the `ask` statements under the match depend on a face field that every player can now see, and no `W0804` follows ([CHECKER section 9.6](../../../specs/komaji/CHECKER.md#96-knowledge-in-effect-bodies)). If the move came after the match, the checker would warn that a hidden card decides whether the robber ask happens. This order matches the table, where a played development card is shown at once.
