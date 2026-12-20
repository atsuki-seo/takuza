# Gap report: Go

Go is a two-player game of placement on the intersections of a grid. A chain of stones whose last liberty is filled is captured. A player may not recreate the position of one move earlier (ko), and may not play a stone that would leave its own chain without a liberty unless it captures. After two passes in a row, the players agree which stones are dead and count what they surround. [examples/go.kmj](../../../examples/go.kmj) writes the game on a 9 by 9 board with area scoring (Chinese) or territory scoring (Japanese) as an option, komi in half points, handicap stones, resignation, and resumption of play when the players disagree on dead stones. Three rules are shortened. Positional superko is replaced by basic ko (G2). Players in the counting phase act in alternating turns, not at any time (G9). An eye of a group in seki counts as territory under both scorings, while the Japanese rules of 1989 do not count it, because seki is a judgement that the players make and no rule of the game decides it.

| Id | Mechanic | Class | Criterion | Workaround in the example | Proposal | New construct | Decision |
| --- | --- | --- | --- | --- | --- | --- | --- |
| G1 | A stone may not leave its own chain without a liberty unless it captures | spec-change | common-and-finite | The domain of `place` predicts the state after the move: the cell has an empty neighbour, or a friendly neighbour chain has another liberty, or an enemy neighbour chain has this cell as its last liberty. | An action clause whose condition the engine evaluates on the state after the body, rejecting the move when it holds. The engine runs the body on a copy of the state for each candidate, as it already isolates candidate faults. | `reject after` | [S05](summary.md#s05) |
| G2 | Positional superko: no move may repeat an earlier position | spec-change | common-and-finite | Basic ko only. `ko` holds the one cell banned on the next move. A longer cycle, such as a triple ko, repeats until the move limit ends the match as a draw, which is close to the Japanese "no result". | Keep the contents of a zone at each decision point in the state, and add a built-in `repeated(z)` that is true when the contents of `z` equal its contents at an earlier decision point. Used with the clause of G1. | `reject after repeated(board)` | [S06](summary.md#s06) |
| G3 | The liberties of a chain and the border of a region | built-in | common-and-finite | `liberties` and `border` scan every cell of the board and test `it in g` for each neighbour. One call costs about (cells tested) × 4 × (chain size) steps, so one candidate of `place` on a crowded board costs tens of thousands of steps against the limit of 100,000. | A built-in `neighbors(S)`: the cells adjacent to some cell of `S` and not in `S`, in canonical order, charged by the adjacency lists it visits. | `neighbors(chain_at(n))` | [S16](summary.md#s16) |
| G4 | The chain that holds one stone | built-in | common-and-finite | `chain_at` builds every group of one color with `groups`, then searches the groups for the one that holds the cell. | A built-in `group_of(c, S)`: the group of `groups(S)` that holds `c`. | `group_of(n, board where .top?.owner == n.top?.owner)` | [S16](summary.md#s16) |
| G5 | A function over a cell of the board | spec-change | common-and-finite | The written type `Cell` names no zone, so `adjacent` and `groups` reject a `Cell` parameter ([CHECKER 4.6](../../../specs/komaji/CHECKER.md#46-built-in-functions)). The legality test of `place` sits inline in its domain, and the helper functions pass their cell parameters only to `==`, `in`, and `.top`. | A type `Cell of Z`, as in `look Cell of Z`, that gives a parameter or a result the type of a cell of zone `Z`. | `Cell of board` | [S04](summary.md#s04) |
| G6 | Capture and prisoners | covered | - | - | - | - | [S32](summary.md#s32) |
| G7 | Basic ko | covered | - | `var ko: Cell?` holds the cell of a single captured stone when the capturing stone stands alone with one liberty. `place` excludes that cell, and every move clears it. | - | - | [S32](summary.md#s32) |
| G8 | Territory as empty regions bordered by one color | covered | - | `groups(board where .empty or .top?.dead == true)` gives the regions, and `owns` tests their border. The border itself uses the workaround of G3. | - | - | [S33](summary.md#s33) |
| G9 | Two passes end play, the players agree on dead stones, and a disagreement resumes play | covered | - | `repeat until all(players, .agreed)` runs a play phase and a counting phase. In the counting phase the players take alternating turns to mark chains, accept, or resume. A real table lets both act at any time. | - | - | [S31](summary.md#s31) |
| G10 | Komi of a half point | covered | - | Komaji has no fractions, so `score` counts half points: twice the points, plus `komi` in half points for White. The view shows the doubled score. | - | - | [S33](summary.md#s33) |
| G11 | Handicap stones and resignation | covered | - | - | - | - | [S32](summary.md#s32) |

## Hand trace

No engine exists, so this section follows [go.kmj](../../../examples/go.kmj) by hand. Coordinates are `(x, y)` with `(0, 0)` at the top left ([SPEC 4.5](../../../specs/komaji/SPEC.md#45-cells)). Seat 0 is Black and seat 1 is White. The option `scoring` is `area`, `komi` is 13, and `handicap` is 0.

### Move 1: Black captures one stone and starts a ko

The board around the ko:

```
      x=2  x=3  x=4  x=5
y=2    .    B    W    .
y=3    B    W    .    W
y=4    .    B    W    .
```

White `(4, 2)`, `(5, 3)`, and `(4, 4)` each have other liberties outside this picture. It is Black's turn and `ko` is `none`. Black taps `(4, 3)`, and the view sends `place(board[4, 3])`.

1. Validation runs the domain of `place` for this one argument ([SEMANTICS 8.4](../../../specs/komaji/SEMANTICS.md#84-validating-a-move)). `c.empty` is true. `c != ko` compares a cell with `none` and is true ([SPEC 6.1](../../../specs/komaji/SPEC.md#61-precedence)).
2. `adjacent(c)` gives `(4, 2)`, `(3, 3)`, `(5, 3)`, `(4, 4)` in canonical order ([SEMANTICS 4.4](../../../specs/komaji/SEMANTICS.md#44-built-in-functions)). No neighbour is empty, so the first disjunct is false. No neighbour is Black, so the second is false.
3. In the third disjunct, `as n` names each neighbour while the subject stays the candidate ([SPEC 6.3](../../../specs/komaji/SPEC.md#63-implicit-subject), rule 5). For `(4, 2)`, `libs_at` is above 1. For `(3, 3)`, `chain_at` keeps the groups of White cells and picks the one that holds `(3, 3)`, which is `[(3, 3)]`. `liberties` counts the empty cells next to it: only `(4, 3)`. So `libs_at(n) == 1` and the move is legal.
4. The body runs ([SPEC 12.4](../../../specs/komaji/SPEC.md#124-resolving-a-move)). `put` creates a Black stone on `(4, 3)` ([SEMANTICS 5.3](../../../specs/komaji/SEMANTICS.md#53-statements)). `caught` is the White chains with no liberty: `[[(3, 3)]]`. The loop moves the White stone into Black's `prisoners`, raising `leave` and `enter` ([SEMANTICS 5.4](../../../specs/komaji/SEMANTICS.md#54-moving-a-piece)). No trigger exists, so the queue stays empty.
5. `sum(caught, .count)` is 1. `chain_at(c)` is `[(4, 3)]`, because `(3, 3)` is now empty. `libs_at(c)` is 1, the cell `(3, 3)`. So `ko` becomes `(3, 3)`, and `passes` becomes 0.
6. `actions: 1` is reached, so the turn ends, and the end check finds no clause that holds ([SEMANTICS 7.5](../../../specs/komaji/SEMANTICS.md#75-turns), [7.7](../../../specs/komaji/SEMANTICS.md#77-end-checks)).

Result: Black has one prisoner, `ko` is `(3, 3)`, and White is current. This matches the rule of the game.

### Move 2: White may not retake at once

White's move tree has no leaf for `place(board[3, 3])`, because `c != ko` is false for that candidate ([SPEC 13.1](../../../specs/komaji/SPEC.md#131-the-move-tree)). The client dims the cell ([SPEC 15.6](../../../specs/komaji/SPEC.md#156-highlighting-and-blocking)). A client that sends the move anyway gets a rejection, and the state does not change ([SPEC 12.4](../../../specs/komaji/SPEC.md#124-resolving-a-move), step 1). White plays elsewhere, and `place` sets `ko` back to `none`, so Black's next move may fill or keep the ko as in the game. This matches basic ko. It does not match positional superko, because `ko` remembers one cell only (G2).

### Move 3: a suicide candidate (G1)

An empty cell `(0, 0)` has White on `(1, 0)` and `(0, 1)`, and each of the two White chains has three liberties. For Black, the first disjunct is false because both neighbours are occupied. The second is false because no neighbour is Black. The third is false because each White chain has more than one liberty. So `(0, 0)` is not in Black's domain, and the stone that would have no liberty is illegal.

The three disjuncts together mean "after the stone is placed and the captures are made, the new chain has a liberty", because the new chain's liberties are its empty neighbours, the other liberties of the friendly chains it joins, and the cells of the chains it captures. The trace agrees with the rule. The equivalence is an argument the author must make, not a rule the engine checks. A clause evaluated after the body, as G1 proposes, would state the rule as `reject after libs_at(c) == 0`.

### Move 4: two passes, the count, and the end

Play reaches a position where Black passes and then White passes. Each `pass` adds 1 to `passes` and clears `ko`.

1. After White's pass the turn ends. At the next position of the `turns` node, `until passes >= 2` is true, so the node pops ([SEMANTICS 7.5](../../../specs/komaji/SEMANTICS.md#75-turns)). The phase `play` ends and the phase `counting` starts its `turns` node from `to_move`, which is still Black ([SPEC 8.2](../../../specs/komaji/SPEC.md#82-turn-order)).
2. Black taps a White chain of two stones inside Black's area, and `toggle_dead` sets `dead` on both stones and clears `agreed` for both players. The view draws them as rings.
3. White plays `accept()`. Its `when` holds because White's `agreed` is false. The end check after the move finds that Black's `agreed` is false, so the game goes on.
4. Black plays `accept()`. The end check after the move tests the clauses in source order ([SPEC 11](../../../specs/komaji/SPEC.md#11-end-conditions)). `any(players, .resigned)` is false. `all(players, .agreed)` is true, so the game ends with `rank by score(it)` ([SEMANTICS 7.7](../../../specs/komaji/SEMANTICS.md#77-end-checks)).
5. `surrounded(p)` takes the groups of empty cells and dead stones. A region whose living neighbours are all Black counts for Black, so the two dead White stones count as Black's area. With area scoring, suppose Black has 41 points and White has 40. Then `score` is 82 for Black and 2 × 40 + 13 = 93 for White, and White ranks first, as White wins by 5.5 points at a real table.

The flow never reaches its end in this trace, because the end check after the second accept ends the game first. If it did, the last node is `repeat until all(players, .agreed)`, and the end clause has the same condition, so the checker gives no `W0701` ([CHECKER 11.1](../../../specs/komaji/CHECKER.md#111-unfinished-flows-w0701)).

### Disagreements found by the trace

- The counting phase alternates turns. A player who has accepted must wait for the other player's turn, and a mark by the other player clears the acceptance. At a real table, both act at any time. The result is the same, but the order is stricter (G9).
- The step cost of the workaround for liberties matters during a resolution. The validation of the incoming move and the search for the next player's first legal move both charge the resolution ([SEMANTICS 8.2](../../../specs/komaji/SEMANTICS.md#82-domains-and-the-canonical-search)). The search stops at the first legal cell, so it is cheap in practice, but nothing in the language bounds it below the limit (G3).
