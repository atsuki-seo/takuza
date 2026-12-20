# Chess

Chess is a two-player game of perfect information on an 8 by 8 board. Each move is one piece moving along its own pattern. A move may not leave the mover's king attacked. The game ends in checkmate, in stalemate, or in one of several draws: repetition of a position, the fifty-move and seventy-five-move rules, a dead position, or agreement. [chess.kmj](../../../examples/chess.kmj) writes the FIDE Laws of Chess without a clock. The game tests move generation, check and checkmate, castling, en passant, and repetition. Draft 0.2 can write all of them. The cost is high: every attack test carries the candidate move as six integers, every helper works on integer coordinates, and positions are compared one integer at a time.

| Id | Mechanic | Class | Criterion | Workaround in the example | Proposal | New construct | Decision |
| --- | --- | --- | --- | --- | --- | --- | --- |
| G1 | Sliding pieces need a clear line | built-in | common-and-finite | `clear_after` walks the range `1..d - 1` with a hand-written `sgn` and integer coordinates, and tests each square with `empty_after` | A built-in `between(a, b)`: the cells strictly between two cells on one row, column, or diagonal of a grid, or one axis of a hex zone, in order from `a`. It is empty when the cells are not aligned. Checkers jumps, Othello flips, and Amazons need the same line | `between(` | [S16](summary.md#s16) |
| G2 | A move may not leave the mover's king attacked | spec-change | common-and-finite | Every attack function takes the candidate move as six integers (from, to, and the square of a pawn taken en passant). `empty_after` pretends that the move happened. The king's square after the move is chosen by hand in `safe_after` | An action clause `after P`. The engine runs the action body on a copy of the state, and the move is legal only when `P` holds in the copy. The checker rejects `ask`, `roll`, `random`, `shuffle`, and `draw` in such a body and in the triggers it can start, so the copy is deterministic. Promotion then becomes an action parameter. Shogi and xiangqi have the same rule | `after not in_check(current)` | [S05](summary.md#s05) |
| G3 | Checkmate and stalemate end the game when the side to move has no legal move | built-in | common-and-finite | `step` recomputes `has_move` over every own piece and every cell and stores `stuck` and `checked`. The engine's own test for a turn without a legal move ([SEMANTICS 7.5](../../../specs/komaji/SEMANTICS.md#75-turns)) cannot be used, because `resign` is always legal. A hand count puts a full scan in a checkmate at about 300,000 steps, so the header raises `max_steps` to 1,000,000 | A built-in `can_act(A, p)`: whether action `A` has at least one legal move with `p` as the current player, decided by the canonical search | `can_act(step, to_move)` | [S19](summary.md#s19) |
| G4 | Squares and the square of a piece in helper functions | spec-change | common-and-finite | Every function takes integer coordinates. `file_of`, `rank_of`, `king_x`, and `king_y` scan the board to find a piece's square. A declared type `Cell` and the member `.position` are `Cell(None)`, on which `.x` and `.y` are `E0201` ([CHECKER 4.5](../../../specs/komaji/CHECKER.md#45-member-access)) | Allow `Cell of Z` in type positions, as `look Cell of Z` already does. Type `.position` as `Cell of Z?` when the component appears in one spatial zone only | `Cell of board` | [S04](summary.md#s04) |
| G5 | Repetition of a position: compare two positions | spec-change | common-and-finite | `same(a, b)` compares two lists one index at a time over `0..a.count - 1`, because lists are not equality types ([CHECKER 4.4](../../../specs/komaji/CHECKER.md#44-expressions)) | Make `list of T` an equality type when `T` is one. Two lists are equal when they have the same length and equal elements in order. Go superko and shogi sennichite need the same test | `it == scratch` | [S06](summary.md#s06) |
| G6 | Repetition of a position: build the key of a position | built-in | common-and-finite | The procedure `record` rebuilds the global variable `scratch` with a `for each` loop, because no function can return a list of computed values | A built-in `values(S, f)`: the list of `f` over each element of `S`, in the order of `S` | `values(board, sum(it, .kind.code + 6 * .owner.seat))` | [S15](summary.md#s15) |
| G7 | Each player sees the board from their own side | built-in | common-and-finite | None. The second player sees the board with the first player's pieces at the bottom | A `flip` prop on `Grid` and `HexGrid` that draws the zone turned by 180 degrees | `Grid(board, flip: me == players[1])` | [S25](summary.md#s25) |
| G8 | Castling | covered | - | | | | [S32](summary.md#s32) |
| G9 | En passant | covered | - | | | | [S32](summary.md#s32) |
| G10 | Promotion by the mover's choice | covered | - | | | | [S32](summary.md#s32) |
| G11 | Steps of the knight, king, and pawn | covered | - | | | | [S32](summary.md#s32) |
| G12 | Fifty-move and seventy-five-move rules, draw claims, dead positions | covered | - | | | | [S33](summary.md#s33) |
| G13 | Draw offers and resignation | covered | - | | | | [S32](summary.md#s32) |

The covered rows rest on these constructs. Castling uses the variable field `moved` and one action that moves the king and the rook. En passant uses the global variables `ep_x` and `ep_y` and a capture from a cell other than the destination. Promotion asks the mover to pick from a list of `Kind` members and sets the variable field `kind`. The steps are enum data and integer arithmetic in `reach`. The draw rules are a counter, a `when` clause on `claim_draw`, and an end clause. A draw offer asks the opponent, as the thief in `gem_market.kmj` does.

These rules are shorter than FIDE, and the hand trace below records each place:

- A draw claim by repetition or by the fifty-move rule is allowed only when the position stands on the board. FIDE also allows a claim with a written move that would produce it.
- A draw may be offered at the start of a turn, before the move. FIDE asks for the offer after the move.
- Dead positions cover king against king, king and one minor piece against king, and king and bishop against king and bishop on squares of one color. A general dead position needs a search over every sequence of legal moves, which the rules do not attempt.
- No clock, so no loss on time.

## Hand trace

No engine exists, so these traces follow the game file through the sections that decide it. White is `players[0]`. Its home row is `y = 7`, and its pawns move toward `y = 0`. Square names such as e2 map to `(x, y)` with a at `x = 0` and rank 8 at `y = 0`, so e2 is `(4, 6)`.

**1. e4, the main mechanic.** White plays `step(m, board[4, 4])` with `m` the pawn on `(4, 6)`.

- The domain of `man` is `board.pieces where .owner == current`, and the domain of `dst` reads `man` ([SPEC 9](../../../specs/komaji/SPEC.md#9-actions), [SPEC 13.2](../../../specs/komaji/SPEC.md#132-how-each-construct-becomes-finite)). The canonical search tests each pair in domain order ([SEMANTICS 8.2](../../../specs/komaji/SEMANTICS.md#82-domains-and-the-canonical-search)).
- `legal(white, 4, 6, 4, 4)`: `(4, 4)` holds no white piece. `pawn_move` takes its second clause: `fy == home + fwd == 6`, `ty == 6 - 2`, and `(4, 5)` and `(4, 4)` are empty. `ep_hit` is false, so `safe_after` passes `-1, -1` for the pawn taken en passant. No black piece reaches `(4, 7)` with a clear line, so the move is legal.
- The body runs in order ([SPEC 7](../../../specs/komaji/SPEC.md#7-effects)). `dst.pieces` is empty, so nothing is captured. The pawn moves, `ep_x` becomes 4 and `ep_y` becomes 5, `halfmoves` becomes 0, and `to_move` becomes black. `has_move(black)` finds the knight move from `(1, 0)` to `(0, 2)`, so `stuck` is false. The pawn move clears `history`. `record` writes 64 square codes, the seat 1, `passant_key()`, and `rights()` as 15. `passant_key()` is -1, because no black pawn stands on `(3, 4)` or `(5, 4)`, so the key matches FIDE, where an en passant square counts only when a capture is possible. `reps` is 1.
- `end turn` ends the turn after the body ([SPEC 8.3](../../../specs/komaji/SPEC.md#83-turns)). The end checks at `Done` and `Ended` find no clause that holds ([SEMANTICS 7.5](../../../specs/komaji/SEMANTICS.md#75-turns), [SEMANTICS 7.7](../../../specs/komaji/SEMANTICS.md#77-end-checks)), and black has the next turn.

The trace agrees with the rule.

**2. 1. f3 e5 2. g4 Qh4, the end.** Black plays `step(q, board[7, 4])` with `q` the queen on `(3, 0)`.

- `piece_move`: `reach(queen, black, 4, 4)` holds through `diagonal`. `clear_after` walks `k` from 1 to 3 over `(4, 1)`, `(5, 2)`, and `(6, 3)`, which are empty after e5. `safe_after` finds the black king on `(4, 0)` safe.
- In the body, `has_move(white)` tests every white piece against every cell. Each pseudo-legal move fails `safe_after`, because the queen reaches `(4, 7)` through `(6, 5)` and `(5, 6)`, and no white piece can reach either square except the king on `(5, 6)`, which the queen also attacks. So `stuck` is true. `in_check(white)` is true by the same line, so `checked` is true.
- The end check at `Done` takes the clauses in source order ([SPEC 11](../../../specs/komaji/SPEC.md#11-end-conditions), [SEMANTICS 7.7](../../../specs/komaji/SEMANTICS.md#77-end-checks)). `resigned` is `none`. `stuck and checked` holds, so black wins.
- This resolution is the most expensive kind, because `has_move` cannot stop early. Each step of the evaluation counts against the step limit ([SPEC 12.8](../../../specs/komaji/SPEC.md#128-step-limit), [SEMANTICS 4.2](../../../specs/komaji/SEMANTICS.md#42-steps)). The count of G3 is a hand count. If it is too low, the match faults instead of ending ([SPEC 12.10](../../../specs/komaji/SPEC.md#1210-rule-faults)).

The trace agrees with the rule. The cost is the gap of G3.

**3. An en passant capture that exposes the king, a gap.** White has the king on h5 `(7, 3)` and a pawn on e5 `(4, 3)`. Black has a rook on a5 `(0, 3)` and has just played d7 to d5, so `ep_x` is 3 and `ep_y` is 2. White tries `step(p, board[3, 2])`.

- `pawn_move` takes its third clause: the step is diagonal and `(3, 2)` is the en passant square. `ep_hit(4, 3, 3, 2)` is true, so `safe_after` passes `ex = 3` and `ey = 3`.
- `attacked_after(7, 3, black, 4, 3, 3, 2, 3, 3)` skips the black pawn on `(3, 3)`, because it is the pawn taken. The rook on `(0, 3)` reaches `(7, 3)` through `straight`. `clear_after` walks `(1, 3)` to `(6, 3)`. `empty_after` treats `(3, 3)` as empty through `ex, ey` and `(4, 3)` as empty through `fx, fy`. The line is clear, so the king would be attacked and the move is not legal ([SPEC 13.1](../../../specs/komaji/SPEC.md#131-the-move-tree)).

The trace agrees with the rule. It shows the workaround of G2: the move is threaded as six integers through four functions, and the trace has to follow each one. With an `after` clause the body would move the pieces and `in_check` would read the result.

**4. Repetition by knight moves, a gap.** From the start, both players play Nf3 Nf6 Ng1 Ng8 twice.

- `setup` calls `record`, so `history` holds the start position with white to move ([SPEC 5.5](../../../specs/komaji/SPEC.md#55-setup)).
- A knight move is not irreversible, so `history` keeps growing. `set scratch += ...` appends one integer at a time, and `set history += scratch` appends the whole list as one element ([ir-schema 7.1](../../../specs/komaji/ir-schema.md#71-set-operators)). The field `moved` of a knight is not part of the key, and `rights()` reads only kings and rooks, so the key after Ng8 equals the start key.
- After the second Ng8, `count(history, same(it, scratch))` is 3, so white may run `claim_draw`, whose `when` reads public variables only ([SPEC 14.6](../../../specs/komaji/SPEC.md#146-the-option-visibility-rule)). After the fourth Ng8, `reps` is 5 and the third end clause draws the game.
- `same` compares 67 integers for each earlier position. The irreversible-move reset keeps `history` below 151 entries.

The trace agrees with the rule except for the claim with a written move that the list above records. It shows the workarounds of G5 and G6.

**Places where the file and the intended rule disagree.**

- The second player sees the board from the first player's side (G7).
- The draw claim, the draw offer, and dead positions follow the shortened rules above.
- `end when flow_done: draw` never holds, because `resign` keeps the `turns` node from finishing. It is there so that the flow has a clause at its end ([SPEC 8.1](../../../specs/komaji/SPEC.md#81-nodes)).
