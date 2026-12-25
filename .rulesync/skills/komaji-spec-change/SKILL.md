---
name: komaji-spec-change
description: >-
  Change the Komaji language or the Takuza contracts in the order the specs
  require, and keep every dependent document, example, case, vector, and model
  in step. Use for any edit to a file in specs/, such as a new construct, a
  renamed keyword, a new error code, or a fix to the execution model.
targets:
  - '*'
---
# Change the spec

`specs/komaji/SPEC.md` decides any conflict, so every change starts there. One change is one commit. Do not mix two decisions in one commit.

## 1. Record the decision

Find or write the entry in `docs/decisions/open-questions.md`. It has these three lines, plus a reason:

```
- **Status.** Changed in 0.3.
- **Choice.** What the specs now say, with the section.
- **Alternatives.** What was not chosen, and why not.
```

Use "Changed in 0.3" when the specs change and "Decided in 0.3" when the decision is to leave them as they are.

## 2. Edit in this order

Go down the list. Skip a step only when the change does not touch that file, and say so in the commit message.

1. `specs/komaji/SPEC.md`: the rule, the table of keywords in section 3.5 for a new word, and the error table in section 17 for a new code.
2. `specs/komaji/grammar.ebnf`: the syntax. A new keyword goes into `hard_kw`, `gesture_kw`, or `other_soft_kw`, matching SPEC section 3.5.
3. `specs/komaji/CHECKER.md`: the static checks, and section 12 for a new code with the same wording as SPEC section 17.
4. `specs/komaji/SEMANTICS.md`: the execution procedure, the state encoding, and the vectors.
5. `specs/komaji/ir-schema.md`: the IR node, with a JSON example. Raise `ir_version` to `0.3` here and in the golden example of SEMANTICS.md the first time the IR changes in draft 0.3.
6. `specs/komaji/builtin-parts.md`: view parts.
7. `specs/komaji/parts-api.d.ts`: the custom part API.
8. `specs/takuza/contracts.md`: the engine API and the client protocol.
9. `docs/decisions/open-questions.md`: the entry of step 1, if the work changed it.
10. `tools/grammar_cases/accept/` and `tools/grammar_cases/reject/`: one case for each new form, and one for each form the change makes invalid. A parse with two readings fails the check.
11. `tools/vectors/`: when the state encoding, randomness, or handles change, recompute the vectors and update SEMANTICS.md with the new values.
12. The model in `tools/model/`: when SEMANTICS.md changes, follow `execution-model-verification` (`.claude/skills/execution-model-verification/SKILL.md`). It says whether the change touches the model, how to update it, and when to move its sync commit.
13. `examples/`: when a construct is removed or renamed, rewrite every example that uses it in the same commit.

## 3. Run the checks

```bash
tools/check.sh
```

```bash
tools/model/check.sh && tools/model/check.sh --mutants && tools/model/check.sh --witnesses
```

Run the model check when step 12 applied, or when the model exists and SEMANTICS.md changed. When a check fails, find the cause. Do not loosen the check.

## 4. Write the commit

Write the message in English. Name the decision, the sections that changed, and the steps that were skipped.
