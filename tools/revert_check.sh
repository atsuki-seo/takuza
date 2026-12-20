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
git -C "$root" worktree add -q --detach "$tmp/tree" HEAD || exit 2
ln -s "$root/.venv" "$tmp/tree/.venv"
if ! git -C "$tmp/tree" revert --no-commit "$commit" >/dev/null 2>&1; then
  echo "cannot revert $commit on HEAD"
  exit 2
fi
failed=""
(cd "$tmp/tree" && tools/check.sh) >"$tmp/check.log" 2>&1 || failed="tools/check.sh"
if [ -z "$failed" ] && [ -x "$tmp/tree/tools/model/check.sh" ]; then
  (cd "$tmp/tree" && tools/model/check.sh && tools/model/check.sh --mutants && tools/model/check.sh --witnesses) >"$tmp/model.log" 2>&1 || failed="tools/model/check.sh"
fi
if [ -n "$failed" ]; then
  echo "revert of $(git -C "$root" log -1 --format='%h %s' "$commit") fails $failed"
  exit 0
fi
echo "revert of $(git -C "$root" log -1 --format='%h %s' "$commit") passes every check"
exit 1
