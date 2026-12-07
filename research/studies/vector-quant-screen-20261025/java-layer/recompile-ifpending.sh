#!/usr/bin/env bash
# recompile-ifpending.sh (2026-10-28): rebuild the trees whose AdArm.index() builds ArcadeDB indexes, after the double-build fix (DECISIONS 2026-10-28,
# OPEN-ITEMS #82: buildVectorGraphIfPending instead of buildVectorGraphNow after CREATE INDEX): target/ (build.sh), target-lucene/ (the timed build study),
# target-main-f8ae3a8e7f/ (main variant), target-ext/ (reopen/update/filter preps). target-int8/ is left alone (its cells only query; its build runs a smoke).
# Refuses (exit 3, nothing rebuilt) while a vector-quant-screen study is the timed lane's current study: no instrument change inside a running cell.
# Run from the MEASURE lane (MEASURE 1); the build scripts are written to run inside quiet_build, which the lane provides.
set -u
H=$(cd "$(dirname "$0")" && pwd); ST=$H/../../laptop-night-queue-20261022/STATUS.txt
cur=$(grep -aE 'laptop-night (RUN|DONE|PAUSED|FAILED|SKIP)' "$ST" | tail -n 1)
case "$cur" in *" RUN vector-quant-screen"*) echo "deferred: the current timed study is a screen cell: $cur"; exit 3;; esac
echo "current timed study: $cur"
rc=0
for b in build.sh build-lucene-layer.sh build-main-layer.sh build-ext-layer.sh; do   # env.sh picks the tree from L1MAIN/L1LUCENE/L1JVECTOR: none inherited; build-main-layer.sh defaults L1MAIN to f8ae3a8e7f
  echo "== $b $(date -Is)"; env -u L1MAIN -u L1LUCENE -u L1JVECTOR bash "$H/$b" > "$H/log/recompile-$b.log" 2>&1 || { echo "FAILED $b (log/recompile-$b.log)"; tail -n 8 "$H/log/recompile-$b.log"; rc=1; }
done
for t in target target-lucene target-main-f8ae3a8e7f target-ext; do
  c=$H/$t/classes/vq/AdArm.class
  if [ -f "$c" ] && grep -aq buildVectorGraphIfPending "$c" && ! grep -aq buildVectorGraphNow "$c"; then echo "ok $t: AdArm calls buildVectorGraphIfPending"; else echo "NOT OK $t"; rc=1; fi
done
exit $rc
