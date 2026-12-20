# Gap report: Diplomacy (orders only)

Diplomacy is a game for seven powers on a map of Europe. Each year has a Spring and a Fall movement phase, a retreat phase after each, and a Winter adjustment phase. In a movement phase every power writes one secret order for each of its units: hold, move, support, or convoy. All orders are revealed at once and resolved together. A move succeeds when its strength, one plus its valid supports, beats every rival for the province and the defender. An attack on a supporting unit cuts its support. A beaten unit must retreat or disband. After Fall, a unit standing on a supply center takes it, and in Winter each power builds or disbands until its units equal its centers. A power with a majority of the centers wins. [examples/diplomacy_orders.kmj](../../../examples/diplomacy_orders.kmj) writes the orders, the adjudication, the retreats, the adjustments, the solo victory, and a draw vote, on a small map of three powers and fourteen provinces. Negotiation is out of scope.

| Id | Mechanic | Class | Criterion | Workaround in the example | Proposal | New construct | Decision |
| --- | --- | --- | --- | --- | --- | --- | --- |
| G1 | One secret order per unit, for a varying number of units, in one simultaneous phase. The same holds for one retreat per dislodged unit. | spec-change | common-and-finite | A `simultaneous` node takes one move per participant, so `orders` has four fixed slots of three parameters each (`k0`, `t0`, `v0` and so on). Slot `i` is the `i`-th unit of the power in board order. An empty slot takes the filler `hold` at the first province. `retreat` has four slots and encodes a disband as a retreat to the unit's own province. A power is capped at four units. The view binds only buttons, because a gesture on a unit cannot name its slot, so the prompt asks for slots by index. The move tree is the product of the slots, and the checker warns `W0304` at both `orders` nodes. | Add a `per S` clause to the `simultaneous` node. Each participant submits one move for each element of `S`, evaluated with the participant as `current`, and the element is the first argument of that move. The node reveals every move at once, and a replacement replaces the move of one element only. Each order then becomes its own action, such as `attack(u, t)`, and `drag u to c` can bind it. | `simultaneous hold, attack, support per units(current)`, `simultaneous retreat, disband per exiles(current)` | [S18](summary.md#s18) |
| G2 | The province of a unit | built-in | common-and-finite | Each unit carries `var at: Province`, which every `put` sets and every `move` updates by hand. `.position` has the type `Cell?` of no known zone ([CHECKER section 4.5](../../../specs/komaji/CHECKER.md#45-member-access)), so `.position?.node` is `E0201`. The other workaround, `first(Province where u in board[it])`, scans every cell at each read. | A built-in `cell_of(x, Z)` that returns the cell of spatial zone `Z` that holds piece `x`, typed as a cell of `Z`. It is a rule fault when `x` is not in `Z`. | `cell_of(u, board).node` | [S04](summary.md#s04) |
| G3 | Two move relations on one map: armies move over land, fleets over water | spec-change | common-and-finite | A second graph zone `lanes` over the same enum holds the fleet edges and no pieces. The grammar still needs `of Unit`, so the checker counts `lanes` as a place for units. `links` picks the zone by the unit's kind. The `Graph` part draws only the army edges of `board`. | Let a graph zone name an enum of edge kinds, let each `edge A, B` carry one kind, and give `adjacent` an optional kind argument that follows only edges of that kind. | `graph Province of Unit by Kind`, `edge gulf, cape: fleet`, `adjacent(board[a], fleet)` | [S17](summary.md#s17) |
| G4 | Civil disorder disbands the units farthest from home first | built-in | common-and-finite | The timeout move of `adjust` takes the first subset in canonical order, so it disbands the first units in board order. `distance` works only on grid and hex zones ([SPEC section 6.5](../../../specs/komaji/SPEC.md#65-built-in-functions)). | Extend `distance(a, b)` to graph zones as the number of edges on a shortest path, with no path as a rule fault. `gone` can then range over subsets of the units sorted by distance from home, so the timeout move disbands the farthest. | `distance(board[a], board[b])` | [S16](summary.md#s16) |
| G5 | Negotiation between powers | out-of-scope | free-text | None. The game has no talk phase, and players talk outside the rules. | None. Platform chat carries talk, and the rules never read it. | - | [S28](summary.md#s28) |
| G6 | Secret orders revealed together, then resolved in one step | covered | - | The bodies of `orders` only store each unit's order in its fields. A flow `do` block after the node runs `adjudicate()` on the full set of orders. |  |  | [S36](summary.md#s36) |
| G7 | Strength, support, cut support, bounce, head-to-head battle, dislodgement, circular movement | covered | - | Functions over the stored orders give lower and upper bounds of attack, hold, defend, and prevent strength. A three-valued field `res` holds each move's state. `for each sweep in 1..board.count` decides moves until none changes, and a move still open after the sweeps succeeds, which is the circular movement rule. The header raises `max_steps` to 2,000,000. |  |  | [S32](summary.md#s32) |
| G8 | Retreat limits: not into the attacker's origin, not into a standoff, two retreats to one province both disband | covered | - | Unit fields `dislodged` and `beaten_from` and the cell field `bounced` record the movement result. `sort_by` puts the disband option first, so a timeout disbands. |  |  | [S32](summary.md#s32) |
| G9 | Centers change hands after Fall. Builds go to owned, empty home centers, disbands bring units down to centers. | covered | - | The cell field `holder` records each center. `adjust` uses `subsets` for the disbanded units, the army sites, and the fleet sites. |  |  | [S32](summary.md#s32) |
| G10 | Solo victory by a majority of centers, or a draw shared by the surviving powers when all of them vote for it | covered | - | `winner` gives the solo victory. A shared draw is `rank by 1 if centers(it) > 0 else 0`, because `draw` would also give a draw to eliminated powers. Votes are reset after the vote node, so a stale vote never completes a draw. |  |  | [S33](summary.md#s33) |

## Shortened rules

- **Map.** Three powers instead of seven, fourteen provinces instead of seventy-five, and nine supply centers instead of thirty-four, so a solo victory needs five centers. Each power starts with two home centers, an army on the inland one and a fleet on the coastal one. The point of the game is the order mechanics, and a small map keeps the hand trace short.
- **Convoys.** Left out, and no army can cross water. The convoy route itself fits the language: `connected` over the cells of `lanes` that hold convoying fleets. Convoy disruption and the convoy paradox rules make a move depend on its own result, and the bounded sweep of `adjudicate` would need a guess and a second pass to resolve them. That is size, not a missing construct, so it has no row.
- **Coasts.** No province has split coasts.
- **Unit cap.** At most four units per power, from the four slots of G1. The cap never binds on this map, because a power with five centers has already won.
- **Draw vote.** Once a year in Winter. In the published game a draw can be agreed at any time. A vote in every phase would add a decision to every phase.

## Hand trace

No engine exists, so this section follows the game file by hand. Seats 0, 1, and 2 are the powers P0, P1, and P2. Board order is the order of `Province`: fjord, highland, harbor, vale, delta, steppe, dunes, crossing, marsh, moor, cape, bay, gulf, strait.

### Setup

`setup` runs once with no current player ([SPEC section 5.5](../../../specs/komaji/SPEC.md#55-setup)). The six home cells get a `holder` and a unit: P0 has a fleet on fjord and an army on highland, P1 a fleet on harbor and an army on vale, P2 a fleet on delta and an army on steppe. `board.pieces` lists pieces in cell order ([SPEC section 4.8](../../../specs/komaji/SPEC.md#48-zones-as-collections)), so `units(P0)` is the fjord fleet, then the highland army.

### Move 1: Spring of year 1, orders with filler slots and a bounce (G1, G6, G7)

The flow enters `phase spring` and the `simultaneous orders` node. Every power has units, so all three take part ([SEMANTICS section 7.6](../../../specs/komaji/SEMANTICS.md#76-simultaneous)). P0 submits `orders(attack, dunes, dunes, attack, moor, moor, hold, fjord, fjord, hold, fjord, fjord)`.

- `k0 in kinds(P0, 0)` is `Order`, because P0 has a unit in slot 0. `t0 in targets(P0, 0, attack)` is `reach` of the fjord fleet: the provinces next to fjord in `lanes`, in enum order, so `[dunes, bay, gulf]`. `v0 in vias(...)` is `[t0]` for every order except support.
- `k2 in kinds(P0, 2)` is `[hold]`, because `has(P0, 2)` is false. `t2` is `[spot(P0, 2)]`, which is `[fjord]` from `first(Province)`, and `v2` is `[fjord]`. Each filler domain has one element, so the slot adds one node per level to the move tree ([SPEC section 13.1](../../../specs/komaji/SPEC.md#131-the-move-tree)). This is the cost that G1 records. The checker cannot see that the slot is empty, and its bound for `targets` is the 14 members of `Province`, so it warns `W0304` ([CHECKER section 8.5](../../../specs/komaji/CHECKER.md#85-decision-bounds-w0304)).

P1 submits the harbor fleet to dunes and the vale army to cape. P2 submits the delta fleet to marsh and the steppe army to crossing. After the last submission the engine shows all three at once and runs the bodies in seat order ([SPEC section 12.6](../../../specs/komaji/SPEC.md#126-simultaneous-resolution)). Each body only writes `order`, `dst`, and `via`, which no domain reads, so no later submission becomes void. The end check after each body finds no clause true ([SEMANTICS section 7.7](../../../specs/komaji/SEMANTICS.md#77-end-checks)).

The `do` block runs `adjudicate()`. Every unit attacks, so every `res` is `open`. The first sweep visits the units in board order.

- The fjord fleet attacks dunes, which is empty. `min_attack` is `1 + sure(u, none)`, which is 1, and `max_hold` is a `sum` over an empty cell, which is 0. The harbor fleet is a rival with `min_prevent` 1, so `must_lose` holds and `res` becomes `stayed`. The harbor fleet then fails the same way.
- The highland army attacks moor with no rival: `min_attack` 1 beats `max_hold` 0, so it moves. The vale army to cape, the delta fleet to marsh, and the steppe army to crossing move for the same reason.

No unit is open after the first sweep, and later sweeps visit nothing. No unit stayed on a cell that a winner entered, so nobody is dislodged. The four winners move, and their `at` fields follow. `dunes` is empty and two failed attacks named it, so `bounced` becomes true there. No power has a dislodged unit, so the `simultaneous retreat` node has no participants and finishes at once.

### Move 2: Fall of year 1, support, a cut that fails, a dislodgement, and a retreat (G7, G8, G9, G2)

The units now stand on fjord and moor (P0), harbor and cape (P1), and crossing and marsh (P2). The orders are:

- P2: the crossing army attacks cape. The marsh fleet supports it, with `k1 = support`, `t1 = cape`, and `v1 = crossing`. `cape` is in `reach` of the fleet through `lanes`, and `can_back(crossing, cape)` holds because the army can move from crossing to cape on `board`.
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

In `fall_retreats`, only P1 has a dislodged unit, so only P1 takes part. `flight(P1, 0)` is `havens` of the cape army. Next to cape on `board` are crossing, vale, and marsh. crossing is occupied and is `beaten_from`, and marsh holds the P2 fleet. vale is empty and not `bounced`. `sort_by` puts cape first, so the domain is `[cape, vale]` and a timeout would disband. P1 submits `retreat(vale, fjord, fjord, fjord)`, where the last three are filler slots (G1). `settle_retreats` finds no clash, moves the army to vale, and sets `at` by hand (G2).

`take_centers` then sets `holder` on every occupied center: fjord and crossing to P0, harbor and vale to P1, marsh to P2. Empty centers keep their holder. P0 has 3 centers, P1 2, and P2 3. No power has 5, so the end check after the `do` block ends nothing ([SPEC section 12.4](../../../specs/komaji/SPEC.md#124-resolving-a-move)).

### Move 3: Winter of year 1, adjustments and the end by a draw vote (G9, G10)

`adjust` runs for P0 (3 centers, 2 units, and highland is an owned empty home) and P2 (3 centers, 2 units, and delta and steppe are free). P1 has no surplus and no build, so the `for` clause leaves it out. P0 submits `adjust([], [highland], [])`. P2 submits `adjust([], [], [delta])`. The `when` clause holds because no province is in both lists. The bodies put an army on highland and a fleet on delta.

The `vote` node runs for every power with a center. Every `draw_vote` is false from the reset after the last vote node. All three vote `true`. The engine resolves the votes in seat order and checks the end clauses after each one ([SEMANTICS section 7.6](../../../specs/komaji/SEMANTICS.md#76-simultaneous), stage `Done`). After P0 and P1, P2 is still false, so neither clause holds. After P2, the solo clause is false and `all(players where centers(it) > 0, .draw_vote)` is true. `rank by 1 if centers(it) > 0 else 0` gives every power rank 1 ([SEMANTICS section 7.7](../../../specs/komaji/SEMANTICS.md#77-end-checks)). The game ends before the reset block runs.

The solo clause is checked at the same points. Center ownership changes only in the `do` block of `fall_retreats`, and the end check after that block ([SEMANTICS section 7.7](../../../specs/komaji/SEMANTICS.md#77-end-checks), stage `After` of `Do`) ends the game when a power reaches 5. The `repeat until` condition is the same expression, so the checker finds no `W0701` ([CHECKER section 11.1](../../../specs/komaji/CHECKER.md#111-unfinished-flows-w0701)).

### Where the trace and the published rules disagree

- **Stalled moves.** After the sweeps, an open move that faces a head-to-head battle stays, and every other open move succeeds. Without convoys, the sets that stall are rotations and moves that wait on a rotation, and for them the result matches the circular movement rule. A set that stalls only because support bounds never close would also be decided this way, which may differ from the published rules. The adjudicator has not been run against the DATC test cases.
- **Standoffs.** `bounced` marks an empty province that a failed attack named, unless the attacker lost a head-to-head battle for it. A standoff between two units that were both dislodged elsewhere is missed.
- **Steps.** One sweep costs about 4,000 steps for each open unit with nine units on the board ([SEMANTICS section 4.2](../../../specs/komaji/SEMANTICS.md#42-steps)). A set that stalls for every sweep costs about 330,000 steps, more than the default limit of 100,000. `max_steps: 2000000` covers it.
- **Civil disorder.** A timeout holds every unit, disbands a dislodged unit, and builds nothing, as in the published rules. A timed-out disband takes the first units in board order instead of the farthest from home (G4).

### Facts about the spec found while writing

- A `put` outside `setup` sets the piece bound of the component to 10,000 ([CHECKER section 8.3](../../../specs/komaji/CHECKER.md#83-piece-counts)). So every domain over `board.pieces` has a bound in the thousands, and the checker warns `W0304` at the `adjust` node as well as at both `orders` nodes.
- The end clauses are checked after each submission of a simultaneous node, while later submissions have not yet run. An end clause over state that the bodies write, such as the draw vote, must stay false until the last body. The game resets the votes after the node for this reason.
- Effects have no counted loop, because `repeat N` exists only in the flow. `for each sweep in 1..board.count` binds a name it never reads.
