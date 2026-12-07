#!/usr/bin/env bash
# REMOVE WHEN: the arrow-vector-fix-ab study (README.md here) is finished.
# verify_fix_tree.sh [TREE]: the provenance check of arm B (default $BASE/x/B-jvm). Every *.py file under TREE/arcadedb must be byte-identical to `git show $FIX_COMMIT:src/arcadedb/<file>` of $FIX_REPO,
# and every *.py file of that commit under src/arcadedb must exist in TREE. The one file that is not in git is arcadedb/_version.py (the wheel build writes it; it comes from the candidate-4 tree): counted separately, never compared.
# Prints the count of files compared. Exit 0 = all identical, 1 = a file differs, is missing or is not in the commit, 3 = the commit is not in the repo, 4 = no tree.
# Read-only: git cat-file / git show and cmp; nothing is written.
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/env.sh"
T=${1:-$BASE/x/B-jvm}
[ -d "$T/arcadedb" ] || { echo "verify_fix_tree.sh: no tree $T" >&2; exit 4; }
git -C "$FIX_REPO" cat-file -e "${FIX_COMMIT}^{commit}" 2> /dev/null || { echo "verify_fix_tree.sh: commit $FIX_COMMIT is not in $FIX_REPO" >&2; exit 3; }
n=0; w=0; bad=0
while IFS= read -r -d '' f; do
  rel=${f#"$T"/}
  if git -C "$FIX_REPO" cat-file -e "$FIX_COMMIT:src/$rel" 2> /dev/null; then
    if cmp -s <(git -C "$FIX_REPO" show "$FIX_COMMIT:src/$rel") "$f"; then n=$((n + 1)); else echo "DIFFERS from $FIX_COMMIT: $rel"; bad=$((bad + 1)); fi
  elif [ "$rel" = arcadedb/_version.py ]; then w=$((w + 1))
  else echo "NOT IN THE COMMIT: $rel"; bad=$((bad + 1)); fi
done < <(find "$T/arcadedb" -name '*.py' -not -path '*/__pycache__/*' -print0 | sort -z)
m=0
while IFS= read -r p; do
  m=$((m + 1))
  [ -f "$T/${p#src/}" ] || { echo "MISSING in the tree: ${p#src/}"; bad=$((bad + 1)); }
done < <(git -C "$FIX_REPO" ls-tree -r --name-only "$FIX_COMMIT" src/arcadedb | grep '\.py$')
echo "verify_fix_tree.sh: $n python files of $T byte-identical to $FIX_COMMIT:src/arcadedb/... (the commit has $m python files under src/arcadedb), $w wheel-only file (arcadedb/_version.py) not compared, $bad problem(s)"
[ "$bad" = 0 ]
