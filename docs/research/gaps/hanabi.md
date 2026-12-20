# Hanabi gap report

Hanabi is a cooperative card game for two to five players. The deck has 50 cards in five colors, numbered 1 to 5, with three 1s, two each of 2, 3, and 4, and one 5 per color. Each player holds their hand facing outward, so they see every hand except their own. On a turn a player plays a card onto the firework of its color, discards a card to regain a clue token, or spends a clue token to tell another player which of their cards have one color or one number. A card that does not fit its firework costs a fuse token. The team loses at the third fuse token and scores the number of cards on the fireworks, at most 25, when the deck runs out and everyone has had one more turn. The game file is [examples/hanabi.kmj](../../../examples/hanabi.kmj). It follows the usual rules in full: a clue must touch at least one card, a discard is not allowed while all eight clue tokens are in the box, and a completed firework returns a clue token.

| Id | Mechanic | Class | Criterion | Workaround in the example | Proposal | New construct | Decision |
| --- | --- | --- | --- | --- | --- | --- | --- |
| G1 | A player sees every hand except their own, and a clue names a color or number that the hand holds | spec-change | common-and-finite | None after draft 0.3. | Add a zone visibility under which every player except the owner sees every field, and the owner sees handles. In the option rule, a face field read from such a zone is visible to the deciding player when the checker can prove that the deciding player is not the owner, as for `p in others(current)`. The proposal also says what a spectator sees. | `shown to others(owner)`, `c in Color where any(p.hand, .color == c)` | [S08](summary.md#s08) |
| G2 | The team shares one score from 0 to 25 | spec-change | common-and-finite | None after draft 0.3. | Add an end outcome that gives every player one shared result value and records it with the match result. | `score points()` | [S10](summary.md#s10) |
| G3 | A player sees the clues given about their own cards | spec-change | common-and-finite | None after draft 0.3. | Let a `display` prop and a string interpolation accept `T?`, with `none` drawn as nothing. | `Color? = none` | [S26](summary.md#s26) |
| G4 | Fireworks: one pile per color, and a played card fits when its number is the pile height plus one | covered | - | | | - | [S32](summary.md#s32) |
| G5 | Eight clue tokens: a clue spends one, a discard or a completed firework returns one, never above eight, and no discard at eight | covered | - | | | - | [S32](summary.md#s32) |
| G6 | The team loses at the third fuse token and wins at once with 25 points | covered | - | | | - | [S33](summary.md#s33) |
| G7 | After the last card is drawn, every player takes exactly one more turn | covered | - | | | - | [S31](summary.md#s31) |
| G8 | Hand size depends on the player count, and a played or discarded card is replaced from the deck | covered | - | | | - | [S32](summary.md#s32) |

How the covered rows are written:

- G4: `zone fireworks: graph Color of Card, public` has one cell per color and no edges. `play` reads `fireworks[card.color]` and compares `card.rank` with the cell's `.count` plus one. The score is `fireworks.count`, the number of pieces on all cells ([SPEC section 4.8](../../../specs/komaji/SPEC.md#48-zones-as-collections)).
- G5: `var clues: 0..8` clamps the token that a 5 returns when all eight are in the box ([SPEC section 4.1](../../../specs/komaji/SPEC.md#41-primitive-types)), which is the rule of the game. `when clues < 8` blocks `discard`, and `when clues > 0` blocks both clue actions.
- G6: `end when fuses == 3: winner []` and `end when points() == 25: winner players`.
- G7: `on leave(_, deck) when deck.empty` sets `last_turns` to one more than the player count, and `on turn_end(_) when deck.empty` counts it down.
- G8: `fn hand_size()` feeds `draw` in `setup`, and `play` and `discard` end with `draw 1 from deck to current.hand`, which draws nothing once the deck is empty ([SPEC section 7](../../../specs/komaji/SPEC.md#7-effects)).

## Hand trace

The trace uses two players, Alice at seat 0 and Bob at seat 1, so each hand holds 5 cards.

### The deal

`setup` creates 50 cards, shuffles the deck, and runs `draw hand_size() from deck to p.hand` for each player ([SPEC section 5.5](../../../specs/komaji/SPEC.md#55-setup)). Each card that a draw moves goes through `relocate` ([SEMANTICS section 5.4](../../../specs/komaji/SEMANTICS.md#54-moving-a-piece)). `deck` is `hidden` and `hand` is `shown to others(owner)`, so the move keeps the reveal set and adds the seats that saw the card in `deck`, which are none. The engine evaluated the seat set once at the start, so Alice's hand is shown to `[Bob]` and Bob's hand to `[Alice]` ([SPEC section 14.1](../../../specs/komaji/SPEC.md#141-zone-visibility)). No trigger runs.

Result: by `sees` ([SEMANTICS section 11.2](../../../specs/komaji/SEMANTICS.md#112-visibility-of-a-piece)), Bob sees Alice's five cards with every field, and Alice sees five handles that carry only `color_clue` and `rank_clue`, both `none` ([SPEC section 14.3](../../../specs/komaji/SPEC.md#143-piece-identity-in-projections)). The same holds the other way round. Alice's back look draws `"art/back_{.color_clue}.png"` as `art/back_.png` and an empty title, because `none` interpolates as nothing and a prop whose value is `none` acts as if it were left out ([SPEC section 3.6](../../../specs/komaji/SPEC.md#36-literals), [builtin-parts section 1.1](../../../specs/komaji/builtin-parts.md#11-arguments)). A spectator sees no face, because no seat sees its own hand ([SPEC section 14.7](../../../specs/komaji/SPEC.md#147-spectators)). This is the rule that draft 0.3 chose, and the delayed full-information stream shows the whole table. All of this matches the intended rule.

### A color clue (gap G1)

Alice's turn starts ([SEMANTICS section 7.5](../../../specs/komaji/SEMANTICS.md#75-turns)). Bob holds, bottom to top, red 1, blue 3, red 4, yellow 1, and white 2. `clues` is 8, so `discard` has no legal move. The legal moves are five `play` moves, four `hint_color` moves, for `red`, `yellow`, `blue`, and `white`, and four `hint_rank` moves, for 1, 2, 3, and 4 ([SPEC section 13.1](../../../specs/komaji/SPEC.md#131-the-move-tree)). `green` and 5 fail the `where` of their domain, because no card of Bob's hand has them.

The option rule passes. `.color` on an element of `p.hand` has the label `Group(others(Binder(p)))`, and the binder over `others(current)` gives the distinct fact `Binder(p) ≠ Current`, so `member(Current, others(Binder(p)))` is `True` ([CHECKER section 9.4](../../../specs/komaji/CHECKER.md#94-read-labels), [section 9.7](../../../specs/komaji/CHECKER.md#97-the-option-rule-e0802)). `when clues > 0` reads a public variable. The `turns` node gets no `W0804`, because the enum cover gives the domain of `c` the public label of `p.hand.count`, and the literal range `1..5` equals the range type of `.rank` ([CHECKER section 9.9](../../../specs/komaji/CHECKER.md#99-observable-facts-w0804)).

Alice chooses `hint_color(Bob, red)`. `clues` becomes 7. The loop visits Bob's red 1 and red 4 and sets `color_clue` to `red` on both. Bob sees both handles change, because `color_clue` is a public variable field ([SPEC section 4.3](../../../specs/komaji/SPEC.md#43-components-and-pieces)). The move record names `red`, which every viewer receives as itself ([SPEC section 14.5](../../../specs/komaji/SPEC.md#145-decisions-in-projections)). Each clue now has one leaf in the move tree. The state matches the rule of the game.

### A misplay and the third fuse token

Bob plays blue 3 while the blue firework is empty. `fireworks[card.color]` is the cell of node `blue` ([SPEC section 4.8](../../../specs/komaji/SPEC.md#48-zones-as-collections)), and its `.count` is 0, so the test `3 == 0 + 1` fails. The card moves to `discards`, which is public, so `relocate` clears its reveal set and everyone now sees it ([SEMANTICS section 5.4](../../../specs/komaji/SEMANTICS.md#54-moving-a-piece)). `fuses` becomes 1, and `draw 1` brings a new card into Bob's hand, which Alice sees through the seat set and Bob sees as a handle. The end check at the `Done` stage finds no clause that holds ([SEMANTICS section 7.7](../../../specs/komaji/SEMANTICS.md#77-end-checks)).

With `fuses` at 2, a third misplay sets it to 3. The rest of the action body still runs, then the end check at `Done` takes the first clause in source order, `fuses == 3`. The list literal in `winner []` checks as `List(Player)` ([CHECKER section 4.10](../../../specs/komaji/CHECKER.md#410-declarations)), so the outcome is `Winners([])` and every player loses ([SPEC section 11](../../../specs/komaji/SPEC.md#11-end-conditions)). The game ends before `turn_end`. This matches the rule.

### The last card and the final round (gap G2)

One card is left in the deck, and Alice discards with 7 clue tokens. `draw 1` moves the last card into her hand. `relocate` puts the card in place before it raises `leave(card, deck)`, so `deck.empty` holds in the `when` of the trigger ([SPEC section 10.2](../../../specs/komaji/SPEC.md#102-patterns)), and the queue drains after the `draw` statement, so `last_turns` becomes 3 ([SPEC section 12.4](../../../specs/komaji/SPEC.md#124-resolving-a-move)). The end check at `Done` fails, because `last_turns` is 3. `turn_end(Alice)` is raised, and the queue drains before the end check at `Ended`, so `last_turns` is 2 when it is checked. Bob's turn brings it to 1, and Alice's next turn brings it to 0. The end check at `Ended` after that turn finds the third clause true. Each player had exactly one turn after the last draw, as the rule says.

The outcome is `score points()`. Every player gets rank 1, and the match result records the shared score, the number of cards on the fireworks ([SPEC section 11](../../../specs/komaji/SPEC.md#11-end-conditions), [SEMANTICS section 7.7](../../../specs/komaji/SEMANTICS.md#77-end-checks)). The clause has the top-level disjunct `flow_done`, so the checker does not warn `W0701` for the `turns` node without `until` ([CHECKER section 11.1](../../../specs/komaji/CHECKER.md#111-unfinished-flows-w0701)).

Disagreement: a perfect game ends at the second clause, `winner players`, before the third is checked. Its result says that every player won and holds no score, while every other complete game holds a score. A client that shows the score of a match shows nothing for 25. `end when points() == 25: score points()` would keep the score in every result.

## Notes on the specification

- Fixed in draft 0.3: an empty winner list can be written as a literal. [CHECKER section 4.10](../../../specs/komaji/CHECKER.md#410-declarations) checks a list literal after `winner` as `List(Player)`, so the game file writes `winner []` and no longer needs a helper function.
- Fixed in draft 0.3: interpolation of an integer and of `none` is specified ([SPEC section 3.6](../../../specs/komaji/SPEC.md#36-literals), [CHECKER section 10.5](../../../specs/komaji/CHECKER.md#105-view-expressions)). The back look now interpolates the optional enum `.color_clue`.
- The count of `put` is a `primary` in [grammar.ebnf](../../../specs/komaji/grammar.ebnf), so a function call as the count needs parentheses, as [SPEC section 7](../../../specs/komaji/SPEC.md#7-effects) says. The game file writes one `put` line per number with a literal count.
- The checker is expected to warn `W0205` five times: at `set clues += 1` in `play` and `discard`, at `set fuses += 1` in `play`, and at `set clues -= 1` in both clue actions ([CHECKER section 8.2](../../../specs/komaji/CHECKER.md#82-range-stores-w0205)). Intervals do not use `when` conditions. The clamp at 8 in `play` is the rule of the game. The `when` clauses, and the end of the game at three fuse tokens, make the other stores safe. The stores of `rank_clue` take a binder over `1..5` and do not warn.
