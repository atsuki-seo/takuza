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
| `doc_check.py` | Every relative Markdown link points at a file and heading that exist. The keyword lists in SPEC.md section 3.5 equal the keyword rules of the grammar. The error code tables of SPEC.md section 17 and CHECKER.md section 12 list the same codes with the same wording. Every JSON block in `ir-schema.md` parses and has unique node ids. Every `examples/*.kmj` file has a row in the table of SPEC.md section 19, and every row names a file that exists. |
| `check.sh` | Runs the grammar check, `doc_check.py`, the vector check, the research checker's self-test and skill check, type-checks `specs/komaji/parts-api.d.ts`, and runs every probe in `probes/`, naming each one that fails. |
| `revert_check.sh` | `tools/revert_check.sh COMMIT` checks out the commit in a temporary worktree outside the repository and runs `check.sh`, the three modes of `model/check.sh`, and each probe in `probes/`, once as committed and once with the commit reverted. It exits 0 when a check that passed fails after the revert, so the commit has a regression artifact, and 1 when no check changes. |
| `vectors/rng_vectors.py` | Recomputes the random-stream vectors in SEMANTICS.md section 10 with a Python ChaCha20, and cross-checks the block function against RFC 8439 and `openssl enc -chacha20`. |
| `vectors/state_vector.py` | Encodes the initial state of `tic_tac_toe.kmj` by hand, as SEMANTICS.md section 3 defines, and prints its SHA-256. |
| `research_check.py` | Checks the tables of the research reports in `docs/research/`, one kind per call: `gap`, `summary`, `arena`, `interrogate`, or `prior-art`. Each kind has fixed columns in order. The checker also follows links: a gap row to its summary row, a summary row to its open-questions entry and that entry's Status, Choice, and Alternatives lines, a fork to its arena report, and an interrogate proof to its probe. A `New construct` pattern must appear in its game once the linked entry is "Changed in 0.3". `pending` is accepted only with `--allow-pending`. With `--skill`, it checks the front matter of a skill file. With `--selftest`, it runs the cases in `research_cases/`. |
| `research_cases/` | One good case per kind, and one bad case per error id of `research_check.py`. The first line of a case names the kind, the files to check, and `ok` or the expected error id. The rest holds the files of a small repository, each after a line `=== path`. Cases end in `.case`, so `doc_check.py`, which reads only `.md` files, skips them. |
| `probes/` | The proofs of the findings of the interrogate reports in `docs/research/`, one folder per report. Each probe reads the spec text, runs the rules that it reads on a small case, and exits 1 while its defect is present and 0 when it is not. Some exit 2 when they cannot read the text, and `check.sh` fails on every exit but 0. A report row names its probes under `Proof` and `Regression`. |
| `model/` | A TLA+ model of SEMANTICS.md sections 6 to 9 (`ExecutionModel.tla`), its CI bounds (`ExecutionModel.cfg`) and local bounds (`ExecutionModelLocal.cfg`), and in `mutants/` one mutant per property. [.claude/skills/execution-model-verification/SKILL.md](../.claude/skills/execution-model-verification/SKILL.md) says what it covers and how to read a failure. |
| `model/check.sh` | Runs TLC on the model. Without an argument, TLC must find no violation. With `--mutants`, each mutant must violate the property that its `.cfg` names. With `--witnesses`, each witness must be violated, which shows that the model reaches it. `--config FILE` takes other bounds. It reads `JAVA` and `TLA2TOOLS`. |
| `vectors/in_doc.py` | Runs both vector scripts and checks that every computed hash, handle, and token appears in SEMANTICS.md. |
