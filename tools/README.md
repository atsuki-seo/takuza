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
| `grammar_check.py` | Converts `spec/grammar.ebnf` to a Lark parser and parses every example and every file in `grammar_cases/accept/`. With `--expect-fail`, every file must be rejected, as in `grammar_cases/reject/`. |
| `doc_check.py` | Every relative Markdown link points at a file and heading that exist. The keyword lists in SPEC.md section 3.5 equal `hard_kw` and `soft_kw` in the grammar. Every JSON block in `ir-schema.md` parses and has unique node ids. |
| `check.sh` | Runs both scripts and type-checks `spec/parts-api.d.ts`. |
| `vectors/rng_vectors.py` | Recomputes the random-stream vectors in SEMANTICS.md section 10 with a Python ChaCha20, and cross-checks the block function against RFC 8439 and `openssl enc -chacha20`. |
| `vectors/state_vector.py` | Encodes the initial state of `tic_tac_toe.kmj` by hand, as SEMANTICS.md section 3 defines, and prints its SHA-256. |
