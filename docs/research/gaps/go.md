# Gap report: Go

Go is a two-player game of placement on the intersections of a grid. A chain of stones whose last liberty is filled is captured. A player may not recreate the position of one move earlier (ko), and may not play a stone that would leave its own chain without a liberty unless it captures. After two passes in a row, the players agree which stones are dead and count what they surround. [examples/go.kmj](../../../examples/go.kmj) writes the game on a 9 by 9 board with area scoring (Chinese) or territory scoring (Japanese) as an option, komi in half points, handicap stones, resignation, and resumption of play when the players disagree on dead stones. Three rules differ from a real table. Players in the counting phase act in alternating turns, not at any time (G9). Positional superko (G2) holds under both scorings, while the Japanese rules of 1989 void a game that falls into a long cycle such as triple ko. An eye of a group in seki counts as territory under both scorings, while the Japanese rules of 1989 do not count it, because seki is a judgement that the players make and no rule of the game decides it.

| Id | Mechanic | Class | Criterion | Workaround in the example | Proposal | New construct | Decision |
| --- | --- | --- | --- | --- | --- | --- | --- |
| G1 | A stone may not leave its own chain without a liberty unless it captures | spec-change | common-and-finite | None after draft 0.3. | An action clause whose condition the engine evaluates on the state after the body, rejecting the move when it holds. The engine runs the body on a copy of the state for each candidate, as it already isolates candidate faults. | `after libs_at(c) > 0 and fresh()` | [S05](summary.md#s05) |
| G2 | Positional superko: no move may repeat an earlier position | spec-change | common-and-finite | None after draft 0.3. | Keep the contents of a zone at each decision point in the state, and add a built-in `repeated(z)` that is true when the contents of `z` equal its contents at an earlier decision point. Used with the clause of G1. | `not any(seen, it == key)` | [S06](summary.md#s06) |
| G3 | The liberties of a chain and the border of a region | built-in | common-and-finite | None after draft 0.3. | A built-in `neighbors(S)`: the cells adjacent to some cell of `S` and not in `S`, in canonical order, charged by the adjacency lists it visits. | `neighbors(chain_at(n))` | [S16](summary.md#s16) |
| G4 | The chain that holds one stone | built-in | common-and-finite | None after draft 0.3. | A built-in `group_of(c, S)`: the group of `groups(S)` that holds `c`. | `group_of(n, board where .top?.owner == n.top?.owner)` | [S16](summary.md#s16) |
| G5 | A function over a cell of the board | spec-change | common-and-finite | None after draft 0.3. | A type `Cell of Z`, as in `look Cell of Z`, that gives a parameter or a result the type of a cell of zone `Z`. | `Cell of board` | [S04](summary.md#s04) |
| G6 | Capture and prisoners | covered | - | - | - | - | [S32](summary.md#s32) |
| G7 | Basic ko | covered | - | Positional superko (G2) also bans the basic ko, so the game keeps no `ko` cell. | - | - | [S32](summary.md#s32) |
| G8 | Territory as empty regions bordered by one color | covered | - | `groups(board where .empty or .top?.dead == true)` gives the regions, and `owns` tests their border, which `neighbors` gives. | - | - | [S33](summary.md#s33) |
| G9 | Two passes end play, the players agree on dead stones, and a disagreement resumes play | covered | - | `repeat until all(players, .agreed)` runs a play phase and a counting phase. In the counting phase the players take alternating turns to mark chains, accept, or resume. A real table lets both act at any time. | - | - | [S31](summary.md#s31) |
| G10 | Komi of a half point | covered | - | Komaji has no fractions, so `score` counts half points: twice the points, plus `komi` in half points for White. The view shows the doubled score. | - | - | [S33](summary.md#s33) |
| G11 | Handicap stones and resignation | covered | - | - | - | - | [S32](summary.md#s32) |

## Hand trace

No engine exists, so this section follows [go.kmj](../../../examples/go.kmj) by hand. Coordinates are `(x, y)` with `(0, 0)` at the top left ([SPEC 4.5](../../../specs/komaji/SPEC.md#45-cells)). Seat 0 is Black and seat 1 is White. The option `scoring` is `area`, `komi` is 13, and `handicap` is 0.

Every position of the game enters `seen`: `setup` appends the empty board, and the trigger on `action_done(place, _)` appends the board after each stone. A pass, `toggle_dead`, and `resume` change no stone, and `position()` reads only the owners of the stones, so they add no new position.

### Move 1: Black captures one stone and starts a ko

The board around the ko:

```
      x=2  x=3  x=4  x=5
y=2    .    B    W    .
y=3    B    W    .    W
y=4    .    B    W    .
```

White `(4, 2)`, `(5, 3)`, and `(4, 4)` each have other liberties outside this picture. It is Black's turn. Black taps `(4, 3)`, and the view sends `place(board[4, 3])`.

1. Validation checks the domain: `(4, 3)` is empty ([SEMANTICS 8.4](../../../specs/komaji/SEMANTICS.md#84-validating-a-move)). The action has `after`, so the engine runs the body in a trial on a copy of the state ([SPEC 9.4](../../../specs/komaji/SPEC.md#94-legality-after-the-move), [SEMANTICS 8.2](../../../specs/komaji/SEMANTICS.md#82-domains-and-the-canonical-search)).
2. In the trial, `put` creates a Black stone on `(4, 3)`. `chains(white)` is `groups` of the White cells, and `caught` keeps the chains whose `neighbors` hold no empty cell: `[[(3, 3)]]` ([SPEC 6.5](../../../specs/komaji/SPEC.md#65-built-in-functions)). The loop moves the White stone into Black's `prisoners`, and `passes` becomes 0. No trigger matches `leave` or `enter`, so the queue stays empty.
3. `after` reads the copy. `chain_at(board[4, 3])` is the group of Black cells that holds `(4, 3)`, which is `[(4, 3)]`. Its neighbours are `(4, 2)`, `(3, 3)`, `(5, 3)`, and `(4, 4)`, and only `(3, 3)` is empty, so `libs_at` is 1. `fresh()` compares the new board with each key in `seen` ([SPEC 6.1](../../../specs/komaji/SPEC.md#61-precedence)). The board is new, so the move is legal.
4. The engine keeps the trial state, and the body does not run again ([SEMANTICS 9.2](../../../specs/komaji/SEMANTICS.md#92-the-procedure)). `action_done(place, black)` appends the new board to `seen` ([SPEC 12.4](../../../specs/komaji/SPEC.md#124-resolving-a-move)).
5. `actions: 1` is reached, so the turn ends, and the end checks find no clause that holds ([SEMANTICS 7.5](../../../specs/komaji/SEMANTICS.md#75-turns), [7.7](../../../specs/komaji/SEMANTICS.md#77-end-checks)).

Result: Black has one prisoner, and White is current. This matches the rule of the game.

### Move 2: White may not retake at once

White tries `place(board[3, 3])`. The trial puts a White stone on `(3, 3)`. The Black stone on `(4, 3)` now has no empty neighbour, so `caught` is `[[(4, 3)]]`, and the stone goes to White's `prisoners`. On the copy, `libs_at(board[3, 3])` is 1, the cell `(4, 3)`. The board equals the board before move 1, which is in `seen`, so `fresh()` is false and the move is not legal. White's move tree has no leaf for `(3, 3)` ([SPEC 13.1](../../../specs/komaji/SPEC.md#131-the-move-tree)), and the client dims the cell ([SPEC 15.6](../../../specs/komaji/SPEC.md#156-highlighting-and-blocking)). A client that sends the move anyway gets a rejection, and the state does not change ([SPEC 12.4](../../../specs/komaji/SPEC.md#124-resolving-a-move), step 1).

White plays a ko threat elsewhere and Black answers. The board now differs from every key in `seen`, so White may retake. The same test bans a longer cycle, such as triple ko. This matches positional superko, and the game keeps no `ko` cell (G7).

### Move 3: a suicide candidate (G1)

An empty cell `(0, 0)` has White on `(1, 0)` and `(0, 1)`, and each of the two White chains has three liberties. Black tries `place(board[0, 0])`. In the trial, no White chain loses its last liberty, so `caught` is empty. On the copy, `chain_at(board[0, 0])` is `[(0, 0)]`, and both of its neighbours hold White stones, so `libs_at` is 0. `after` fails, and the move is not legal.

When the stone captures, the trial removes the captured stones before `after` reads the copy, so a stone that takes the last liberty of an enemy chain is legal. The test reads the result of the move, so the author no longer argues that a test before the move is equivalent. The trace agrees with the rule.

### Move 4: two passes, the count, and the end

Play reaches a position where Black passes and then White passes. Each `pass` adds 1 to `passes`.

1. After White's pass the turn ends. At the next position of the `turns` node, `until passes >= 2` is true, so the node pops ([SEMANTICS 7.5](../../../specs/komaji/SEMANTICS.md#75-turns)). The phase `play` ends, and the phase `counting` starts its `turns` node from `to_move`, which is still Black ([SPEC 8.2](../../../specs/komaji/SPEC.md#82-turn-order)).
2. Black taps a White chain of two stones inside Black's area. Two tap bindings name the cell. `place` is not allowed in this turn, so only `toggle_dead` is live, and it takes the tap ([SPEC 15.5](../../../specs/komaji/SPEC.md#155-gesture-bindings)). `toggle_dead` flips `dead` on both stones and clears `agreed` for both players. The view draws them as rings.
3. White plays `accept()`. Its `when` holds because White's `agreed` is false. The end check after the move finds that Black's `agreed` is false, so the game goes on.
4. Black plays `accept()`. The end check after the move tests the clauses in source order ([SPEC 11](../../../specs/komaji/SPEC.md#11-end-conditions)). `any(players, .resigned)` is false. `all(players, .agreed)` is true, so the game ends with `rank by score(it)` ([SEMANTICS 7.7](../../../specs/komaji/SEMANTICS.md#77-end-checks)).
5. `surrounded(p)` takes the groups of empty cells and dead stones. `border` is the living stones from `neighbors` of a region. A region whose border is all Black counts for Black, so the cells of the two dead White stones count as Black's area. With area scoring, suppose Black has 41 points and White has 40. Then `score` is 82 for Black and 2 × 40 + 13 = 93 for White, and White ranks first, as White wins by 5.5 points at a real table.

If Black plays `resume()` in step 4 instead, the body clears every `dead` and `agreed`, sets `passes` to 0, and sets `to_move` to White. At the next position, `until passes < 2` is true, so the counting phase ends. `repeat until all(players, .agreed)` runs again, and the phase `play` starts from White, as the Japanese rules of 1989 ask after a resumption.

The flow never reaches its end in this trace, because the end check after the second accept ends the game first. If it did, the last node is `repeat until all(players, .agreed)`, and the end clause has the same condition, so the checker gives no `W0701` ([CHECKER 11.1](../../../specs/komaji/CHECKER.md#111-unfinished-flows-w0701)).

### Disagreements found by the trace

- The counting phase alternates turns. A player who has accepted must wait for the other player's turn, and a mark by the other player clears the acceptance. At a real table, both act at any time. The result is the same, but the order is stricter (G9).
- Positional superko holds under both scorings. Under the Japanese rules of 1989, a long cycle such as triple ko voids the game instead.
- The step cost of a candidate grows with the game (inferred, not measured). Each trial runs `groups` and `neighbors` over the board, and `fresh()` compares the new board with every key in `seen`, which gains one key per stone and is never cleared. The validation of the incoming move and the search for the next player's first legal move both charge the resolution ([SEMANTICS 8.2](../../../specs/komaji/SEMANTICS.md#82-domains-and-the-canonical-search)). The search stops at the first legal cell, but late in a game it may run the trials of many illegal cells first. The header keeps the default step limit, and nothing in the language bounds this cost below it ([SPEC 12.8](../../../specs/komaji/SPEC.md#128-step-limit)).
