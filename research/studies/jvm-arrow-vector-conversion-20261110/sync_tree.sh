#!/usr/bin/env bash
# sync_tree.sh: put the python files of the worktree ~/build-scratch/wt-vecconv in front of the jars of the candidate-4 JVM tree copy
# ~/build-scratch/wt-vecconv-tree (a plain copy of bindings-post1-glue-ab-20261109/x/B-jvm: jars, jre, _version.py come from there, never hardlinked).
# Only *.py under src/arcadedb (and _native/*.py) are copied, one file at a time with --remove-destination. REMOVE WHEN: the vector-conversion fix is merged.
set -euo pipefail
WT=${WT:-$HOME/build-scratch/wt-vecconv}; TREE=${TREE:-$HOME/build-scratch/wt-vecconv-tree}
[ -f "$TREE/arcadedb/_version.py" ] || { echo "sync_tree.sh: $TREE is not a wheel tree" >&2; exit 1; }
n=0
for f in "$WT"/src/arcadedb/*.py "$WT"/src/arcadedb/_native/*.py; do
  rel=${f#"$WT"/src/}
  mkdir -p "$TREE/$(dirname "$rel")"
  cp --remove-destination "$f" "$TREE/$rel"; n=$((n + 1))
done
find "$TREE/arcadedb" -name __pycache__ -prune -exec rm -rf {} +
echo "sync_tree.sh: $n files copied from $WT/src to $TREE ($(git -C "$WT" rev-parse --short HEAD), dirty: $(git -C "$WT" status --porcelain src | wc -l) paths)"
