---
name: komaji-port-game
description: >-
  Write a published board game in Komaji as a stress game, and report every
  place where the language falls short. Use when asked to port a game to Komaji,
  to write a stress game, or to find gaps in the language with a real game.
targets:
  - '*'
---
# Port a game to Komaji

A stress game tests the language against a game it was not written for. The result is two files, named by the game's slug:

- The game: `examples/<slug>.kmj`.
- The gap report: `docs/research/gaps/<slug>.md`.

Change nothing else. Do not edit any file in `specs/`. A gap is recorded, not fixed.

## 1. Read the language

1. Read `specs/komaji/SPEC.md` in full. It decides any conflict.
2. Read `specs/komaji/grammar.ebnf`. The game must parse against it as it is.
3. Read the sections of `specs/komaji/CHECKER.md` and `specs/komaji/SEMANTICS.md` that the game's mechanics touch. Finiteness (SPEC section 13), visibility (SPEC section 14), asks (SPEC section 12.5), and simultaneous actions (SPEC section 12.6) are the usual ones.
4. Read two or three files in `examples/` for the style.

## 2. Write the game

- Write the whole game: setup, every move, scoring, and the end. A shortened rule is allowed only when the gap report says what was shortened and why.
- Use only what the current draft defines. Never invent syntax or a built-in. When a mechanic cannot be written, write the closest workaround that parses and record a gap.
- Follow the examples: no comments, two-space indentation, `label en: ..., ja: ...` on the game and on each action, and one `view:` with a layout or looks and gesture bindings.
- Run the grammar check until the game parses with exactly one reading:

```bash
.venv/bin/python -I tools/grammar_check.py specs/komaji/grammar.ebnf examples/<slug>.kmj
```

## 3. Write the gap report

The report opens with a title and one paragraph on the game. The first table of the file is the gap table, with these columns in this order:

| Column | Holds |
| --- | --- |
| `Id` | `G1`, `G2`, and so on, unique in the report. |
| `Mechanic` | The rule of the game, in a few words. |
| `Class` | `spec-change`, `built-in`, `out-of-scope`, or `covered`. |
| `Criterion` | `common-and-finite` for `spec-change` and `built-in`. `free-text`, `real-time`, or `unbounded-choice` for `out-of-scope`. `-` for `covered`. |
| `Workaround in the example` | What the game file does now instead. |
| `Proposal` | The smallest change to the language that would remove the workaround. |
| `New construct` | Each piece of text, in backticks, that the game would contain after the change, such as `` `claim` ``. Write `-` when there is none yet. Once the linked decision is "Changed in 0.3", a row of class `spec-change` or `built-in` holds a pattern that the game contains, or `rule-only` when the change is to a rule, the checker, or a part and leaves the game text as it is. |
| `Decision` | `pending`. The gap summary links it later. |

Classify by draft 0.3 decision D3 of `plans/komaji-draft-0-3.md`:

- `spec-change`: the mechanic is common in published board games, its moves stay finite and enumerable, and the language needs a new construct or rule.
- `built-in`: as for `spec-change`, but a new built-in function or part is enough.
- `out-of-scope`: the mechanic needs free text, real time, or unbounded choice.
- `covered`: the current draft already expresses the mechanic well. Add one `covered` row for each main mechanic of the game that needed no workaround, so that the summary records what works. `Workaround in the example`, `Proposal`, and `New construct` may be empty in a `covered` row.

Keep one row per root cause. When two rules of the game fail for the same reason, merge them into one row.

After the table, write a section `## Hand trace`. No engine exists, so the meaning of the game is checked by hand. Pick at least three moves that cover the game's main mechanic, its end, and one gap. For each, follow the game file through the sections of SPEC, CHECKER, or SEMANTICS that decide it, name those sections with links, and say what state results. Record any place where the trace and the intended rule of the game disagree.

Run the report check:

```bash
.venv/bin/python -I tools/research_check.py gap docs/research/gaps/<slug>.md
```

## 4. Finish

Both commands above pass, and `tools/check.sh` passes. Commit the two files in one commit whose message names the game.
