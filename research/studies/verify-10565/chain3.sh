#!/usr/bin/env bash
# REMOVE WHEN: see BigExp.java. chain3.sh: final head a8af4c6938 of #10565. Builds the engine jar (quiet_build), then the BigExp probe on 140e609b4b (the head the first comment covered) and a8af4c6938, then the
# whole probe set on a8af4c6938 and the comparisons against the existing base logs. Touches logs/ALL3.done (or ALL3.failed). Start: NEED_GB=7 JOB_MEM_GB=8 quiet_build.sh chain3.sh  (the docker jobs have their own -m).
set -u; H=$(cd "$(dirname "$0")" && pwd); F=$H/../fresh-code-7f65a6e642-20261022; L=$H/logs; B=fb6d4c0e68; T=a8af4c6938
$H/build_head.sh a8af4c6938707c4a94c33a15b58df8c1313de92d > $L/build-head3.out 2>&1
grep -q 'engine ok' $L/build-head3.out && grep -q 'marker compareNumberAndTemporal in DateUtils: True' $L/build-head3.out || { touch $L/ALL3.failed; exit 1; }
$H/run_bigexp.sh 140e609b4b; $H/run_bigexp.sh $T
$H/run_all.sh $T; $H/run_tsissue.sh $T
for S in $T; do
  python3 $F/cy_compare.py $H/issue559.jsonl $L/neo-issue559.jsonl $L/arc-issue559-$S.jsonl > $L/cmp-issue559-$S.txt 2>&1
  python3 $F/cy_compare.py $F/min.jsonl $F/cy-out/min-neo.jsonl $L/arc-min-$S.jsonl > $L/cmp-min-$S.txt 2>&1
  python3 $F/cy_compare.py $F/min2.jsonl $F/cy-out/min2-neo.jsonl $L/arc-min2-$S.jsonl > $L/cmp-min2-$S.txt 2>&1
  python3 $F/cy_compare.py $F/cy.jsonl $F/cy-out/neo.jsonl $L/arc-cy-$S.jsonl > $L/cmp-cy-$S.txt 2>&1
done
touch $L/ALL3.done
