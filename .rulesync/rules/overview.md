---
root: true
targets:
  - '*'
globs:
  - '**/*'
---
# Takuza

`CLAUDE.md`, `AGENTS.md`, and the tool-specific rules and skills are generated from `.rulesync/` by `npx --yes rulesync@55.0.0 generate`. Edit `.rulesync/` and regenerate; do not edit the generated files.

This repository holds the design of Komaji, a language for board games, and Takuza, the platform that runs them. It is a draft. Nothing is implemented yet.

## Where things go

- `specs/` is normative. `specs/komaji/SPEC.md` decides any conflict. Read [specs/README.md](specs/README.md) before you change a spec.
- `docs/` explains and records decisions. It never defines behavior. Read [docs/README.md](docs/README.md).
- `examples/` holds the reference games. They have no comments. `specs/komaji/SPEC.md` section 19 says what each one tests.
- `tools/` holds the checks that keep the documents consistent.
- `bench/` holds measurements behind decisions.

## Changing the design

- Change the spec first, then the documents that follow from it: `CHECKER.md`, `SEMANTICS.md`, `ir-schema.md`, `builtin-parts.md`, `parts-api.d.ts`, `contracts.md`.
- Record every provisional or changed choice in `docs/decisions/open-questions.md`, with its status, reason, and alternatives.
- A grammar change needs a case in `tools/grammar_cases/accept/` or `tools/grammar_cases/reject/`. A parse with two readings fails the check.
- A new error code goes into both `SPEC.md` section 17 and `CHECKER.md` section 12, with the same wording.
- A change to state encoding, randomness, or handles needs the vectors in `SEMANTICS.md` recomputed with `tools/vectors/`.

## Skills

The skill sources are under `.rulesync/skills/`. Claude loads `.claude/skills/`; Grok loads `.grok/skills/`.

- `komaji-port-game` writes a published game in Komaji and reports the gaps of the language.
- `komaji-spec-change` changes the specs in order and keeps the dependent files in step.
- `execution-model-verification` checks the execution model of SEMANTICS.md against its TLA+ model with TLC.

## Checks

Run before every commit. CI runs the same script.

```bash
python3 -m venv .venv && .venv/bin/pip install -r tools/requirements.txt
```

```bash
tools/check.sh
```

When SEMANTICS.md or `tools/model/` changes, also run the model check. It needs Java 21 and `tla2tools.jar` v1.8.0, found through `JAVA` and `TLA2TOOLS`. CI runs it in the job `model`.

```bash
tools/model/check.sh && tools/model/check.sh --mutants && tools/model/check.sh --witnesses
```

## Writing

- Documents, comments, and commit messages are in English. This repository is public.
- Specs are reference prose: short declarative sentences, sentence-case headings, no dashes or semicolons as connectors.
- Keep commits small and logical.
