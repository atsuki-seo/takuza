# Arena: answers from several players at once

This report records the arena run for row S01 of the [gap summary](../gaps/summary.md#s01): several players answer at once and out of turn. The sources are catan#G5 (discards on a 7 and answers to a trade offer), mahjong_calls#G1 (claim windows after a discard), and pandemic_lite#G1 (event cards played between steps). The run also settles defects D09 and D10 of the summary.

| Fork | Rubric | Candidates | Judge family | Base | Grafts | Decision |
| --- | --- | --- | --- | --- | --- | --- |
| several-answers | D3 fit, coverage of the source gaps, guarantees kept, size of the addition, execution model | 1 a block `ask each p in S:` that runs statements per answer (opus), 2 `let x = ask each p in S: pick ...` that binds a map of answers (opus), 3 the same with `T?` answers and replaceable answers (sonnet) | fable | 2 | From 1: the move-tree bound and step cost per participant, self-contained accept cases, and the reasons not to void or drop answers. From 3: builtin-parts and parts-api in the list of changed documents | [Answers from several players at once](../../decisions/open-questions.md#answers-from-several-players-at-once) |

## Synthesis

- **Scores.** The judge gave candidate 2 23 points, candidate 1 22, and candidate 3 16 out of 25, and recommended candidate 2.
- **Convergence.** All three add one statement form, `ask each p in S`, with no new keyword, because `each` is already contextual. All three ask every player of `S` at once, keep the answers secret until all are in, and leave priority to ordinary code such as `max_by`. All three reject events at any instant as real time under D3 and open a window after each action instead.
- **Why candidate 2.** It adds the least: one grammar rule and an optional field on the `Ask` node. The answers stay a local value of type `map Player to list of T`, so resolving priority needs no state variable. It also makes `simultaneous ... for S` resolve in the order of `S`, which fixes defect D10. SPEC section 9.2 names `ask each` for decisions out of turn, which fixes defect D09.
- **Grafts.** From candidate 1: the `W0304` bound of the statement is the largest bound of one participant's ask, and the step cost is that of one ask for each participant. An answer is never void, and a player of `S` is never dropped, because dropping a player tells the table that the player had no option. A passive option goes first, so that a timeout declines. From candidate 3: builtin-parts.md and parts-api.d.ts change too, because a prompt then serves several players.
- **State encoding.** A single ask keeps its encoding. `Waiting` gains the list of pending asks, and the vectors, which hold no waiting ask, keep their bytes. The state format stays 1.
- **Rejected.** Candidate 1's block form needs state variables to gather answers across the block. Candidate 3's `T?` answers fail to type in its own excerpt, and replaceable answers add a counter that no source game needs.
- **Left open.** A window waits for every player, so a game without `timeout` can stall on one player. A secret vote that stays hidden after the window closes is written with `owner_only` pieces.

## Decided design

The text below is candidate 2's design, which the spec change applies with the grafts above.


**Syntax.** `let NAME = ask each P in S: pick COUNT from OPTIONS`, with an optional label block. Grammar: `ask_target ::= or_expr | "each" name "in" where_expr`. `P` is bound in the `where` of `S`, in `COUNT`, and in `OPTIONS`. `each` is already a contextual keyword.

**Meaning (proposed text for SPEC section 7.2, "Asks to several players").**

- `ask each` may stand wherever `ask` may: action bodies, procedures, named triggers, simultaneous action bodies, and `do` blocks inside a phase. It is not a flow node. A flow `do` block reaches it as an effect.
- The engine evaluates `S` once. It drops repeated players, keeping the first, and keeps the order of `S`.
- For each player of `S`, in order, the engine binds `P` and evaluates `COUNT` and `OPTIONS` as for `ask`, against one state. No valid answer is a rule fault. One valid answer with public options is taken automatically, and only that player learns it ([section 7.1](../../../specs/komaji/SPEC.md#71-ask)).
- Every other player of `S` is asked at once. This is one decision. Each asked player has their own options, move tree, and clock.
- An answer is final. Until the ask closes, only the answering player sees the answer. The others see that the player has answered.
- The ask closes when every asked player has answered. The engine then shows every answer at once, one log entry per answer in the order of `S`, and resumes the effect.
- `NAME` has type `map Player to list of T`, where `T` is the element type of `OPTIONS`. Each entry holds the chosen elements of that player: one element for `pick 1`, and `[]` for a player who was not asked. An empty `S` binds this map with no decision.
- The answers are values. The effect checks a chosen piece again if an earlier resolution could have moved it.
- Priority is effect code. `max_by` returns the first element with the largest key, so the order of `S` breaks ties: `others(current)` gives the head bump of mahjong.
- A player whose clock runs out gets the timeout answer of [section 12.9](../../../specs/komaji/SPEC.md#129-timeouts). With `pick up to N`, that answer is `[]`, which is a pass.
- Section 9.2 becomes: "A turn action belongs to the current player. An out-of-turn decision uses `ask` for one player, `ask each` for several players at once, or a `simultaneous` node." Section 12.2: an ask decision belongs to every asked player who has not answered. Section 14.5: every viewer sees who has answered, and only the answering player sees an answer before the close. In a view, `p.submitted` also holds for a player who has answered the running `ask each`. Section 12.6 step 4 resolves in the order of `S`, not from seat 0.

**CHECKER.**

- `S ⇐ list of Player`, else `E0201`. `P` follows the local scope rules (`E0110`). `E0108`, `E0402`, and `E0601` apply as to `ask`.
- Section 9.7: the deciding player of an `ask each` is `Binder(P)`. So `pick 1 from p.hand where .kind == event_card` passes `E0802`, because `p.hand` is `Owner(Binder(P))`. Section 9.8 sets `public_options` with the same deciding player.
- Section 9.6: `val(NAME)` is `ans(OPTIONS)`, as for `ask`, and `know` is unchanged.
- Section 9.9, fact 1: `W(ask each) = base(body) ⊔ path(ask) ⊔ elems(S)`, because every player sees who is asked. `players where .hand.count > 7` is `Public`.
- Section 8.5: the bound of each asked player is the bound of the same `ask`.

**SEMANTICS.**

- Section 2.2: `struct Waiting { ask: String, seq: u32, each: bool, asks: Vec<Pending> }` and `struct Pending { player: u32, options: Vec<Value>, count: Count, answer: Option<Value>, auto: bool }`, with `asks` in the order of `S`. A plain `ask` is one `Pending` with `each = false`. Section 3.3's state vector has `waiting = None`, so its bytes stay the same. Rerun `tools/vectors/state_vector.py` to confirm.
- Section 5.5: `exec_ask` loops over `S` and fills one `Pending` per player, with `answer` set for an automatic answer. If no `Pending` waits, it binds the map and goes on. Otherwise it sets `waiting` with one `new_seq`.
- Section 8.1: `decision` returns `Ask { seq, ask, waiting }`, where `waiting` is the seats without an answer.
- Section 9.2: an `Answer` from a seat in `waiting` is validated against that seat's `Pending`. It counts one move. If seats are still waiting, `apply` stores the answer and emits `Answered { player, ask, choice }`. The last answer emits one `Answer` record for each answer that was not automatic, in the order of `S`. It then binds `NAME` (the map, or the single answer when `each` is false) and resumes. An answer from a seat that has already answered is `Reject(Stale)`.
- Section 11.5: `Answered` goes to the answering seat in full, and to the others as "seat answered". A plain `ask` closes at its first answer, so it emits only `Answer`, as today.
- Sections 8.3 and 12: the move tree and the timeout move of a seat come from its own `Pending`. Section 7.6: participants keep the order of `for S`, with the first of each repeated player.

