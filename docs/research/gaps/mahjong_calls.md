# Gap report: Mahjong calls

[mahjong_calls.kmj](../../../examples/mahjong_calls.kmj) writes one wind round of four-player Japanese mahjong around its calls. After every discard, each other player declares in secret: pass, chi, pon, or ron. The engine then picks one call by priority. Ron beats pon, and pon beats chi. Two rons on one discard go to the player first in turn order after the discarder (head bump), or to both under the `double_ron` option. Chi is open only to the next player. A pon or chi moves the turn to the caller, so the players in between lose their turn. The game keeps the wall, the dead wall, hidden hands, public discard ponds, and open melds. Scoring and the winning-hand test are shortened, as [Shortened rules](#shortened-rules) lists.

| Id | Mechanic | Class | Criterion | Workaround in the example | Proposal | New construct | Decision |
| --- | --- | --- | --- | --- | --- | --- | --- |
| G1 | A claim window after a discard, where several players declare in secret at once | spec-change | common-and-finite | `ask` reaches one player and shows the answer to everyone, and `simultaneous` exists only as a flow node. So the turn is split across flow nodes: a one-player `turns` node for the discard, a `do` that reruns the win test, a `simultaneous decline, chi, pon, ron` node, and a `do` that resolves the calls. Each call action only records `claim` and `chosen`, because the node resolves in seat order from seat 0 and not by priority. Four guards on `hand_over` stop the later nodes after a tsumo or an exhaustive draw. | A statement that asks several players at once in an effect, keeps each answer secret until all have answered, and returns a map from player to answer. The discard action then resolves the calls itself. | `ask each`, `map Player to Call?` | [S01](summary.md#s01) |
| G2 | The turn passes to the caller, out of seat order | spec-change | common-and-finite | `turn active:` has no `until`, so `tsumo` and `discard` test `not hand_over`, and the turn after an exhaustive draw ends with no legal move. | A flow node that gives one turn to a player named by an expression. | `turn active:` | [S02](summary.md#s02) |
| G3 | A player who cannot call still answers every discard | out-of-scope | real-time | Every opponent is a participant of the claim node, and `decline` is always legal and declared first, so a timeout passes. Asking only the players with a legal call would show everyone who holds a pair or a run of the discard ([SPEC.md section 14.5](../../../specs/komaji/SPEC.md#145-decisions-in-projections)). Online tables hide this with a short timed window. | None in the language. A client setting could submit `decline` for a player who turned it on. | - | [S29](summary.md#s29) |
| G4 | The winning-hand test: four sets and a pair | built-in | common-and-finite | `wins` scans every suit for each candidate pair in the legal move search, so the header keeps `max_steps: 400000`. | A built-in `fold(S, init, f)` that evaluates `f` once per element of `S` in order, with `acc` bound to the previous result. A `fn wins(p)` could then encode the two carries in one integer and serve as `when wins(current)`. | `reduce(1..9 as r, 0 as c,` | [S15](summary.md#s15) |
| G5 | W0804 warns at the claim node, but no call can go void | spec-change | common-and-finite | None after draft 0.3, because fact 5 now reads only the places that the bodies of the listed actions can write, which are `claim` and `chosen`, so the claim node no longer warns ([CHECKER.md section 9.9](../../../specs/komaji/CHECKER.md#99-observable-facts-w0804)). | Fact 5 warns only when a body of an action that the node lists, or a trigger it can start, can write a place that `Void(A)` reads. | - | [S24](summary.md#s24) |
| G6 | W0804 warns at the discard turn, but the hand is never empty there | spec-change | common-and-finite | None, and the warning stays after draft 0.3, because `low(current.hand)` is 0 when `deal` moves every hand back to the wall, and the public `Opaque` atom of `when not hand_over` on `discard` blocks absorption ([CHECKER.md section 8.4](../../../specs/komaji/CHECKER.md#84-collection-bounds), [section 9.9](../../../specs/komaji/CHECKER.md#99-observable-facts-w0804)). | Give the size bounds of [CHECKER.md section 8.4](../../../specs/komaji/CHECKER.md#84-collection-bounds) a lower bound for zone counts. An `Empty(S)` atom whose lower bound is at least 1 is false, so its action always has a move and the label is `Public`. Today the bounds are upper bounds only. | - | [S24](summary.md#s24) |
| G7 | Each open meld shown as its own group | built-in | common-and-finite | None after draft 0.3. | A `group_by:` prop on `Row` that draws pieces with equal keys together, with a public variable field on `Tile` that records the meld number. | `group_by: .meld`, `public var meld: int` | [S25](summary.md#s25) |
| G8 | Call priority: ron over pon over chi, head bump among rons | covered | - |  |  |  | [S32](summary.md#s32) |
| G9 | Chi only from the previous player | covered | - |  |  |  | [S32](summary.md#s32) |
| G10 | Hidden hands, a hidden wall, a count-only dead wall, public ponds, and dealing | covered | - |  |  |  | [S30](summary.md#s30) |
| G11 | The match ends after four hands or a negative score, ranked by points with seat order as the tie-break | covered | - |  |  |  | [S33](summary.md#s33) |

G8 uses `max_by(claimants, .claim.priority)` with priority as enum data. `others(active)` lists the players in turn order after the discarder, and `max_by` returns the first element with the largest key, so the head bump needs no extra code. G9 is `when current == left_of(active)` on `chi`. G10 and G11 use `owner_only`, `hidden`, and `count_only` zones, `draw`, `shuffle`, and `rank by .points, -.seat`.

## Hand trace

No engine exists. Each trace follows the game file through the sections that decide it.

**Trace 1: pon beats chi.** Seat 0 is active and discards a 5 of dots. Seat 1 holds the 4 and 6 of dots. Seat 2 holds two 5s of dots.

1. `discard` moves the tile to `offer` and the turn ends after one action ([SPEC.md section 8.3](../../../specs/komaji/SPEC.md#83-turns)). The other three seats are skipped by `skip when it != active`, and the `turns` node pops after four positions ([SEMANTICS.md section 7.5](../../../specs/komaji/SEMANTICS.md#75-turns)).
2. `open_claims` resets `claim` and runs `assess` for seats 1, 2, and 3. No seat can win.
3. The claim node starts with `others(active) where not hand_over`, which is seats 1, 2, and 3. Each has `decline`, so nobody is left out ([SEMANTICS.md section 7.6](../../../specs/komaji/SEMANTICS.md#76-simultaneous)). Seat 1 has `chi([4p, 6p])` because `left_of(seat 0)` is seat 1. Seat 2 has `pon([5p, 5p])`. The domains read only `current.hand` and the public `offer`, which the option rule allows ([CHECKER.md section 9.7](../../../specs/komaji/CHECKER.md#97-the-option-rule-e0802)).
4. Seat 1 submits `chi`, seat 2 submits `pon`, and seat 3 submits `decline`. At the reveal every viewer sees the three actions. The tiles in the arguments reach other viewers as handles, not faces ([SPEC.md section 14.5](../../../specs/komaji/SPEC.md#145-decisions-in-projections)). The bodies run in seat order 1, 2, 3 and only record `claim` ([SPEC.md section 12.6](../../../specs/komaji/SPEC.md#126-simultaneous-resolution)).
5. `resolve_claims` finds `claimants = [seat 1, seat 2]`. `max_by` picks seat 2, because `pon_call.priority` is 2 and `chi_call.priority` is 1 ([SPEC.md section 6.5](../../../specs/komaji/SPEC.md#65-built-in-functions)). The pair and the offered tile move to `seat 2.melds`. `active` becomes seat 2 and `called` becomes true.
6. The next iteration of `repeat until hand_over` runs `begin_turn`, which draws nothing because `called` is true. Seat 2 must discard, and `tsumo` is not legal because `can_win` is false. Seat 1 loses its turn, as the rule says.

The trace agrees with the rule. One difference from a live table: the losing `chi` is shown at the reveal, as a spoken "chi" would be heard.

**Trace 2: two rons and the head bump.** Seat 3 discards a 7 of bamboo. Seats 0 and 2 both complete their hands with it.

1. `assess` sets `can_win` for seats 0 and 2, so `ron` is legal for both. Both submit `ron`. The bodies run in seat order 0, 1, 2 ([SEMANTICS.md section 7.6](../../../specs/komaji/SEMANTICS.md#76-simultaneous)).
2. `others(seat 3)` is `[seat 0, seat 1, seat 2]`, so `claimants` is `[seat 0, seat 2]`. `max_by` returns seat 0, the first with priority 3. With `double_ron` false, `winners` is `[seat 0]`. Seat 3 pays 6000 to seat 0, and `hand_over` becomes true.
3. The end check after the `do` block finds no negative score ([SPEC.md section 12.4](../../../specs/komaji/SPEC.md#124-resolving-a-move)). `repeat until hand_over` stops, and the next `rounds` iteration deals the next hand.

With `double_ron` true, `winners` is `[seat 0, seat 2]` and seat 3 pays 12,000. The head bump depends on `others(active)` in `resolve_claims`, not on the node. The node resolves from seat 0 whatever seat discarded, which is why G1 records calls and resolves them later.

**Trace 3: the end of the match.** The fourth hand ends in an exhaustive draw.

1. `begin_turn` finds `wall.count == 0` and sets `hand_over`. The live wall had 70 tiles: 136, less 14 for the dead wall and 52 dealt.
2. The `turns` node checks `until hand_over` at its first position and pops without a turn ([SEMANTICS.md section 7.5](../../../specs/komaji/SEMANTICS.md#75-turns)). `open_claims` does nothing. The claim node evaluates `for` to an empty list, so nobody is left and it pops ([SEMANTICS.md section 7.6](../../../specs/komaji/SEMANTICS.md#76-simultaneous)). `resolve_claims` does nothing.
3. `repeat until` stops, `rounds 4` finishes, and the flow finishes. `flow_done` is true. The first `end when` clause fails and the second ranks by `.points`, then `-.seat` ([SEMANTICS.md section 7.7](../../../specs/komaji/SEMANTICS.md#77-end-checks)). With equal points, seat 0 ranks above seat 1, as the seat tie-break of Japanese rules says.

**Trace 4: the warnings of G5 and G6.** The checker computes fact 5 for the claim node ([CHECKER.md section 9.9](../../../specs/komaji/CHECKER.md#99-observable-facts-w0804)). `Void(decline)` is `Public`. `Void(chi)` and `Void(pon)` read `current.hand`, and `Void(ron)` reads `current.can_win`, all `Owner(current)`. So the checker warns `W0804` at line 68. At resolution, each submission is checked against the state again, but no body before it wrote `hand`, `can_win`, or `offer`, so none is ever void. The checker also builds fact 2 for the `turns` node at line 63. `NoMove` is `Empty(current.hand) ∧ Opaque(Owner(current))`. Rule 3 needs `tsumo` to share the `Empty` atom, which it does not, so the label is `Owner` and the checker warns. The hand holds at least 2 tiles at that point, so the turn never ends for lack of a move. Both warnings disagree with what players can learn in the intended game.

**Step counts.** One `tiles_of` call counts about 15 tiles at about 8 steps each ([SPEC.md section 12.8](../../../specs/komaji/SPEC.md#128-step-limit)). `assess` makes 36 calls for `pairs`, 36 for the pair candidates, and 36 for each candidate that holds a pair, up to 7. That is about 50,000 steps in the worst case. The resolution after a discard runs `assess` three times, which passes the default limit of 100,000. The header sets `max_steps: 400000`.

## Shortened rules

The calls and their priority are written in full. These rules were shortened to keep the game on that mechanic.

- No kan of any kind, so no replacement draw and no dora. The dead wall only keeps 14 tiles out of play. An open kan would be a fifth call with the priority of pon, and 0.2 can write it.
- No riichi, no yaku, no fu, and no han. Any complete hand wins: four sets and a pair, or seven pairs. Thirteen orphans is left out. Detecting yaku needs the decomposition of G4 for each pattern.
- Fixed payments: a ron takes 6000 from the discarder, and a tsumo takes 2000 from each other player. No dealer bonus, no honba, and no payments at an exhaustive draw.
- No furiten. A furiten check runs the win test once for each tile kind in the player's pond, which multiplies the cost of G4 by up to 20.
- No ban on discarding the tile just called (kuikae), no limit on calls from the last tile, and no abortive draws.
- The deal passes every hand. A winning dealer does not keep the deal.

## Findings on the spec

- [SPEC.md section 9.2](../../../specs/komaji/SPEC.md#92-who-may-act) says that out-of-turn decisions use `ask`. A claim window cannot use `ask`, because each answer is shown to every player before the next player answers ([SPEC.md section 14.5](../../../specs/komaji/SPEC.md#145-decisions-in-projections)). This is G1.
- `simultaneous ... for S` sorts the participants by seat and resolves from seat 0 ([SEMANTICS.md section 7.6](../../../specs/komaji/SEMANTICS.md#76-simultaneous)). The order of `S`, here `others(active)`, is dropped. A game whose order of resolution depends on who discarded must record and resolve in a later `do`.
- [SPEC.md section 15.5](../../../specs/komaji/SPEC.md#155-gesture-bindings) completes a move whose arguments a gesture leaves out with a prompt. It does not say how the prompt offers a `subsets` parameter, such as the pair of `pon` that `on button ... -> pon()` leaves out. For asks, [SPEC.md section 15.6](../../../specs/komaji/SPEC.md#156-highlighting-and-blocking) says that a larger pick enters selection mode. The same rule for action arguments is not stated.
- A timeout takes the first legal move in declaration order ([SPEC.md section 12.9](../../../specs/komaji/SPEC.md#129-timeouts)). `tsumo` is declared before `discard`, so a timed-out player who can win wins. `decline` is declared first among the call actions, so a timed-out player passes. The creator controls this only through declaration order.
