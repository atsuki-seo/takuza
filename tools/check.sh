#!/bin/sh
set -u
cd "$(dirname "$0")/.."
PY=.venv/bin/python
status=0
$PY -I tools/grammar_check.py specs/komaji/grammar.ebnf examples/*.kmj tools/grammar_cases/accept/*.kmj || status=1
$PY -I tools/grammar_check.py specs/komaji/grammar.ebnf --expect-fail tools/grammar_cases/reject/*.kmj || status=1
$PY -I tools/doc_check.py . || status=1
$PY -I tools/vectors/in_doc.py || status=1
npx -y -p typescript@5 tsc --noEmit --strict specs/komaji/parts-api.d.ts && echo "parts-api.d.ts type-checks" || status=1
exit $status
