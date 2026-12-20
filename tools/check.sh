#!/bin/sh
set -u
cd "$(dirname "$0")/.."
PY=.venv/bin/python
status=0
$PY -I tools/grammar_check.py specs/komaji/grammar.ebnf examples/*.kmj tools/grammar_cases/accept/*.kmj || status=1
$PY -I tools/grammar_check.py specs/komaji/grammar.ebnf --expect-fail tools/grammar_cases/reject/*.kmj || status=1
$PY -I tools/doc_check.py . || status=1
$PY -I tools/vectors/in_doc.py || status=1
out=$($PY -I tools/research_check.py --selftest tools/research_cases) || { echo "$out"; status=1; }
echo "$out" | tail -1
skills=$(ls .claude/skills/*/SKILL.md 2>/dev/null)
if [ -n "$skills" ]; then $PY -I tools/research_check.py --skill $skills || status=1; fi
npx -y -p typescript@5 tsc --noEmit --strict specs/komaji/parts-api.d.ts && echo "parts-api.d.ts type-checks" || status=1
probes=0
for p in tools/probes/*/*.py; do
  probes=$((probes + 1))
  $PY -I "$p" >/dev/null 2>&1 || { echo "probe fails: $p"; status=1; }
done
echo "$probes probes run"
exit $status
