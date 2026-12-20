#!/bin/sh
set -u
if [ $# -ne 1 ]; then
  echo "usage: tools/revert_check.sh COMMIT"
  exit 2
fi
root=$(cd "$(dirname "$0")/.." && pwd)
commit=$(git -C "$root" rev-parse --verify "$1^{commit}") || exit 2
tmp=$(mktemp -d "${TMPDIR:-/tmp}/revert-check.XXXXXX")
trap 'git -C "$root" worktree remove --force "$tmp/tree" >/dev/null 2>&1; rm -rf "${tmp:?}"' EXIT
git -C "$root" worktree add -q --detach "$tmp/tree" "$commit" || exit 2
ln -s "$root/.venv" "$tmp/tree/.venv"

results() {
  (
    cd "$tmp/tree" || exit 2
    tools/check.sh >/dev/null 2>&1 && echo "pass tools/check.sh" || echo "fail tools/check.sh"
    if [ -x tools/model/check.sh ]; then
      for mode in "" --mutants --witnesses; do
        tools/model/check.sh $mode >/dev/null 2>&1 && echo "pass tools/model/check.sh $mode" || echo "fail tools/model/check.sh $mode"
      done
    fi
    for p in tools/probes/*/*.py; do
      [ -f "$p" ] || continue
      .venv/bin/python -I "$p" >/dev/null 2>&1 && echo "pass $p" || echo "fail $p"
    done
  )
}

results >"$tmp/before"
if ! git -C "$tmp/tree" revert --no-commit "$commit" >/dev/null 2>&1; then
  echo "cannot revert $commit at its own position"
  exit 2
fi
results >"$tmp/after"
broken=$(grep '^pass ' "$tmp/before" | cut -c6- | while read -r check; do
  grep -qxF "fail $check" "$tmp/after" && echo "$check"
done)
subject=$(git -C "$root" log -1 --format='%h %s' "$commit")
if [ -n "$broken" ]; then
  echo "revert of $subject fails:"
  echo "$broken" | sed 's/^/  /'
  exit 0
fi
echo "revert of $subject breaks no check that passed before it"
exit 1
