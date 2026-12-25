---
name: execution-model-verification
description: >-
  Check the Komaji execution model of specs/komaji/SEMANTICS.md (the trigger
  queue, the flow cursor, decisions, and apply) against its TLA+ model in
  tools/model/ with TLC. Use when a change touches SEMANTICS.md sections 2.2,
  5.2, 5.5, 6 to 9, or 12, when it touches tools/model/, or when
  tools/model/check.sh fails.
targets:
  - '*'
---
# Execution model verification

`tools/model/ExecutionModel.tla` is a TLA+ model of SEMANTICS.md sections 6 to 9. TLC checks every order of moves, answers, submissions, and timeouts of one small game, up to the bounds below. The model is not an engine. Nothing runs Komaji, so the model follows the pseudo-code of SEMANTICS.md, and a finding is a finding about that text.

## What it verifies

Each property is an invariant of the model. A sentence says what it means, and a second says the harm when it breaks.

| Property | Meaning | Harm when it breaks |
| --- | --- | --- |
| `NoStaleReplace` | A submit whose counter is at or below the stored one never changes the stored submission. | A delayed or repeated packet replaces a newer simultaneous choice. |
| `NoEndWhileAsking` | While a resolution waits at an ask, the match ends only by the move limit. | A match ends with an effect half done and an answer that no one can give. |
| `StateIsReplay` | Between moves, the state equals the fold of apply over the history. | Two engines, or one engine replaying a log, reach different states from the same moves. |
| `Progress` | Every resolution reaches a decision or the end within `StepBound` engine steps, and a running state between moves has a decision. | A match hangs with no one able to move. |

`tools/model/mutants/` holds one mutant per property. Each breaks one rule of SEMANTICS.md, and `--mutants` requires TLC to report the property that its `.cfg` names. The witnesses `SimultaneousResolved`, `AskAnswered`, `EndedByMoveLimit`, `TriggerRan`, `EndedByClause`, `TimedOut`, `TimedOutAsk`, `TimedOutSim`, and `Replaced` are invariants written to be violated. `--witnesses` requires each violation, which shows that the bounds reach the behavior.

## Coverage

The model covers these parts of SEMANTICS.md. The operator names are in `ExecutionModel.tla`.

| SEMANTICS.md | Model |
| --- | --- |
| Section 2.2, the state record | `InitRaw`, `NewFrame`, `XFrame`, `NewTurn` |
| Section 5.2, the statement loop | `ExecStep`, `TriggerRunning` |
| Section 5.5, asks and `ask each` | `ExecAsk`, `Pending`, `Result`, `BindAnswer` |
| Section 6.1, raise | `Raise` |
| Section 6.2, drain points | the first branch of `ExecStep` |
| Section 7.2, advance and the end check after an answer | `AdvanceStep`, `NextStepChecks`, `SuspendAtAsk` |
| Section 7.3, Root | `RootStep` |
| Section 7.4, Do | `DoStep` |
| Section 7.5, Turns | `TurnsStep`, `FullCycleIdle` |
| Section 7.6, Simultaneous with `per` | `SimStep`, `Kept`, `OrderLegal` |
| Section 7.7, end checks | `EndCheck` |
| Section 8.1, the current decision | `Decision` |
| Section 8.5 and 9.2, moves and apply | `Accept`, `AcceptAct`, `AcceptAnswer`, `AcceptSubmit`, `CounterIsNew`, `SheetFits`, `LimitStep` |
| Section 12, timeouts | `TimeoutMove` |

The game is written out in Komaji terms in the comment above `Clamp`. Its flow is a `turns` node, a `simultaneous ... per` node, and a `do` block with an `ask each`. It has an ask in a `turn_start` trigger, an ask in a trigger that a statement raises with a second trigger queued behind it, automatic answers, void orders, and a node that ends after a full cycle without a move.

One TLC step of `Engine` is one stage of `step_frame`, one iteration of the statement loop, or one check of `advance`. A player step offers a move only while `busy = "rest"`, so a call of `apply` is one indivisible step for the players, as in an engine.

The model leaves out:

- Expressions, charges, the step limit, rule faults, and rollback (sections 4 and 9.1). No statement of the game faults.
- Records, projection, handles, and randomness (sections 10 and 11).
- Phase, Rounds, Repeat, RepeatUntil, and Single nodes, `end_check_after`, and clauses that read the current player.
- Turns with `once`, `until`, `skip`, `free`, or counterclockwise order, `end turn`, and actions with `after`.
- `If`, `Match`, `ForEach`, and `CallProc`, trigger `when` conditions, and patterns other than the event name.
- Asks with `Count::Sizes` or `Count::Order`, and an `ask each` over a subset of the players.
- A simultaneous node without `per`.
- Moves with a stale sequence number, from a seat that cannot move, or of the wrong kind. `apply` rejects them and keeps the state, so they add no state.
- Clocks. Any open decision may time out at any time.

## Bounds

`ExecutionModel.cfg` holds the bounds that CI checks: `N = 2`, `Goal = 6`, `MaxMoves = 8`, `CMax = 2`, `RLimit = 1`, `StepBound = 40`. TLC finds 2,010,717 distinct states. The longest resolution takes 32 engine steps. All three modes take under a minute on 4 cores, and the CI job `model` stops at 5 minutes.

`ExecutionModelLocal.cfg` holds larger bounds for local runs: `CMax = 3` and `RLimit = 2`, with the rest as in CI. TLC finds 12,160,755 distinct states in about 90 seconds on 16 cores, which is too long for CI. With `N = 3`, TLC passed 47 million states without an end, so three seats need a smaller game. `MaxMoves` stays at 8, because the longest match of the game has 9 moves, and at 9 the limit never ends a running match, so `EndedByMoveLimit` is not reached.

## Sync record

sync commit: 3afac3e

This is the last commit of `specs/komaji/SEMANTICS.md` that the model was confirmed to describe. Move it forward only after you confirm that the model describes SEMANTICS.md at the new commit and all three modes pass. The goal `G-03-MODEL-SYNC` fails when SEMANTICS.md has a commit after this one.

## 1. Decide whether the change touches the model

```bash
git diff 3afac3e -- specs/komaji/SEMANTICS.md
```

Replace `3afac3e` with the sync commit above. The change touches the model when a hunk falls in a section of the coverage table, or adds a construct that one of those sections would run. A change elsewhere in SEMANTICS.md still moves the sync commit, after you confirm that nothing covered changed.

## 2. Run the check

From the repository root:

```bash
tools/model/check.sh && tools/model/check.sh --mutants && tools/model/check.sh --witnesses
```

`check.sh` reads `JAVA` and `TLA2TOOLS`, and falls back to the Temurin JDK 21 and `tla2tools.jar` v1.8.0 in `~/.local/share/takuza-tla/`. TLC writes into a temporary folder, so the run leaves the tree clean. Add `--config tools/model/ExecutionModelLocal.cfg` to check the larger bounds.

Each line starts with `PASS` or `FAIL`. A `FAIL` prints TLC's `Error:` lines and the end of its trace.

## 3. Read the result

Read every result with the `/statechart` skill. For a violation, it gives the shortest path to the broken state as numbered steps. The model has far more states than its chart budget, so it draws only bug paths.

Write its view module in a scratch folder outside the repository. Label a state with the kind and stage of the top flow frame, the id of a waiting ask, and the status and reason of a finished match. Label a step with the last entry of `hist`: the seat, the kind of move, and the timeout mark. Without a view, each state is the whole record.

To read a mutant, give `/statechart` the mutant module and a config that joins `ExecutionModel.cfg` and the mutant's `.cfg`, with `ExecutionModel.tla` in the same folder.

If `/statechart` gives every state of a path the same label, or stops with `Cannot read properties of undefined (reading 'tag')`, its XML reader has cut a TLA+ comment that contains `>`. The `Sequences` module of tla2tools v1.8.0 has such a comment. This was seen with pstack 0.9.185. Read the trace in TLC's own output instead.

## 4. Tell a real finding from a modeling error

1. Write the path as steps in SEMANTICS.md terms: the move, the stage, and the statement of each step.
2. For each step, open the section that the coverage table names and follow its pseudo-code by hand from the state before the step.
3. If SEMANTICS.md does what the model did at every step, the finding is real. Report it with the path in SEMANTICS.md terms. Do not weaken the property, the game, or the bounds until it passes. A fix to the specs goes through `komaji-spec-change`, and then the model follows the fixed text.
4. If SEMANTICS.md does something else at a step, the model is wrong. Fix the operator to match the text, and rerun all three modes.

Bounds cause three other failures:

- `Progress` breaks with `cx.steps` just above `StepBound`, and the path still heads to a decision. The longest resolution grew, for example with more seats. Find the longest one with a temporary invariant `st.cx.steps <= K`, and raise `StepBound` with a margin. A path that loops without a decision is a real finding.
- A witness is no longer violated. The bounds or the game no longer reach that behavior. Widen the bounds or extend the game. Never delete the witness.
- A mutant reports no violation, or another property. The model no longer reaches the case that the mutant breaks. Fix the model or the game until the mutant fails on its own property again.

## 5. Update the model for an intended change

1. Change the operators that the coverage table names for the changed sections. Keep one engine step per stage or statement, and keep the section comments.
2. When the change adds a construct, extend the game only as far as one path reaches it, and add it to the coverage table or the list of what the model leaves out.
3. When the change alters a rule that a mutant breaks, change the mutant so that it still breaks that rule.
4. Run all three modes with the CI bounds. Check that `time tools/model/check.sh` stays under 5 minutes. If it does not, lower the bounds in `ExecutionModel.cfg` and keep the larger ones in `ExecutionModelLocal.cfg`.
5. Update the bounds, the state count, and the coverage in this file. Set the sync commit to the output of `git log -1 --format=%h -- specs/komaji/SEMANTICS.md`.
