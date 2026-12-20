# Spec checks

These scripts check the spec files against each other. Run all of them from the repository root:

```bash
python3 -m venv .venv && .venv/bin/pip install -r tools/requirements.txt
```

```bash
tools/check.sh
```

| Script | Checks |
| --- | --- |
| `grammar_check.py` | Converts `specs/komaji/grammar.ebnf` to a Lark parser and parses every example and every file in `grammar_cases/accept/`. A parse that has two readings counts as a failure. With `--expect-fail`, every file must fail, as in `grammar_cases/reject/`. |
| `grammar_cases/ambiguous/` | The self-test of the ambiguity check: a small grammar in which one input has two readings, and that input. `grammar_check.py` must report it with `--expect-fail`. |
| `doc_check.py` | Every relative Markdown link points at a file and heading that exist. The keyword lists in SPEC.md section 3.5 equal the keyword rules of the grammar. The error code tables of SPEC.md section 17 and CHECKER.md section 12 list the same codes with the same wording. Every JSON block in `ir-schema.md` parses and has unique node ids. Every `examples/*.kmj` file has a row in the table of SPEC.md section 19, and every row names a file that exists. Every entry of `docs/decisions/open-questions.md` whose Status line names 0.3 has a Choice line and an Alternatives line. Every `examples/*.kmj` file follows the style of [.claude/skills/komaji-port-game/SKILL.md](../.claude/skills/komaji-port-game/SKILL.md): no comment outside a string, indentation in steps of two spaces, a label line with `en` and `ja` on the game and right after the header of each action, and a section that starts with `view`. |
| `check.sh` | Runs the grammar check on the examples, the grammar cases, and the probe witness games, the ambiguity self-test of `grammar_cases/ambiguous/`, `doc_check.py`, the vector check, the research checker's self-test and skill check, the research checker on every report in `docs/research/`, type-checks `specs/komaji/parts-api.d.ts`, and runs every probe in `probes/`, naming each one that fails. |
| `revert_check.sh` | `tools/revert_check.sh COMMIT` checks out the commit in a temporary worktree outside the repository and runs `check.sh`, the three modes of `model/check.sh`, and each probe in `probes/`, once as committed and once with the commit reverted. It exits 0 when a check that passed fails after the revert, so the commit has a regression artifact, and 1 when no check changes. |
| `vectors/rng_vectors.py` | Recomputes the random-stream vectors in SEMANTICS.md section 10 with a Python ChaCha20, and cross-checks the block function against RFC 8439 and `openssl enc -chacha20`. |
| `vectors/state_vector.py` | Encodes the initial state of `tic_tac_toe.kmj` by hand, as SEMANTICS.md section 3 defines, and prints its SHA-256. |
| `research_check.py` | Checks the tables of the research reports in `docs/research/`, one kind per call: `gap`, `summary`, `arena`, `interrogate`, or `prior-art`. Each kind has fixed columns in order. A gap report must have a `## Hand trace` section with a relative link to a heading of `specs/komaji/SPEC.md`, `CHECKER.md`, or `SEMANTICS.md`. The checker also follows links: a gap row to its summary row, a summary row to its open-questions entry and that entry's Status, Choice, and Alternatives lines, a fork to its arena report, and an interrogate proof to its probe. A `New construct` pattern must appear in its game once the linked entry is "Changed in 0.3". A `spec-change` or `built-in` row whose linked entry is "Changed in 0.3" needs at least one such pattern, or `rule-only` when the change lies in the rules, the checker, or a part. A Regression cell must name a file under `tools/probes/` or `tools/grammar_cases/` that `tools/check.sh` or `tools/model/check.sh` runs by glob or by name, an invariant that a `.cfg` in `tools/model/` lists, or a witness of `tools/model/check.sh`. `pending` is accepted only with `--allow-pending`, in a gap report as in the other kinds. The Base of an arena row must be the label of a candidate, the first word of each entry of Candidates. With `--skill`, it checks the front matter of a skill file. With `--selftest`, it runs the cases in `research_cases/`. |
| `research_cases/` | One good case per kind, and one bad case per error id of `research_check.py`. The first line of a case names the kind, the files to check, and `ok` or the expected error id. The rest holds the files of a small repository, each after a line `=== path`. Cases end in `.case`, so `doc_check.py`, which reads only `.md` files, skips them. |
| `probes/` | The proofs of the findings of the interrogate reports in `docs/research/`, one folder per report. Each probe reads the spec text, runs the rules that it reads on a small case, and exits 1 while its defect is present and 0 when it is not. Some exit 2 when they cannot read the text, and `check.sh` fails on every exit but 0. A report row names its probes under `Proof` and `Regression`. |
| `model/` | A TLA+ model of SEMANTICS.md sections 6 to 9 (`ExecutionModel.tla`), its CI bounds (`ExecutionModel.cfg`) and local bounds (`ExecutionModelLocal.cfg`), and in `mutants/` one mutant per property. [.claude/skills/execution-model-verification/SKILL.md](../.claude/skills/execution-model-verification/SKILL.md) says what it covers and how to read a failure. |
| `model/check.sh` | Runs TLC on the model. Without an argument, TLC must find no violation. With `--mutants`, each mutant must violate the property that its `.cfg` names. With `--witnesses`, each witness must be violated, which shows that the model reaches it. `--config FILE` takes other bounds. It reads `JAVA` and `TLA2TOOLS`. |
| `vectors/in_doc.py` | Runs both vector scripts and checks that every computed hash, handle, and token appears in SEMANTICS.md. |

## Probes

Each probe reads the spec text, runs a small model of the rules it reads, and exits 0 when the spec keeps the guarantee and 1 when the defect is back. `check.sh` runs every probe.

| Probe | Proves |
| --- | --- |
| `probes/secrecy/public_piece_variable.py` | Finding S1 of [interrogate-secrecy.md](../docs/research/interrogate-secrecy.md). |
| `probes/secrecy/local_survives_shuffle.py` | Finding S1 of [interrogate-secrecy.md](../docs/research/interrogate-secrecy.md). |
| `probes/secrecy/track_through_shuffle.py` | Finding S1 of [interrogate-secrecy.md](../docs/research/interrogate-secrecy.md). |
| `probes/secrecy/option_set_follows_token.py` | Finding S1 of [interrogate-secrecy.md](../docs/research/interrogate-secrecy.md). |
| `probes/secrecy/count_only_position_label.py` | Finding S1 of [interrogate-secrecy.md](../docs/research/interrogate-secrecy.md). |
| `probes/secrecy/trial_body_read.py` | Finding S2 of [interrogate-secrecy.md](../docs/research/interrogate-secrecy.md). |
| `probes/secrecy/trial_stale_state_term.py` | Finding S2 of [interrogate-secrecy.md](../docs/research/interrogate-secrecy.md). |
| `probes/secrecy/token_follows_move.py` | Finding S3 of [interrogate-secrecy.md](../docs/research/interrogate-secrecy.md). |
| `probes/secrecy/token_epoch_follows_move.py` | Finding S3 of [interrogate-secrecy.md](../docs/research/interrogate-secrecy.md). |
| `probes/secrecy/ask_answer_declassifies.py` | Finding S4 of [interrogate-secrecy.md](../docs/research/interrogate-secrecy.md). |
| `probes/secrecy/reveal_into_count_only.py` | Finding S5 of [interrogate-secrecy.md](../docs/research/interrogate-secrecy.md). |
| `probes/secrecy/can_act_in_view.py` | Finding S6 of [interrogate-secrecy.md](../docs/research/interrogate-secrecy.md). |
| `probes/secrecy/reveal_keep_rule.py` | Finding S7 of [interrogate-secrecy.md](../docs/research/interrogate-secrecy.md). |
| `probes/secrecy/reveal_lifetime_shown_to.py` | Finding S7 of [interrogate-secrecy.md](../docs/research/interrogate-secrecy.md). |
| `probes/secrecy/count_only_reveal_conflict.py` | Finding S8 of [interrogate-secrecy.md](../docs/research/interrogate-secrecy.md). |
| `probes/determinism/validation_budget_inside.py` | Finding D1 of [interrogate-determinism.md](../docs/research/interrogate-determinism.md). |
| `probes/determinism/validation_budget_readings.py` | Finding D1 of [interrogate-determinism.md](../docs/research/interrogate-determinism.md). |
| `probes/determinism/validation_budget_cost.py` | Finding D1 of [interrogate-determinism.md](../docs/research/interrogate-determinism.md). |
| `probes/determinism/nested_candidate_budget.py` | Finding D2 of [interrogate-determinism.md](../docs/research/interrogate-determinism.md). |
| `probes/determinism/legal_page_search.py` | Finding D3 of [interrogate-determinism.md](../docs/research/interrogate-determinism.md). |
| `probes/determinism/tree_page_unbounded.py` | Finding D3 of [interrogate-determinism.md](../docs/research/interrogate-determinism.md). |
| `probes/determinism/nested_list_store.py` | Finding D4 of [interrogate-determinism.md](../docs/research/interrogate-determinism.md). |
| `probes/determinism/trial_fault_charge.py` | Finding D5 of [interrogate-determinism.md](../docs/research/interrogate-determinism.md). |
| `probes/determinism/longest_trail_steps.py` | Finding D6 of [interrogate-determinism.md](../docs/research/interrogate-determinism.md). |
| `probes/determinism/nested_local_value.py` | Finding D7 of [interrogate-determinism.md](../docs/research/interrogate-determinism.md). |
| `probes/determinism/ask_wait.py` | A statement never runs while a resolution waits at an ask, the property that the model does not check ([interrogate-determinism.md](../docs/research/interrogate-determinism.md#the-gap-of-the-model)). |
| `probes/determinism/ask_wait_guard.py` | A statement never runs while a resolution waits at an ask, the property that the model does not check ([interrogate-determinism.md](../docs/research/interrogate-determinism.md#the-gap-of-the-model)). |

## Helpers

| Script | Does |
| --- | --- |
| `edit.py` | `edit(path, pairs)` replaces each old text of `pairs` with its new text, and stops unless each old text occurs exactly once. Scripted edits of the documents use it. |
