# Catan

Catan is a trading and building game for three or four players on a board of 19 hexes. Each turn the active player rolls two dice. Every hex whose number token matches the total produces one resource card for each adjacent settlement and two for each adjacent city. A roll of 7 makes every player with more than seven cards discard half, and the roller moves the robber, which blocks a hex and steals one random card from a player beside it. Players spend cards to build roads on the sides of hexes, settlements and cities on their corners, and development cards. They trade with the bank, through harbors, and with each other. The first player to reach 10 victory points on their own turn wins. [catan.kmj](../../../examples/catan.kmj) writes the base game. In draft 0.2 its board geometry was 271 lines of generated enum data and `edge` lines, because a `hex` zone had no corners and no sides. Draft 0.3 gives the zone corners and sides (G1).

| Id | Mechanic | Class | Criterion | Workaround in the example | Proposal | New construct | Decision |
| --- | --- | --- | --- | --- | --- | --- | --- |
| G1 | Building on the corners and sides of hexes | spec-change | common-and-finite | None after draft 0.3. | Give a `hex` zone two more sets of cells, `Z.corners` and `Z.sides`, that hold pieces and take cell fields. Two sides are adjacent when they share a corner, and two corners when a side joins them. Add the built-ins `corners(c)` and `sides(c)` for a hex cell and `ends(s)` for a side. | `land.corners`, `land.sides`, `corners(e)` | [S17](summary.md#s17) |
| G2 | Longest Road | built-in | common-and-finite | None after draft 0.3. | Add `longest_trail(S, P)`: the most cells of `S` in one sequence of adjacent cells that uses each cell once and passes only through joints where `P` holds. Its cost is bounded by `S.count`, which is at most 15 roads here. | `longest_trail(` | [S16](summary.md#s16) |
| G3 | Upgrading a settlement to a city | spec-change | common-and-finite | None after draft 0.3. | Let `x is T` narrow a local of a piece type to `Piece(T)` in the true branch, as `x != none` narrows an optional ([CHECKER section 4.7](../../../specs/komaji/CHECKER.md#47-narrowing)). | `if s is Settlement:` | [S07](summary.md#s07) |
| G4 | Rules about a robber hex or a corner passed to a function | spec-change | common-and-finite | None after draft 0.3. | Allow `Cell of Z` in type positions, as `look Cell of Z` already names the cells of one zone. | `Cell of land` | [S04](summary.md#s04) |
| G5 | Every player discards at once on a 7, and every player answers a trade offer | spec-change | common-and-finite | None after draft 0.3. | Add `ask each p in S: pick ...`, which opens one ask for every player of `S` at once, keeps the answers secret until all are in, and binds a `map Player to list of T`, in the way a `simultaneous` node collects moves ([SPEC section 12.6](../../../specs/komaji/SPEC.md#126-simultaneous-resolution)). | `ask each p in players where`, `ask each p in others(current)` | [S01](summary.md#s01) |
| G6 | Trade offers of several resources, such as two wool and a grain for an ore | built-in | common-and-finite | None after draft 0.3. Each side of an offer holds 1 to 4 cards. | Add `bags(S, a..b)`: every multiset of elements of `S` with a size from `a` to `b`, each as a sorted `list of T`. | `bags(Resource, 1..` | [S23](summary.md#s23) |
| G7 | A player wins only on their own turn | spec-change | common-and-finite | None after draft 0.3. | Allow `current` in `end when`, as the player of the running turn, with the clause false at a check point where no turn runs. | `winner current` | [S11](summary.md#s11) |
| G8 | Choosing among resources that the bank still holds | spec-change | common-and-finite | None after draft 0.3. | Allow `S as x where P`, so that `P` can name the element of `S` inside a nested built-in. | `Resource as res where` | [S22](summary.md#s22) |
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
- Offers trade at most 4 cards on each side, and no resource on both sides. Only the active player offers, which the rules also require.
- The five-and-six player extension is not written.

## Hand trace

Each trace follows [catan.kmj](../../../examples/catan.kmj) from a state in the `play` phase with three players, A at seat 0, B at seat 1, and C at seat 2. Corners and sides are named `k1`, `k2`, and so on, and roads `r1`, `r2`, and so on, because cells of `land.corners` and `land.sides` have no names ([SEMANTICS section 1.4](../../../specs/komaji/SEMANTICS.md#14-seats-zone-instances-and-cells)).

### An 8 is rolled

A starts a turn. The `turn_start` trigger clears `rolled` and `dev_played` ([SEMANTICS section 7.5](../../../specs/komaji/SEMANTICS.md#75-turns)). Only `roll_dice` and `play_dev` have `when` clauses that hold. A picks `roll_dice()`.

`let dice = roll 2d6` takes `1 + uniform(6)` twice ([SEMANTICS section 10.2](../../../specs/komaji/SEMANTICS.md#102-uniform-shuffle-roll-and-random)) and gives a `list of int`. It raises `rolled(8)` ([SPEC section 10.1](../../../specs/komaji/SPEC.md#101-events)). Say the dice are 3 and 5. `Die()` draws both values from the latest `rolled` event ([builtin-parts.md](../../../specs/komaji/builtin-parts.md#die)). The sum is not 7, so `produce(8)` runs.

Suppose a fields hex `h` holds the token 8 and no robber, so `h.empty` is true. A has a city on one corner of `h` and C a settlement on another. For `grain`, `gain(A, grain, 8)` sums `held(A, it)` over `corners(h)`, which is 2 for A's city because `it is City` holds. `gain(C, grain, 8)` is 1. `owed` is `[A, C]`. The total of 3 is below the 19 grain cards in `bank`, so `grant` moves two grain cards to A's hand and one to C's hand. Each `move` raises `leave` and `enter` ([SEMANTICS section 5.4](../../../specs/komaji/SEMANTICS.md#54-moving-a-piece)). B sees the cards enter the `owner_only` hands as new handles ([SPEC section 14.3](../../../specs/komaji/SPEC.md#143-piece-identity-in-projections)). The other four resources owe nothing.

The body ends. The turn reaches stage `Done` and checks the end clauses ([SEMANTICS section 7.7](../../../specs/komaji/SEMANTICS.md#77-end-checks)). A has fewer than 10 points, so the turn goes on, now with the build, trade, and `pass` actions legal. The trace agrees with the rule.

### A 7 with discards and the robber (G4, G5)

B rolls a 7. A holds 9 cards, B 5, and C 8. `ask each p in players where .hand.count > 7` evaluates its players once, which gives `[A, C]` ([SPEC section 7.2](../../../specs/komaji/SPEC.md#72-asks-to-several-players)). A must pick `9 // 2 = 4` cards and C `8 // 2 = 4`. Both are asked in one decision, and each sees only their own hand as options. The condition reads only hand counts, which are public, so whether a player is asked shows nothing hidden ([CHECKER section 9.9](../../../specs/komaji/CHECKER.md#99-observable-facts-w0804), fact 1). Until both have answered, every viewer sees only who has answered. At the close every viewer receives both answers in the order `[A, C]`, with each card as a handle ([SPEC section 14.5](../../../specs/komaji/SPEC.md#145-decisions-in-projections)). `lost[B]` is `[]`, so `for each p in players` moves four cards of A and four of C to `bank`, and their faces become public there.

`rob()` asks B for a cell of `land where .empty`. `land` stands for its hex cells only ([SPEC section 4.8](../../../specs/komaji/SPEC.md#48-zones-as-collections)), and the robber's own hex is not empty, so the robber must move. `move land.pieces where it is Robber to spot` moves the robber. The filter is needed because `land.pieces` also lists the pieces on corners and sides. `marks` keeps the other players with cards and a building on a corner of `spot`, through `on_hex(it, spot)`, which takes a `Cell of land` (G4). If `marks` has one player, its option set is public and the engine answers `victim` without asking ([SPEC section 7.1](../../../specs/komaji/SPEC.md#71-ask)). `random 1 from victim.hand` picks one card. It moves to B's `owner_only` hand, so only the victim and B know its face.

The trace agrees with the rule. The discards are now made at once, as at a real table.

### A fixed offer (G5, G6)

A holds three wool and one grain, and picks `offer([wool, wool], [ore])`. `bags(Resource, 1..4)` lists `[wool, wool]` among the bags of size 2 ([SPEC section 6.5](../../../specs/komaji/SPEC.md#65-built-in-functions)). `holds(A, [wool, wool])` holds, and `disjoint([ore], [wool, wool])` holds. The domain of `give` reads `current.hand`, and the deciding player owns it ([CHECKER section 9.7](../../../specs/komaji/CHECKER.md#97-the-option-rule-e0802)).

The body asks `ask each p in others(current)`, which is `[B, C]`. B's options are `Reply where it == decline or holds(B, [ore])`. B has no ore, so only `decline` is left. The option set reads B's own hand, so it passes the option rule with B as the deciding player, and it is not public ([CHECKER section 9.8](../../../specs/komaji/CHECKER.md#98-public-options)). The engine asks B anyway, in the same decision as C, so nobody learns that B had no choice ([SPEC section 7.2](../../../specs/komaji/SPEC.md#72-asks-to-several-players)). C has ore and sees `[decline, accept]`. B declines and C accepts. Neither sees the other's answer before the close.

`takers` is `others(A) where accept in replies[it]`, which is `[C]`. The answers are enum members, so the option set of `ask current: pick 1 from takers` is public, and with one option the engine answers it without asking ([SEMANTICS section 5.5](../../../specs/komaji/SEMANTICS.md#55-asks)). `swap` moves two wool from A to C and one ore from C to A. A timed-out player declines, because `Reply` lists `decline` first ([SPEC section 12.9](../../../specs/komaji/SPEC.md#129-timeouts)).

The trace agrees with the fixed-offer rule of D3.

### Longest Road on a branching network (G1, G2)

A owns the roads `r1` from `k1` to `k2`, `r2` from `k2` to `k3`, `r3` from `k3` to `k4`, `r4` from `k4` to `k5`, and `r5` from `k3` to `k6`. They form a Y around `k3`. No other piece sits on these corners. A builds `r5` last, and `build_road` calls `update_road(A)`.

`road_len(A)` is `longest_trail(land.sides where .top?.owner == A, .empty or .top?.owner == A)`. On sides, the search leaves each side by the end it did not enter by, and tests `P` on that corner ([SEMANTICS section 4.4](../../../specs/komaji/SEMANTICS.md#44-built-in-functions)). From `r1` the trail reaches `k3` and can go on by `r3` or by `r5`, but not by both. The longest trail is `r1`, `r2`, `r3`, `r4`, with 4 sides. `road_len(A)` is 4, below 5, so A does not take Longest Road. A builds `r6` from `k5` to `k7`. The trail `r1` to `r4` and `r6` has 5 sides, so A takes Longest Road with 2 points. The trace agrees with the rule.

Say B then builds a road on the third side of `k4` and a settlement on `k4`. `open_spot(k4)` holds, because no corner next to `k4` holds a building. `P` is now false at `k4`, so a trail cannot pass through it, and `road_len(A)` drops to 3 (`r1`, `r2`, `r3`). `longest_trail` reads the corner, as the rule says. `build_settlement` calls `update_road()`, which counts every player's road. The best road is now below A's former 5, so A loses the title. If one player now has the single longest road of 5 or more, that player takes it, and otherwise the title is set aside. The trace first found an `update_road(p)` that only gave the title and was not called after a settlement, so A kept the title with a road of 3. The game now follows the rule.

### A player reaches 10 points (G7)

A has three settlements, two cities, and Longest Road, and holds no `victory_point` card. So `shown_vp(A)` and `vp(A)` are both 3 + 4 + 2 = 9. A builds a settlement.

`build_settlement(c)` checks `open_spot(c)` and a road of A on one of `sides(c)`. It pays one brick, lumber, wool, and grain through `hand_over`, and moves a settlement from `settlement_supply` to `c`. `5 - A.settlement_supply.count` grows by 1, so `vp(A)` becomes 10. At stage `Done`, `end_check` evaluates `vp(current) >= 10` with `current` as A, the player of the running turn ([SEMANTICS section 7.7](../../../specs/komaji/SEMANTICS.md#77-end-checks)). The clause holds and the outcome is `winner current`, so A wins and B and C lose ([SPEC section 11](../../../specs/komaji/SPEC.md#11-end-conditions)). At the end check after the founding `do` block no turn runs, so the clause does not hold there.

`vp` reads the face field `kind` of the cards in `A.devs`, which is `owner_only`. So the checker warns `W0804` on this clause ([CHECKER section 9.9](../../../specs/komaji/CHECKER.md#99-observable-facts-w0804), fact 4): a hidden victory point card can end the game. That is the rule of Catan, where the winner shows the card, so the warning is expected.

The trace agrees with the rule.

### A knight played before the roll

`play_dev` moves the card to the public zone `played` before `match d.kind`. So the `ask` statements under the match depend on a face field that every player can now see, and no `W0804` follows ([CHECKER section 9.6](../../../specs/komaji/CHECKER.md#96-knowledge-in-effect-bodies)). If the move came after the match, the checker would warn that a hidden card decides whether the robber ask happens. This order matches the table, where a played development card is shown at once.
