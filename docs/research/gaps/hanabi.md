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

`setup` creates 50 cards, shuffles the deck, and runs `draw hand_size() from deck to p.hand` for each player ([SPEC section 5.5](../../../specs/komaji/SPEC.md#55-setup)). Each card that a draw moves goes through `relocate`, which clears its reveal set and raises `enter(card, Alice.hand)` ([SEMANTICS section 5.4](../../../specs/komaji/SEMANTICS.md#54-moving-a-piece)). The pattern `p.hand` matches the per-player zone and binds `p` to Alice ([SPEC section 10.2](../../../specs/komaji/SPEC.md#102-patterns), [SEMANTICS section 6.1](../../../specs/komaji/SEMANTICS.md#61-raising-an-event)). The queue drains after the `draw` statement, so five trigger bodies run, and each adds Bob's seat to one card's reveal set ([SEMANTICS section 6.2](../../../specs/komaji/SEMANTICS.md#62-drain-points), [section 5.3](../../../specs/komaji/SEMANTICS.md#53-statements)).

Result: by `sees` ([SEMANTICS section 11.2](../../../specs/komaji/SEMANTICS.md#112-visibility-of-a-piece)), Bob sees Alice's five cards with every field, because his seat is in each reveal set. Alice sees five handles that carry only `color_clue` and `rank_clue`, both 0 ([SPEC section 14.3](../../../specs/komaji/SPEC.md#143-piece-identity-in-projections)). The same holds the other way round. This is the intended rule. Every viewer receives the `revealed` events ([SPEC section 14.1](../../../specs/komaji/SPEC.md#141-zone-visibility)), which tell Alice nothing, because every card is always revealed to every other player.

Disagreement: a spectator sees no face at all, because a reveal set holds seats only and a spectator sees what a player who owns nothing sees ([SPEC section 14.7](../../../specs/komaji/SPEC.md#147-spectators)). At a table, a spectator would see every hand. G1 has to decide this.

### A color clue (gap G1)

Alice's turn starts ([SEMANTICS section 7.5](../../../specs/komaji/SEMANTICS.md#75-turns)). Bob holds, bottom to top, red 1, blue 3, red 4, yellow 1, and white 2. `clues` is 8, so `discard` has no legal move, and the legal moves are five `play` moves, five `hint_color(Bob, k)` moves, and five `hint_rank(Bob, k)` moves. The option rule passes: `others(current)` and `clues` are `Public`, and the elements of a `hidden` zone are `Public` because every player sees their count and their handles ([CHECKER section 9.4](../../../specs/komaji/CHECKER.md#94-read-labels), [section 9.7](../../../specs/komaji/CHECKER.md#97-the-option-rule-e0802)).

Alice chooses `hint_color(Bob, red 4)`. `clues` becomes 7. The loop visits Bob's red 1 and red 4 and sets `color_clue` to 1, the `index` of `red`, on both. Bob sees both handles change, because `color_clue` is a public variable field ([SPEC section 4.3](../../../specs/komaji/SPEC.md#43-components-and-pieces)), and the move record shows him the handle of red 4 ([SPEC section 14.5](../../../specs/komaji/SPEC.md#145-decisions-in-projections)). The state matches the rule of the game.

Disagreement: `hint_color(Bob, red 1)` is a second legal move with the same effect, so the move tree has two leaves for the one clue "red". The direct form, `hint_color(p in others(current), c in Color)` with `when any(p.hand, .color == c)`, reads the face field `.color` from the origin `(hand, Binder(p))`. Its `face_label` is `Secret` for a `hidden` zone, and reveals change no label ([CHECKER section 9.4](../../../specs/komaji/CHECKER.md#94-read-labels)). So `visible_to` fails for `Current`, and the checker reports `E0802` ([CHECKER section 9.7](../../../specs/komaji/CHECKER.md#97-the-option-rule-e0802)), although Alice sees every card of Bob's hand at run time. Dropping the `when` would make a clue that touches no card legal, which the rule forbids.

### A misplay and the third fuse token

Bob plays blue 3 while the blue firework is empty. `fireworks[card.color]` is the cell of node `blue` ([SPEC section 4.8](../../../specs/komaji/SPEC.md#48-zones-as-collections)), and its `.count` is 0, so the test `3 == 0 + 1` fails. The card moves to `discards`, which is public, and `relocate` clears its reveal set, so everyone now sees it. `fuses` becomes 1, and `draw 1` brings a new card into Bob's hand, which the trigger reveals to Alice. The end check at the `Done` stage finds no clause that holds ([SEMANTICS section 7.7](../../../specs/komaji/SEMANTICS.md#77-end-checks)).

With `fuses` at 2, a third misplay sets it to 3. The rest of the action body still runs, then the end check at `Done` takes the first clause in source order, `fuses == 3`. `nobody()` returns an empty list, so the outcome is `Winners([])` and every player loses ([SPEC section 11](../../../specs/komaji/SPEC.md#11-end-conditions), [SEMANTICS section 7.7](../../../specs/komaji/SEMANTICS.md#77-end-checks)). The game ends before `turn_end`. This matches the rule.

### The last card and the final round (gap G2)

One card is left in the deck, and Alice discards with 7 clue tokens. `draw 1` moves the last card into her hand. `relocate` puts the card in place before it raises `leave(card, deck)`, so `deck.empty` holds in the `when` of the trigger ([SPEC section 10.2](../../../specs/komaji/SPEC.md#102-patterns)), and `last_turns` becomes 3. The end check at `Done` fails, because `last_turns` is 3. `turn_end(Alice)` is raised, and the queue drains before the end check at `Ended` ([SPEC section 12.4](../../../specs/komaji/SPEC.md#124-resolving-a-move)), so `last_turns` is 2 when it is checked. Bob's turn brings it to 1, and Alice's next turn brings it to 0. The end check at `Ended` after that turn finds the third clause true. Each player had exactly one turn after the last draw, as the rule says.

The clause `flow_done or (deck.empty and last_turns == 0)` has the top-level disjunct `flow_done`, so the checker does not warn `W0701` for the `turns` node without `until` ([CHECKER section 11.1](../../../specs/komaji/CHECKER.md#111-unfinished-flows-w0701)).

Disagreement: the outcome is `rank by points()`. Both keys are equal, so both players get rank 1 ([SEMANTICS section 7.7](../../../specs/komaji/SEMANTICS.md#77-end-checks)). The result says that both players placed first, and it does not hold the team's score, which is the whole result of a game of Hanabi.

## Notes on the specification

- An empty winner list cannot be written as a literal. [SPEC section 11](../../../specs/komaji/SPEC.md#11-end-conditions) says that an empty collection after `winner` makes every player lose. But [CHECKER section 4.10](../../../specs/komaji/CHECKER.md#410-declarations) gives `winner E` a choice of `Player` or `Coll<Player>` instead of an expected type, and [CHECKER section 4.3](../../../specs/komaji/CHECKER.md#43-bidirectional-checking-and-coercions) makes `[]` without an expectation `E0201`. The game file therefore declares `fn nobody() -> list of Player = []`, whose return type gives `[]` its type.
- Interpolation of a non-enum value is not specified. [SPEC section 3.6](../../../specs/komaji/SPEC.md#36-literals) says how an enum value interpolates in an asset path and in text, and [CHECKER section 10.5](../../../specs/komaji/CHECKER.md#105-view-expressions) gives no typing rule for the parts of an `Interp`. The back look interpolates an integer field, `"art/back_{.color_clue}.png"`, and assumes that it becomes its decimal digits.
- The count of `put` is a `primary` in [grammar.ebnf](../../../specs/komaji/grammar.ebnf), so a function call as the count needs parentheses, as in `put (copies(r)) Card(...)`. The game file writes one `put` line per number with a literal count instead.
- The checker is expected to warn `W0205` five times: at `set clues += 1` in `play` and `discard`, at `set fuses += 1` in `play`, and at `set clues -= 1` in both clue actions ([CHECKER section 8.2](../../../specs/komaji/CHECKER.md#82-range-stores-w0205)). Intervals do not use `when` conditions. The clamp at 8 in `play` is the rule of the game. The `when` clauses, and the end of the game at three fuse tokens, make the other stores safe.
