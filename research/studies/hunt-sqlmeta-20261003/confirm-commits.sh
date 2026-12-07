#!/usr/bin/env bash
# confirm-commits.sh LABEL REPRO BAD_REGEX GOOD_REGEX commit...: builds each commit in the bisect worktree and runs the final repro (exit code of bisect-test.sh: 0 good, 1 bad)
LABEL=$1; REPRO=$2; BAD=$3; GOOD=$4; shift 4
W=~/build-scratch/wt-bisect-sqlmeta; N=~/repos/humemai/arcadedb-embedded-python/.notes/bench/repros/hunt-sqlmeta-20261003
for c in "$@"; do
  git -C $W checkout -q --detach $c
  echo "== $c ($(git -C $W log -1 --format=%s | cut -c1-80))" >> $N/out/confirm-$LABEL.log
  $N/bisect-test.sh $N/$REPRO "$BAD" "$GOOD" confirm-$LABEL
  echo "   exit $? (0 = good, 1 = bad)" >> $N/out/confirm-$LABEL.log
done
