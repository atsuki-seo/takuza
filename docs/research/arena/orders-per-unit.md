# Arena: orders for each unit

This report records the arena run for row S18 of the [gap summary](../gaps/summary.md#s18): one secret order for each unit, for a number of units that changes during the match. The source is diplomacy_orders#G1.

| Fork | Rubric | Candidates | Judge family | Base | Grafts | Decision |
| --- | --- | --- | --- | --- | --- | --- |
| orders-per-unit | D3 fit, coverage of the source gaps, guarantees kept, size of the addition, execution model | 1 `per S` on the node with the participant as subject (opus), 2 `per E` on the node with `current` (opus), 3 `per u in E` on the first action parameter with one submission per unit (sonnet) | fable | 1 | From 2: the submission record and its checks, step costs as sums, no prompt for the fixed argument, a second accept case. From 3: the cost of a sum-shaped tree stated in the spec | [Orders for each unit](../../decisions/open-questions.md#orders-for-each-unit) |

## Synthesis

- **Scores.** The judge gave candidate 1 23 points, candidate 2 22, and candidate 3 15 out of 25. My own reading picked candidate 1 as well.
- **Convergence.** Candidates 1 and 2 are the same design: a `per` clause on the `simultaneous` node, one sheet of orders per participant, a tree that grows with the sum over units, and one end check after the whole node. They differ in how the clause names the participant.
- **Why candidate 1.** It names the participant through the subject, as `skip when` and `rank by` do, so the rule that flow expressions cannot read `current` (`E0301`) keeps no exception. It also removes the `for` clause and the sort workaround of the source game.
- **Why not candidate 3.** Partial submissions and one replacement count per unit add state to every simultaneous frame. A node that mixes actions with and without `per` stays undefined.
- **Grafts.** From candidate 2: the move record `submit` with a list of orders, the check that one illegal order rejects the whole submission, the step cost as the sum over orders, and no prompt for a parameter that `per` fixes. From candidate 3: the plain statement that a submission cannot express a rule between two orders. Such a rule is decided at resolution or in a `do` block. This is the cost of a move tree that grows with the sum.
- **Error code.** The candidates call the new error `E0306`. The legality-after-move arena uses the same number, so the spec change takes the next free codes in the order the changes land.
- **Open points for the spec change.** `W0304` still fires in diplomacy_orders because any `put` outside `setup` bounds a component at 10,000 (defect D13). The size of a sheet in the history is bounded by the node's element bound times 20 replacements.

## Decided design

The text below is candidate 1's design, which the spec change applies with the grafts above.


**Syntax.** `simultaneous_node ::= "simultaneous" name_list [ "per" expr ] [ "for" expr ] NEWLINE`. `per` is already a contextual keyword (`per player`), so the lexicon does not change. `per` comes before `for`, and a second `per` or a `for` before `per` is a syntax error. Example: `simultaneous hold, attack, support per units(it)`.

**Proposed SPEC text.**

- §8.1, node table: "`simultaneous A, B per S [for P]` | Collects one secret order for each element of `S` from each participant, in one submission, and then resolves them (section 12.6)."
- §6.3, rule 4: "`rank by`, `skip when`, and `per` have the player as the subject." `per S` is a flow expression, so it cannot read `current` (`E0301`). It names the participant through the subject: `per units(it)`, `per .hand`.
- §9.3, new paragraph: "In a `per` node, every listed action takes the element as its first argument. The first parameter's domain still decides which elements may take that action, so `attack(u in units(current) where .kind == army, ...)` gives orders to armies only."
- §12.6, step 1, new text for a `per` node: "For each participant, the engine evaluates `S` with the participant as the subject and drops repeated elements, keeping the first of each. It then drops each element that has no legal order. The rest is the participant's element list, in the order of `S`. A participant whose list is empty is left out."
- §12.6, step 2: "In a `per` node, a submission is a sheet with one order for each element of the list, in list order. Each order is a legal move of a listed action whose first argument is that element. Orders are checked one at a time against the same state, so no order constrains another. A replacement replaces the whole sheet." The 20-replacement cap and the counter apply per sheet.
- §12.6, steps 4 and 5: "The engine resolves the sheets in seat order, and the orders of a sheet in list order. Each order is checked and resolved, or voided, on its own."
- §12.6, new last paragraph, for every simultaneous node: "The engine checks the end conditions once, after the last submission resolves, and not after each one. So an end clause never sees the results of only some submissions." §12.4 lists that check point in place of "after a move resolves completely" for moves inside a node.
- §12.9: "In a `per` node, the timeout move is a sheet with the first legal order of each element. Declare the default order first, such as `hold`." A sheet already submitted stays.
- §13.1: "For a `per` decision, the root has one child per element, in list order. Each element node has one child per listed action with a legal order for that element, and below it the values of the second and later parameters. A legal submission is one leaf under every element node."
- §14.5: "In a `per` node, every viewer sees the number of orders of each sheet at the reveal." `W0804` covers it.
- §15.5 and §15.6: "In a `per` node, a binding produces one order, not a submission. The client keeps a draft sheet that starts at the timeout sheet. A gesture replaces the draft order of its element. The `Prompt` shows a confirm button that submits the draft. The draft stays on the client and enters no record." Highlights come from the element subtrees, so a unit is live where it has a legal order of the bound action.

**Cross-element rules.** Constraints between orders, such as two units moving to one province, are not legality. Diplomacy permits them and decides them in adjudication. A game that forbids a combination resolves it in the `do` block after the node, where every order is readable. This keeps legality per element and the move tree linear.

**CHECKER.**

- §7.2 seeds: `per S` is `{FlowExpr}`, a lambda over the participant.
- §4.10: `S` must be a collection of `T`. Every listed action must have a first parameter whose element type accepts `T`. Otherwise `E0306`.
- §9.7: the option set of each listed action also holds the reads of `S`, with the subject as `Current`. A hidden read is `E0802`.
- §9.9, fact 3 extended: a participant is left out, or an element is dropped, when `S` is empty or when `NoMove(A)` holds for every listed `A` with the first argument fixed to the element. The labels of `S.count`, `elems(S)`, and that per-element `NoMove` must be `Public`, otherwise `W0804` at the node.
- §8.5: a `per` node has `nodes = 1 + bound(S) * (1 + Σ rest(A))` with `rest(A) = 1 + n2 + n2*n3 + ... + n2*...*nk`.

**SEMANTICS.**

- IR (`ir-schema.md` §6): `Simultaneous` gains `per: Lambda?` over the participant. No new node kind.
- State (§2.2): `struct Order { action: u32, args: Vec<Value> }`. `Submission` becomes `{ orders: Vec<Order> }`. A plain node's sheet holds exactly one order. The `Simultaneous` frame gains `elems: Vec<Vec<Value>>`, one list per participant and empty for a plain node, and `j: u32`, the order index within sheet `i`. The bytes of every `Simultaneous` frame change. The state vector of §3.3 has no `Simultaneous` frame, so its bytes and hash stay. `format` stays 1, because no engine has stored a state.
- §7.6 `Start`: for a `per` node, evaluate the lambda for each player, drop repeats, and keep each element `e` for which some action in declaration order passes the membership test of `e` against its first parameter (as `check_args` tests one argument) and then `search(.., args = [e])` finds a leaf. Store `elems`. A player with no element left is `LeftOut`.
- §7.6 `Resolve`: if `i == participants.len()`, `end_check`, then pop. If `j` is past the last order of `subs[i]`, `i += 1`, `j = 0`. Otherwise validate order `j` with `participants[i]` current. Void: `emit(Void { .. })`, `j += 1`. Legal: push the body, stage `Body`. `Done`: `j += 1`, stage `Resolve`, with no end check.
- §7.2: `next_step_checks` is true for `Simultaneous` at stages `Resolve`, `Body`, and `Done`. §7.7 lists `Simultaneous` stage `Resolve` at the end of the node in place of stage `Done`.
- §9.2: a `per` submit is valid when `orders.len() == elems[k].len()`, `orders[n].args[0] == elems[k][n]`, and every order passes `node_lists` and `valid_args`. A plain submit has one order. `Submitted` and `SubmissionShown` carry the orders. `Void` names one order.
- §12: the timeout sheet takes, for each element, the first action in declaration order with a legal order, and its first legal arguments.
- `ir-schema.md` §14.2: a `submit` in a `per` node carries `orders: [{action, args}]` in place of `action` and `args`.
- `contracts.md` §3: `move` carries that record. For a `per` decision, the first step of an `expand` path is an element index, and the root children of `tree` are the elements, projected for the player.

