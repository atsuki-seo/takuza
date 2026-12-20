# Interrogate: determinism

This report records the `/interrogate` run on determinism for draft 0.3 (task P4-3). Three adversaries, on the opus, fable, and sonnet models, attacked SEMANTICS sections 2 to 10 and SPEC sections 12, 13, and 18, with the paths that the draft 0.3 constructs open. A finding stays only when a probe proves it. Each probe reads the spec text, runs the rules it reads, and exits 1 while the defect is present. All 9 probes were run again on `draft-0.3` and exited 1. No finding was dropped. Findings that share a root cause are merged.

| Id | Finding | Proof | Resolution | Regression |
| --- | --- | --- | --- | --- |
| D1 | SEMANTICS says both that move validation runs inside the resolution and that it runs outside it, and `resolution_spent` is never defined. Under the inside reading a legal move or a timeout sheet faults the match, and validation charges more than the move tree, so a listed move can fail (SEMANTICS 8.2, 8.4, 9.2, SPEC 12.8, 13.1, 13.2). | [validation_budget_inside](../../tools/probes/determinism/validation_budget_inside.py), [validation_budget_readings](../../tools/probes/determinism/validation_budget_readings.py), [validation_budget_cost](../../tools/probes/determinism/validation_budget_cost.py) | [SEMANTICS 8.4](../../specs/komaji/SEMANTICS.md#84-validating-a-move), [SEMANTICS 9.2](../../specs/komaji/SEMANTICS.md#92-the-procedure), [SPEC 12.8](../../specs/komaji/SPEC.md#128-step-limit) | `tools/probes/determinism/validation_budget_inside.py`, `tools/probes/determinism/validation_budget_readings.py`, `tools/probes/determinism/validation_budget_cost.py` |
| D2 | A nested candidate check, such as `can_act` inside `when`, replaces the candidate budget instead of narrowing it, so the order of the operands of `and` changes the legal set (SEMANTICS 8.2). | [nested_candidate_budget](../../tools/probes/determinism/nested_candidate_budget.py) | [SEMANTICS 8.2](../../specs/komaji/SEMANTICS.md#82-domains-and-the-canonical-search), [SPEC 13.2](../../specs/komaji/SPEC.md#132-how-each-construct-becomes-finite) | `tools/probes/determinism/nested_candidate_budget.py` |
| D3 | A page of the move tree has no step bound, so one page can run many times the step limit (SEMANTICS 8.2, 8.3, SPEC 18). | [legal_page_search](../../tools/probes/determinism/legal_page_search.py), [tree_page_unbounded](../../tools/probes/determinism/tree_page_unbounded.py) | [SEMANTICS 8.3](../../specs/komaji/SEMANTICS.md#83-the-move-tree), [SPEC 13.4](../../specs/komaji/SPEC.md#134-budget), [contracts.md 1](../../specs/takuza/contracts.md#1-the-engine-library) | `tools/probes/determinism/legal_page_search.py`, `tools/probes/determinism/tree_page_unbounded.py` |
| D4 | A store of a collection, its coercion, and list literals charge no element steps, so one resolution within the step limit builds a state too large to encode (SEMANTICS 4.2, 4.6, 5.3, SPEC 12.8). | [nested_list_store](../../tools/probes/determinism/nested_list_store.py) | [SEMANTICS 4.6](../../specs/komaji/SEMANTICS.md#46-stores-and-clamping), [SEMANTICS 5.3](../../specs/komaji/SEMANTICS.md#53-statements), [SPEC 12.8](../../specs/komaji/SPEC.md#128-step-limit) | `tools/probes/determinism/nested_list_store.py` |
| D5 | The element charges of `put`, `move`, `remove`, and `reveal` name no moment, so a fault in the middle of a statement leaves different step counts in different engines (SEMANTICS 4.2, 5.3, 8.2). | [trial_fault_charge](../../tools/probes/determinism/trial_fault_charge.py) | [SEMANTICS 5.3](../../specs/komaji/SEMANTICS.md#53-statements), [SEMANTICS 4.2](../../specs/komaji/SEMANTICS.md#42-steps) | `tools/probes/determinism/trial_fault_charge.py` |
| D6 | The step charge of `longest_trail` allows four readings (SEMANTICS 4.4). | [longest_trail_steps](../../tools/probes/determinism/longest_trail_steps.py) | [SEMANTICS 4.4](../../specs/komaji/SEMANTICS.md#44-built-in-functions) | `tools/probes/determinism/longest_trail_steps.py` |

## Adversaries

- Opus: findings D1, D2, and D6.
- Fable: findings D1, D3, D4, and D5.
- Sonnet: findings D1 and D3.

## The gap of the model

The TLA+ model of [tools/model/](../../tools/model/) has no property that a statement never runs while a resolution waits at an ask. Two adversaries checked the text instead. SEMANTICS guards it in section 5.2 (`run_exec` returns at an ask), section 7.2 (`advance` returns while waiting), and section 9.2 (`apply` does not advance while an `ask each` is open), and `E0306` keeps asks out of trials. Their probes [ask_wait](../../tools/probes/determinism/ask_wait.py) and [ask_wait_guard](../../tools/probes/determinism/ask_wait_guard.py) exit 0 now and exit 1 when the guard of section 9.2 is removed, so `tools/check.sh` runs them as a regression check.

## Read and not broken

The adversaries read the trial copy and its piece ids, the order of records, the order of `ask each` answers, the single end check of a simultaneous node, `end after`, `turn E`, `free`, the timeout of `pick order`, `bags`, `subsets`, `random`, and the vectors, and found nothing they could break.
