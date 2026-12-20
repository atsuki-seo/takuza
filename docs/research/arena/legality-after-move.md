# Arena: legality after the move

This report records the arena run for row S05 of the [gap summary](../gaps/summary.md#s05): legality that depends on the state after the move. The sources are chess#G2 and go#G1. The candidates also judged the related rows S06 (go#G2, superko) and S27 (pandemic_lite#G7, refused consent).

| Fork | Rubric | Candidates | Judge family | Base | Grafts | Decision |
| --- | --- | --- | --- | --- | --- | --- |
| legality-after-move | D3 fit, coverage of the source gaps, guarantees kept, size of the addition, execution model | 1 `after P` with the trial state kept as the result (opus), 2 `after P` checked through a `Trial` context (opus), 3 `after P` with the copy discarded and the body run again (sonnet) | fable | 1 | From 2: `E0306` defined through a `Trial` context kind, `after` of type `bool` without body locals, `can_act` forbidden inside a trial, and the superko rewrite without a new built-in. From 3: the trial's piece id counter is dropped | [Legality after the move](../../decisions/open-questions.md#legality-after-the-move) |

## Synthesis

- **Scores.** The judge gave candidates 1 and 2 23 points each and candidate 3 18 out of 25, and recommended candidate 1.
- **Convergence.** All three add the action item `after P` with `after` as a contextual keyword, test `P` on a trial run of the body on a copy of the state, and forbid `ask`, `roll`, `random`, `shuffle`, and a `draw` with `refill` inside the trial with one new error. So the legal set stays a function of the state and the arguments.
- **Why candidate 1.** It answers every question of the task with the section it changes: actions whose body asks or draws, the cost of enumeration, what the checker rejects, and determinism. It also covers simultaneous actions and gives the `W0804` atoms. The trial ends before `action_done`, so `action_done` triggers may still ask and record. The trial state becomes the state of the resolution, so the body runs once.
- **Hidden information.** In `P`, a piece that the trial can move keeps the face label of its place before the trial. The knowledge rule of CHECKER section 9.6 does not apply inside a trial. So `after` cannot read the top of a hidden deck by moving it.
- **Grafts.** From candidate 2: `E0306` is a new context kind `Trial` in CHECKER section 7 that the existing worklist spreads through calls and triggers. `after` has type `bool` (`E0201`) and cannot read a local of the body. A trial may not call `can_act` (row S19), which also rules out nested trials. Superko needs no new built-in: an `action_done` trigger records the position with `values`, and `after` compares the trial's position with the recorded ones. From candidate 3: the trial allocates piece ids from a counter that it drops, so the real ids do not change.
- **Order of records.** When an accepted move keeps its trial state, the `act` record comes first, then the records of the trial, in the order they were raised.
- **Faults.** A rule fault in the body of an action with `after` makes the move not legal and does not stop the match. The engine records the fault in the match diagnostics so that an author can find it.
- **Rejected.** Candidate 3's second run doubles the work of every accepted move and charges the trial outside the resolution's step limit. Its `W0305` warning needs a provisional bound and is left out.
- **Related rows.** All three candidates agree that refused consent (S27) cannot use `after`, because the refusal is a later private answer. Superko (S06) is written with `after` and the list equality of row S06.
- **Not measured.** No candidate measured the steps of a trial. Chess runs about 40 trials for a full move tree. A position with no legal move runs every tuple.

## Decided design

The text below is candidate 1's design, which the spec change applies with the grafts above.


**Syntax.** One more `action_item`: `"after" expr NEWLINE`. `after` is a contextual keyword, so `var after: int` stays valid. Cases: `chess`, `go`, `names`, and two rejects (`after:` with a block, `after` as a statement).

**SPEC, new section 9.4 "Legality after the move" (proposed text).**

- An action may have one `after P` clause. A move is legal only when its arguments are in their domains, `when` holds, and `P` holds in the trial state of the move.
- The trial state is the state that the move would produce. The engine runs the body on a copy of the state, with `current` set to the actor, and runs the trigger queue after each statement as in [section 12.4](../../../specs/komaji/SPEC.md#124-resolving-a-move) steps 2 and 3. The trial ends when the body has finished and the queue is empty, before `action_done` is raised. `P` is evaluated there, with the parameters bound.
- The trial is part of the candidate check of the complete argument tuple ([section 13.2](../../../specs/komaji/SPEC.md#132-how-each-construct-becomes-finite)). It runs only for tuples that pass `when`. It shares the candidate's step budget. A rule fault or a step overrun in the trial makes the tuple not legal, and the match goes on.
- When an `act` move is accepted, its trial state becomes the state of the resolution, which goes on at step 4. The body does not run twice. So a fault in such a body rejects the move and never stops the match.
- The body, the procedures it calls, and the triggers it can start may not `ask`, `roll`, take `random`, `shuffle`, or `draw` from a stack with `refill` (`E0306`). The trial is then a function of the state and the arguments. A trigger on `action_done` runs after the trial, and it may do all of these.
- A simultaneous action may have `after`. Its trial decides whether a participant has a legal move ([section 12.6](../../../specs/komaji/SPEC.md#126-simultaneous-resolution) step 1). At resolution, a submission whose trial fails is void (step 5).

**CHECKER.**

- [7.4](../../../specs/komaji/CHECKER.md#74-checks): `E0306` walks the call graph and the event graph from the body. The raise sets of [6.1](../../../specs/komaji/CHECKER.md#61-raise-sets) already leave out `action_done`.
- [9.7](../../../specs/komaji/CHECKER.md#97-the-option-rule-e0802): the option set of an action with `after` holds every read of its body, of the procedures and triggers that the body reaches, and of `P`. In `P`, a piece that the trial can move keeps the face label of its origin before the trial. The knowledge rule of [9.6](../../../specs/komaji/CHECKER.md#96-knowledge-in-effect-bodies), where a move to a public zone makes a face public, does not apply, because nobody has seen a trial. So `after` cannot peek at the top of a hidden deck.
- [9.9](../../../specs/komaji/CHECKER.md#99-observable-facts-w0804): `NoMove(A)` gains the atom `Opaque(l)`, with `l` the label of the option set above, and `Void(A)` joins `l`. A stalemate in chess then gets no `W0804`, because every read is public.
- [5.1](../../../specs/komaji/CHECKER.md#51-call-graph-e0501): if `can_act(A, p)` of [S19](../../../docs/research/gaps/summary.md#s19) lands, a call of it adds an edge to the body and `after` of `A`. An action whose trial runs its own action is then `E0501`.
- [8.5](../../../specs/komaji/CHECKER.md#85-decision-bounds-w0304) does not change. `after` only removes leaves.

**SEMANTICS.**

- [8.2](../../../specs/komaji/SEMANTICS.md#82-domains-and-the-canonical-search): at a leaf, `search` evaluates `when`, then `trial(s, cx, a, p, args)`, inside the same `candidate` call. `trial` clones `s`, calls `push_body`, runs `run_exec`, which cannot suspend because of `E0306`, and evaluates `after` on the clone. The search drops the clone, its records, and its clamp records. It keeps candidate faults.
- [8.4](../../../specs/komaji/SEMANTICS.md#84-validating-a-move) and [9.2](../../../specs/komaji/SEMANTICS.md#92-the-procedure): `check_args` returns the trial state. The `Act` branch of `apply` keeps that state and its records instead of calling `push_body`, then sets stage `Body`. Stage `Resolve` of [7.6](../../../specs/komaji/SEMANTICS.md#76-simultaneous) does the same.
- Steps: a trial charges what the body, its triggers, and `P` charge, and nothing for the copy. Engines should copy with an undo log or a persistent structure ([9.1](../../../specs/komaji/SEMANTICS.md#91-rollback)).
- State encoding: no change. The trial never enters the state, so the vectors stay as they are. Determinism holds, because a trial reads no stream and no player, and its step count follows the canonical evaluation.
- Enumeration cost: one trial per complete tuple that passes `when`. In a resolution, the canonical search stops at the first legal move, so a turn's `Choose` stage runs about one trial in chess or Go. A full move tree runs one trial per leaf: about 40 in chess and at most 81 in Go, each with its own budget and outside every resolution.

