# Gap report: Diplomacy (orders only)

Diplomacy is a game for seven powers on a map of Europe. Each year has a Spring and a Fall movement phase, a retreat phase after each, and a Winter adjustment phase. In a movement phase every power writes one secret order for each of its units: hold, move, support, or convoy. All orders are revealed at once and resolved together. A move succeeds when its strength, one plus its valid supports, beats every rival for the province and the defender. An attack on a supporting unit cuts its support. A beaten unit must retreat or disband. After Fall, a unit standing on a supply center takes it, and in Winter each power builds or disbands until its units equal its centers. A power with a majority of the centers wins. [examples/diplomacy_orders.kmj](../../../examples/diplomacy_orders.kmj) writes the orders, the adjudication, the retreats, the adjustments, the solo victory, and a draw vote, on a small map of three powers and fourteen provinces. Negotiation is out of scope.

| Id | Mechanic | Class | Criterion | Workaround in the example | Proposal | New construct | Decision |
| --- | --- | --- | --- | --- | --- | --- | --- |
| G1 | One secret order per unit, for a varying number of units, in one simultaneous phase. The same holds for one retreat per dislodged unit. | spec-change | common-and-finite | None after draft 0.3. | Add a `per E` clause to the `simultaneous` node. Each participant submits one sheet with one order for each element of `E`, evaluated with the participant as the subject, and the element is the first argument of that order. The node reveals every sheet at once, and a replacement replaces the whole sheet. Each order then becomes its own action, such as `move_unit(u, t)`, and `drag u to c` can bind it. | `simultaneous hold_unit, move_unit, support_unit per units(it)`, `simultaneous disband, retreat per exiles(it)` | [S18](summary.md#s18) |
| G2 | The province of a unit | built-in | common-and-finite | None after draft 0.3. | A built-in `cell_of(x, Z)` that returns the cell of spatial zone `Z` that holds piece `x`, typed as a cell of `Z`. It is a rule fault when `x` is not in `Z`. | `.position?.node` | [S04](summary.md#s04) |
| G3 | Two move relations on one map: armies move over land, fleets over water | spec-change | common-and-finite | None after draft 0.3. | Let a graph zone name an enum of edge kinds, let each `edge A, B` carry one kind, and give `adjacent` an optional kind argument that follows only edges of that kind. | `edge bay, fjord in by_sea`, `adjacent(board[a], by_sea)` | [S17](summary.md#s17) |
| G4 | Civil disorder disbands the units farthest from home first | built-in | common-and-finite | None after draft 0.3. | Extend `distance(a, b)` to graph zones as the number of edges on a shortest path, with no path as a rule fault. `gone` can then range over subsets of the units sorted by distance from home, so the timeout move disbands the farthest. | `distance(board[a], board[b])` | [S16](summary.md#s16) |
| G5 | Negotiation between powers | out-of-scope | free-text | None. The game has no talk phase, and players talk outside the rules. | None. Platform chat carries talk, and the rules never read it. | - | [S28](summary.md#s28) |
| G6 | Secret orders revealed together, then resolved in one step | covered | - | The bodies of `hold_unit`, `move_unit`, and `support_unit` only store each unit's order in its fields, and a flow `do` block after the node runs `adjudicate()` on the full set of orders. |  |  | [S36](summary.md#s36) |
| G7 | Strength, support, cut support, bounce, head-to-head battle, dislodgement, circular movement | covered | - | Functions over the stored orders give lower and upper bounds of attack, hold, defend, and prevent strength. A three-valued field `res` holds each move's state. `for each sweep in 1..board.count` decides moves until none changes, and a move still open after the sweeps succeeds, which is the circular movement rule. The header raises `max_steps` to 2,000,000. |  |  | [S32](summary.md#s32) |
| G8 | Retreat limits: not into the attacker's origin, not into a standoff, two retreats to one province both disband | covered | - | Unit fields `dislodged` and `beaten_from` and the cell field `bounced` record the movement result. `disband` comes before `retreat` in the node, so a timeout disbands. |  |  | [S32](summary.md#s32) |
| G9 | Centers change hands after Fall. Builds go to owned, empty home centers, disbands bring units down to centers. | covered | - | The cell field `holder` records each center. `adjust` uses `subsets` for the disbanded units, the army sites, and the fleet sites. |  |  | [S32](summary.md#s32) |
| G10 | Solo victory by a majority of centers, or a draw shared by the surviving powers when all of them vote for it | covered | - | `winner` gives the solo victory. A shared draw is `rank by 1 if centers(it) > 0 else 0`, because `draw` would also give a draw to eliminated powers. Votes are reset after the vote node, so a stale vote never completes a draw. |  |  | [S33](summary.md#s33) |

## Shortened rules

- **Map.** Three powers instead of seven, fourteen provinces instead of seventy-five, and nine supply centers instead of thirty-four, so a solo victory needs five centers. Each power starts with two home centers, an army on the inland one and a fleet on the coastal one. The point of the game is the order mechanics, and a small map keeps the hand trace short.
- **Convoys.** Left out, and no army can cross water. The convoy route itself fits the language: `connected` over the sea cells of `board` that hold convoying fleets. Convoy disruption and the convoy paradox rules make a move depend on its own result, and the bounded sweep of `adjudicate` would need a guess and a second pass to resolve them. That is size, not a missing construct, so it has no row.
- **Coasts.** No province has split coasts.
- **Draw vote.** Once a year in Winter. In the published game a draw can be agreed at any time. A vote in every phase would add a decision to every phase.

## Hand trace

No engine exists, so this section follows the game file by hand. Seats 0, 1, and 2 are the powers P0, P1, and P2. Board order is the order of `Province`: fjord, highland, harbor, vale, delta, steppe, dunes, crossing, marsh, moor, cape, bay, gulf, strait.

### Setup

`setup` runs once with no current player ([SPEC section 5.5](../../../specs/komaji/SPEC.md#55-setup)). The six home cells get a `holder` and a unit: P0 has a fleet on fjord and an army on highland, P1 a fleet on harbor and an army on vale, P2 a fleet on delta and an army on steppe. `board.pieces` lists pieces in cell order ([SPEC section 4.8](../../../specs/komaji/SPEC.md#48-zones-as-collections)), so `units(P0)` is the fjord fleet, then the highland army. `board` is the only spatial zone that holds a `Unit`, so `.position` has the type `Cell of board?` and `.position?.node` is a `Province` ([CHECKER section 4.5](../../../specs/komaji/CHECKER.md#45-member-access)).

### Move 1: Spring of year 1, one sheet per power and a bounce (G1, G3, G6, G7)

The flow enters `phase spring` and the node `simultaneous hold_unit, move_unit, support_unit per units(it)`. `for` defaults to `players`. For each power the engine evaluates `units(it)` with the power as the subject, and keeps each unit for which some listed action has a legal order. `hold_unit` is always legal, so every unit stays, and all three powers take part ([SPEC section 12.6](../../../specs/komaji/SPEC.md#126-simultaneous-resolution), [SEMANTICS section 7.6](../../../specs/komaji/SEMANTICS.md#76-simultaneous)).

- P0's sheet has two orders, in the order of `units(P0)`. The fjord fleet gets `move_unit(fjord fleet, dunes)`. `reach` follows `adjacent(board[a], by_sea)` for a fleet, which gives `[dunes, bay, gulf]` in enum order ([SPEC section 5.3](../../../specs/komaji/SPEC.md#53-zones)). The highland army gets `move_unit(highland army, moor)`. Its `reach` follows `by_land` and is `[fjord, steppe, moor]`.
- P1 sends the harbor fleet to dunes and the vale army to cape. P2 sends the delta fleet to marsh and the steppe army to crossing.
- A timed-out power would submit `hold_unit` for every unit, because `hold_unit` is declared first ([SPEC section 12.9](../../../specs/komaji/SPEC.md#129-timeouts)).

When the last sheet arrives, every viewer sees all three sheets at once. The engine resolves the sheets in the order of `for`, which is seat order, and the orders of each sheet in list order. Before each order it checks the order against the state again ([SEMANTICS section 7.6](../../../specs/komaji/SEMANTICS.md#76-simultaneous), stage `Resolve`). Each body only writes `order`, `dst`, and `via`, which no domain reads, so no order becomes void. The node has one end check, after the last order, and it finds no clause true.

The `do` block runs `adjudicate()`. Every unit attacks, so every `res` is `open`. The first sweep visits the units in board order.

- The fjord fleet attacks dunes, which is empty. `min_attack` is `1 + sure(u, none)`, which is 1, and `max_hold` is a `sum` over an empty cell, which is 0. The harbor fleet is a rival with `max_prevent` 1, so `can_win` fails. Its `min_prevent` is 1, so `must_lose` holds and `res` becomes `stayed`. The harbor fleet then fails the same way.
- The highland army attacks moor with no rival. `min_attack` 1 beats `max_hold` 0, so it moves. The vale army to cape, the delta fleet to marsh, and the steppe army to crossing move for the same reason.

No unit is open after the first sweep, and later sweeps visit nothing. No unit stayed on a cell that a winner entered, so nobody is dislodged. The four winners move, and `.position` follows each move. `dunes` is empty and two failed attacks named it, so `bounced` becomes true there. In `spring_retreats`, `exiles(it)` is empty for every power, so every power is left out and the node finishes at once ([SEMANTICS section 7.6](../../../specs/komaji/SEMANTICS.md#76-simultaneous), stage `Start`).

### Move 2: Fall of year 1, support, a cut that fails, a dislodgement, and a retreat (G7, G8, G9)

The units now stand on fjord and moor (P0), harbor and cape (P1), and crossing and marsh (P2). The orders are:

- P2: the crossing army attacks cape. The marsh fleet gets `support_unit(marsh fleet, cape, crossing)`. `cape` is in `reach` of the fleet through `by_sea`, and `can_back(crossing, cape)` holds because the army on crossing can move to cape through `by_land`.
- P1: the cape army attacks marsh, to cut the support. The harbor fleet attacks dunes.
- P0: the moor army attacks crossing. The fjord fleet attacks dunes.

In board order the units are the fjord fleet, the harbor fleet, the crossing army, the marsh fleet, the moor army, and the cape army. The marsh fleet supports, so its `res` starts as `stayed`. The others start `open`.

Sweep 1:

- The two fleets bounce at dunes again, as in move 1.
- The crossing army attacks cape. The cape army is attacking marsh, not crossing, so this is no head-to-head battle, and the cape army's result is still open. So `min_attack` takes the case where the defender stays: `1 + sure(u, P1)`. The attack on marsh comes from cape, the province that the support goes into, so `cut` is false. The attack is still open, so `hittable` is true and `sure` leaves the support out. `min_attack` is 1 and `max_hold` is 1, so the move cannot win yet. `max_attack` counts the support through `maybe` and is 2, and `min_hold` is 0, so it cannot lose yet either. It stays open.
- The moor army attacks crossing, whose army is still open. `min_attack` 1 does not beat `max_hold` 1, and `max_attack` 1 does not fall to `min_hold` 0. It stays open.
- The cape army attacks the marsh fleet, which holds. `max_attack` is 1 and `min_hold` is `1 + sure(fleet, none)`, which is 1, so `must_lose` holds and `res` becomes `stayed`.

Sweep 2:

- The crossing army: the attack on marsh has failed, so `hittable` is false and `sure` counts the support. `min_attack` is 2. The cape army failed, so `max_hold` is 1. The move wins.
- The moor army: crossing is now `free`, because its army moved. `min_attack` is 1 and `max_hold` is 0. The move wins.

The cape army stayed on a cell that the crossing army entered, so it is dislodged with `beaten_from = crossing`. The crossing army and the moor army move. This matches the published rule that an attack from the province a support goes into cuts the support only when it dislodges the supporter.

In `fall_retreats`, only P1 has a dislodged unit, so P1 alone takes part, with the one-element list `[cape army]`. Its `havens` follow `by_land` from cape: vale, crossing, and marsh. crossing is occupied and is `beaten_from`, and marsh holds the P2 fleet. vale is empty and not `bounced`, so the domain of `r` is `[vale]`. `disband` is declared first, so a timeout would disband. P1 submits the sheet `[retreat(cape army, vale)]`. `settle_retreats` finds no clash, moves the army to vale, and clears `dislodged`.

`take_centers` then sets `holder` on every occupied center: fjord and crossing to P0, harbor and vale to P1, marsh to P2. cape is not a center. Empty centers keep their holder. P0 has 3 centers, P1 2, and P2 3. No power has 5, so the end check after the `do` block ends nothing ([SPEC section 12.4](../../../specs/komaji/SPEC.md#124-resolving-a-move)).

### Move 3: Winter of year 1, adjustments and the end by a draw vote (G9, G10)

`adjust` runs for P0 (3 centers, 2 units, and highland is an owned empty home) and P2 (3 centers, 2 units, and delta and steppe are owned empty homes). P1 has no surplus and no build, so the `for` clause leaves it out. P0 submits `adjust([], [highland], [])`. P2 submits `adjust([], [], [delta])`, where `fleets` ranges over `subsets(ports(P2), 0..1)` and `ports(P2)` is `[delta]`. The `when` clause holds because no province is in both lists. The bodies put an army on highland and a fleet on delta.

The `vote` node runs for every power with a center. Every `draw_vote` is false from the reset after the last vote node. All three vote `true`. The engine resolves the votes in seat order and checks the end clauses once, after the last vote ([SPEC section 12.6](../../../specs/komaji/SPEC.md#126-simultaneous-resolution)). The solo clause is false and `all(players where centers(it) > 0, .draw_vote)` is true. `rank by 1 if centers(it) > 0 else 0` gives every power rank 1 ([SEMANTICS section 7.7](../../../specs/komaji/SEMANTICS.md#77-end-checks)). The game ends before the reset block runs.

The solo clause is checked at the same points. Center ownership changes only in the `do` block of `fall_retreats`, and the end check after that block ([SEMANTICS section 7.7](../../../specs/komaji/SEMANTICS.md#77-end-checks), stage `After` of `Do`) ends the game when a power reaches 5. The `repeat until` condition is the same expression, so the checker finds no `W0701` ([CHECKER section 11.1](../../../specs/komaji/CHECKER.md#111-unfinished-flows-w0701)).

### Move 4: a timed-out disband in civil disorder (G4)

Take a Winter in which P1 holds one center, harbor, and two units, a fleet on harbor and an army on cape. `surplus(P1)` is 1, so P1 takes part in `adjust`, and P1 lets its clock run out.

- `far` of a unit is `gap` at its province: the smallest `hops` from a home of its owner. `hops` is `distance` on the graph, a breadth-first search over every edge ([SEMANTICS section 4.4](../../../specs/komaji/SEMANTICS.md#44-built-in-functions)). For the harbor fleet it is 0. For the cape army it is 1, through the edge vale, cape.
- `sort_by(units(P1), -far(it))` is `[cape army, harbor fleet]`. `subsets` of size 1 lists `[cape army]` first ([SPEC section 6.5](../../../specs/komaji/SPEC.md#65-built-in-functions)).
- The timeout move takes the first legal value of each parameter in canonical order ([SPEC section 13.3](../../../specs/komaji/SPEC.md#133-canonical-order), [SEMANTICS section 12](../../../specs/komaji/SEMANTICS.md#12-timeouts)). That is `adjust([cape army], [], [])`. The army farthest from home is disbanded, and nothing is built, as the civil disorder rule says.

### Where the trace and the published rules disagree

- **Stalled moves.** After the sweeps, an open move that faces a head-to-head battle stays, and every other open move succeeds. Without convoys, the sets that stall are rotations and moves that wait on a rotation, and for them the result matches the circular movement rule. A set that stalls only because support bounds never close would also be decided this way, which may differ from the published rules. The adjudicator has not been run against the DATC test cases.
- **Standoffs.** `bounced` marks an empty province that a failed attack named, unless the attacker lost a head-to-head battle for it, as the published rules say. An earlier version of this report said that a standoff between two units dislodged elsewhere is missed. The test `not (.dislodged and .beaten_from == c.node)` keeps such a standoff, so the claim does not hold.
- **Steps.** One sweep costs about 4,000 steps for each open unit with nine units on the board ([SPEC section 12.8](../../../specs/komaji/SPEC.md#128-step-limit)). A set that stalls for every sweep costs about 330,000 steps, more than the default limit of 100,000. `max_steps: 2000000` covers it.
- **Civil disorder.** Fixed in draft 0.3. A timeout holds every unit, disbands a dislodged unit, disbands the units farthest from home, and builds nothing, as in the published rules (move 4).

### Facts about the spec found while writing

- A `put` outside `setup` sets the piece bound of the component to 10,000 ([CHECKER section 8.3](../../../specs/komaji/CHECKER.md#83-piece-counts)). So every domain over `board.pieces` has a bound in the thousands. A movement node has 228 nodes per element ([CHECKER section 8.5](../../../specs/komaji/CHECKER.md#85-decision-bounds-w0304)), so with 10,000 elements the checker warns `W0304` at both movement nodes. It warns at both retreat nodes and at the `adjust` node for the same reason.
- Fixed in draft 0.3. The end clauses were checked after each submission of a simultaneous node. They are now checked once, after the last submission resolves ([SPEC section 12.6](../../../specs/komaji/SPEC.md#126-simultaneous-resolution)). The reset after the vote node still matters, because a stale vote would complete a draw after a power that voted no loses its last center.
- Effects have no counted loop, because `repeat N` exists only in the flow. `for each sweep in 1..board.count` binds a name it never reads.
