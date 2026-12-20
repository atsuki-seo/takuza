# Chess

Chess is a two-player game of perfect information on an 8 by 8 board. Each move is one piece moving along its own pattern. A move may not leave the mover's king attacked. The game ends in checkmate, in stalemate, or in one of several draws: repetition of a position, the fifty-move and seventy-five-move rules, a dead position, or agreement. [chess.kmj](../../../examples/chess.kmj) writes the FIDE Laws of Chess without a clock. The game tests move generation, check and checkmate, castling, en passant, and repetition. Draft 0.2 could write all of them at a high cost: every attack test carried the candidate move as six integers, every helper worked on integer coordinates, and positions were compared one integer at a time. Draft 0.3 removes these costs with `after`, `Cell of Z`, `between`, `values`, and list equality.

| Id | Mechanic | Class | Criterion | Workaround in the example | Proposal | New construct | Decision |
| --- | --- | --- | --- | --- | --- | --- | --- |
| G1 | Sliding pieces need a clear line | built-in | common-and-finite | None after draft 0.3. | A built-in `between(a, b)`: the cells strictly between two cells on one row, column, or diagonal of a grid, or one axis of a hex zone, in order from `a`. It is empty when the cells are not aligned. Checkers jumps, Othello flips, and Amazons need the same line | `between(` | [S16](summary.md#s16) |
| G2 | A move may not leave the mover's king attacked | spec-change | common-and-finite | `record` sets the flag `ep_probe`, which narrows the domains of `step` to the en passant capture, so that `can_act(step, to_move)` can tell the position key whether that capture is legal. | An action clause `after P`. The engine runs the action body on a copy of the state, and the move is legal only when `P` holds in the copy. The checker rejects `ask`, `roll`, `random`, `shuffle`, and `draw` in such a body and in the triggers it can start, so the copy is deterministic. Promotion then becomes an action parameter. Shogi and xiangqi have the same rule | `after not in_check(current)` | [S05](summary.md#s05) |
| G3 | Checkmate and stalemate end the game when the side to move has no legal move | built-in | common-and-finite | The trigger on `action_done` stores `not can_act(step, to_move)` in `stuck` for the end clauses, and the search finds no move in a checkmate only after it runs the trial of every candidate, so the header still raises `max_steps` to 1,000,000. | A built-in `can_act(A, p)`: whether action `A` has at least one legal move with `p` as the current player, decided by the canonical search | `can_act(step, to_move)` | [S19](summary.md#s19) |
| G4 | Squares and the square of a piece in helper functions | spec-change | common-and-finite | None after draft 0.3. | Allow `Cell of Z` in type positions, as `look Cell of Z` already does. Type `.position` as `Cell of Z?` when the component appears in one spatial zone only | `Cell of board` | [S04](summary.md#s04) |
| G5 | Repetition of a position: compare two positions | spec-change | common-and-finite | None after draft 0.3. | Make `list of T` an equality type when `T` is one. Two lists are equal when they have the same length and equal elements in order. Go superko and shogi sennichite need the same test | `count(history, it == key)` | [S06](summary.md#s06) |
| G6 | Repetition of a position: build the key of a position | built-in | common-and-finite | None after draft 0.3. | A built-in `values(S, f)`: the list of `f` over each element of `S`, in the order of `S` | `values(board, sum(it, .kind.code + 6 * .owner.seat))` | [S15](summary.md#s15) |
| G7 | Each player sees the board from their own side | built-in | common-and-finite | None after draft 0.3. | A `flip` prop on `Grid` and `HexGrid` that draws the zone turned by 180 degrees | `Grid(board, flip: me == players[1])` | [S25](summary.md#s25) |
| G8 | Castling | covered | - | | | | [S32](summary.md#s32) |
| G9 | En passant | covered | - | | | | [S32](summary.md#s32) |
| G10 | Promotion by the mover's choice | covered | - | | | | [S32](summary.md#s32) |
| G11 | Steps of the knight, king, and pawn | covered | - | | | | [S32](summary.md#s32) |
| G12 | Fifty-move and seventy-five-move rules, draw claims, dead positions | covered | - | | | | [S33](summary.md#s33) |
| G13 | Draw offers and resignation | covered | - | | | | [S32](summary.md#s32) |

The covered rows rest on these constructs. Castling uses the variable field `moved` and one action that moves the king and the rook. En passant uses the global variables `ep_x` and `ep_y` and a capture from a cell other than the destination. Promotion is the parameter `promo` of `step`. Its domain `promotions(man, dst)` lists the four kinds for a pawn that reaches the last row and the piece's own kind otherwise, and the body sets the variable field `kind`. The steps are enum data and integer arithmetic in `reach`. The draw rules are a counter, a `when` clause on `claim_draw`, and an end clause. A draw offer asks the opponent, as the thief in `gem_market.kmj` does.

These rules are shorter than FIDE, and the hand trace below records each place:

- A draw claim by repetition or by the fifty-move rule is allowed only when the position stands on the board. FIDE also allows a claim with a written move that would produce it.
- A draw may be offered at the start of a turn, before the move. FIDE asks for the offer after the move.
- Dead positions cover king against king, king and one minor piece against king, and king and bishop against king and bishop on squares of one color. A general dead position needs a search over every sequence of legal moves, which the rules do not attempt.
- No clock, so no loss on time.

## Hand trace

No engine exists, so these traces follow the game file through the sections that decide it. White is `players[0]`. Its home row is `y = 7`, and its pawns move toward `y = 0`. Square names such as e2 map to `(x, y)` with a at `x = 0` and rank 8 at `y = 0`, so e2 is `(4, 6)`. The cells of `board` come in row order, `(0, 0)` to `(7, 0)` first ([SEMANTICS 1.4](../../../specs/komaji/SEMANTICS.md#14-seats-zone-instances-and-cells)).

**1. e4, the main mechanic.** White plays `step(m, board[4, 4], pawn)` with `m` the pawn on `(4, 6)`.

- The domain of `man` is `board.pieces where .owner == current and (not ep_probe or .kind == pawn)`. The domains of `dst` and `promo` read the parameters before them ([SPEC 9](../../../specs/komaji/SPEC.md#9-actions), [SPEC 13.2](../../../specs/komaji/SPEC.md#132-how-each-construct-becomes-finite)). `ep_probe` is false, so every white piece is a candidate.
- `pseudo(white, m.position, board[4, 4])`: `m.position` has type `Cell of board?`, because `board` is the only spatial zone that holds a `Chessman` ([CHECKER 4.5](../../../specs/komaji/CHECKER.md#45-member-access)). `src != none` narrows `src` for the rest of the `and` ([CHECKER 4.7](../../../specs/komaji/CHECKER.md#47-narrowing)). `pawn_move` takes its second clause: `src.y == home(white) + fwd(white) == 6`, `dst.y == 6 - 2`, and `(4, 5)` and `(4, 4)` are empty. `promotions` gives `[pawn]`, because row 4 is not the last row.
- The action has `after`, so validation runs the body in a trial on a copy of the state ([SPEC 9.4](../../../specs/komaji/SPEC.md#94-legality-after-the-move), [SEMANTICS 8.2](../../../specs/komaji/SEMANTICS.md#82-domains-and-the-canonical-search)). `passant` is false, `irreversible` and `double` are true. The pawn moves, `ep_x` becomes 4 and `ep_y` becomes 5, `halfmoves` becomes 0, `to_move` becomes black, and `history` is emptied. `end turn` marks the turn ([SPEC 7](../../../specs/komaji/SPEC.md#7-effects)). On the copy, `in_check(white)` finds the king with `king_sq` on `(4, 7)` and no black piece that reaches it, so the move is legal. The engine keeps the trial state, and the body does not run again ([SEMANTICS 9.2](../../../specs/komaji/SEMANTICS.md#92-the-procedure)).
- `action_done(step, white)` runs `record` ([SPEC 12.4](../../../specs/komaji/SPEC.md#124-resolving-a-move), [SEMANTICS 7.5](../../../specs/komaji/SEMANTICS.md#75-turns)). With `ep_probe` set, `can_act(step, black)` offers only black pawns and the cell `(4, 5)`. No black pawn stands on `(3, 4)` or `(5, 4)`, so no candidate passes `pseudo`, and `passant` is false. The key is the 64 square codes from `values`, then the seat 1, -1 for the en passant square, and 15 for `rights()`. `history` holds this one key, and `reps` is 1.
- `stuck` is `not can_act(step, black)`. The search stops at the first legal move in canonical order, the knight on `(1, 0)` to `(0, 2)` ([SPEC 13.3](../../../specs/komaji/SPEC.md#133-canonical-order)), so `stuck` is false. `checked` is false.
- The end checks at `Done` and `Ended` find no clause that holds ([SEMANTICS 7.7](../../../specs/komaji/SEMANTICS.md#77-end-checks)). The turn ends at `end turn` ([SPEC 8.3](../../../specs/komaji/SPEC.md#83-turns)), and black has the next turn.

The trace agrees with the rule. The key holds no en passant square, as in FIDE, where it counts only when a capture is possible.

**2. 1. f3 e5 2. g4 Qh4, the end.** Black plays `step(q, board[7, 4], queen)` with `q` the queen on `(3, 0)`.

- `piece_move`: `reach(queen, black, 4, 4)` holds through `diagonal`. `between(board[3, 0], board[7, 4])` is `(4, 1)`, `(5, 2)`, and `(6, 3)`, all empty after e5 ([SPEC 6.5](../../../specs/komaji/SPEC.md#65-built-in-functions)).
- The trial moves the queen. `in_check(black)` on the copy is false, so the move is legal. `ep_x` becomes -1, so `record` skips `can_act` because `and` stops early ([SPEC 6.1](../../../specs/komaji/SPEC.md#61-precedence)).
- `stuck` is `not can_act(step, white)`. The white king on `(4, 7)` is attacked along the diagonal through `(6, 5)` and `(5, 6)`, which are empty. Each pseudo-legal white move runs its trial, and `after not in_check(white)` fails on every copy: the only flight square `(5, 6)` is on the same diagonal, and no white piece reaches `(6, 5)`, `(5, 6)`, or the queen. So `stuck` is true, and `checked` is true.
- The end check at `Done` takes the clauses in source order ([SPEC 11](../../../specs/komaji/SPEC.md#11-end-conditions)). `resigned` is `none`. `stuck and checked` holds, so black wins.
- With no legal move, the search cannot stop early. It tests every white piece against every cell and runs one trial for each pseudo-legal tuple, and it charges all of it to the resolution ([SPEC 6.5](../../../specs/komaji/SPEC.md#65-built-in-functions), [SPEC 12.8](../../../specs/komaji/SPEC.md#128-step-limit)). The header raises `max_steps` to 1,000,000 for this, by a hand estimate. If the estimate is too low, the match faults instead of ending ([SPEC 12.10](../../../specs/komaji/SPEC.md#1210-rule-faults)).

The trace agrees with the rule. The cost is the workaround of G3.

**3. An en passant capture that exposes the king, through `after`.** White has the king on h5 `(7, 3)` and a pawn on e5 `(4, 3)`. Black has a rook on a5 `(0, 3)` and has just played d7 to d5, so `ep_x` is 3 and `ep_y` is 2. White tries `step(p, board[3, 2], pawn)`.

- `pawn_move` takes its third clause: the step is diagonal, and `(3, 2)` is the en passant square.
- In the trial, `ep_hit(board[4, 3], board[3, 2])` is true, so the body moves the black pawn on `(3, 3)` to `white.captured` and the white pawn to `(3, 2)`. On the copy, `attacked(board[7, 3], black)` finds the rook on `(0, 3)`: `reach` holds through `straight`, and `between` gives `(1, 3)` to `(6, 3)`, which are all empty now. So `in_check(white)` is true, `after` fails, and the move is not legal ([SPEC 9.4](../../../specs/komaji/SPEC.md#94-legality-after-the-move)). The engine drops the copy, and the state does not change.
- The same trial decided the key after d5. In `record`, `can_act(step, white)` with `ep_probe` set had this capture as its only candidate, so `passant` was false and the key holds -1, as FIDE asks when the capture is not legal.

The trace agrees with the rule. The test reads the state after the move, so no helper carries the move as integers. The `ep_probe` flag is the remaining workaround of G2.

**4. Repetition by knight moves.** From the start, both players play Nf3 Nf6 Ng1 Ng8 twice.

- `setup` calls `record`, so `history` holds the start key with white to move ([SPEC 5.5](../../../specs/komaji/SPEC.md#55-setup)). `ep_x` is -1, so `record` does not call `can_act`.
- A knight move is not irreversible, so `history` keeps growing. `set history += key` is the operator `append`, because `key` has the element type `list of int`, so the key goes in as one element ([ir-schema 7.1](../../../specs/komaji/ir-schema.md#71-set-operators)). The field `moved` of a knight is not part of the key, and `rights()` reads only kings and rooks, so the key after Ng8 equals the start key.
- `count(history, it == key)` compares lists of 67 integers. A pair of keys of equal length is compared element by element and stops at the first difference ([SPEC 6.1](../../../specs/komaji/SPEC.md#61-precedence), [SEMANTICS 4.3](../../../specs/komaji/SEMANTICS.md#43-expression-nodes)). After the second Ng8, `reps` is 3, so white may run `claim_draw`, whose `when` reads public variables only ([SPEC 14.6](../../../specs/komaji/SPEC.md#146-the-option-visibility-rule)). After the fourth Ng8, `reps` is 5 and the third end clause draws the game.
- The irreversible-move reset keeps `history` below 151 entries.

The trace agrees with the rule except for the claim with a written move that the list above records.

**Places where the file and the intended rule disagree.**

- Fixed in draft 0.3: the second player sees the board from their own side through `Grid(board, flip: me == players[1])` (G7).
- The draw claim, the draw offer, and dead positions follow the shortened rules above.
- `Reply` lists `decline` before `accept`, so a timeout answer declines a draw offer if a header adds `timeout` ([SPEC 12.9](../../../specs/komaji/SPEC.md#129-timeouts)). The trace found the opposite order, which would have accepted the draw.
- `end when flow_done: draw` never holds, because `resign` is always legal and keeps the `turns` node from finishing ([SPEC 8.2](../../../specs/komaji/SPEC.md#82-turn-order)). It is there so that the flow has a clause at its end.
