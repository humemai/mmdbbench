#!/usr/bin/env bash
# REMOVE WHEN: ArcadeData/arcadedb#13762 is closed. PR head (99587e8213) against its parent commit (185333f068): CypherRangeRead
# through the triage confirm.sh (JDK 25, then 21; warm-up round 0 and 5 rounds, arms alternating, cores 6,7), the triage scorer,
# then the PhysicalOrderRidFetcher.start count (JDK 25 method timing, not a timing) per build. One run at a time.
set -u
H=$(cd "$(dirname "$0")" && pwd)
C=$H/../regr-confirm-7b587f73bf-20261129
SW=$H/../regression-sweep-66e6cadca0-20261021
BASE=$HOME/build-scratch/tb-lib/185333f068/arcadedb-lib
PR=$HOME/build-scratch/tb-lib/99587e8213/arcadedb-lib
for jdk in 25 21; do
  bash "$C/confirm.sh" "$H/jdk$jdk" "$C/CypherRangeRead.java" "$jdk" 5 "base=$BASE" "head=$PR" > "$H/jdk$jdk.log" 2>&1 || { echo "confirm failed on JDK $jdk"; cat "$H/jdk$jdk.log"; exit 1; }
  cat "$H/jdk$jdk.log"
  uv run --no-project python -I "$C/score_confirm.py" "$H/jdk$jdk" base head > "$H/jdk$jdk.score.txt" || { echo "score failed on JDK $jdk"; exit 1; }
  cat "$H/jdk$jdk.score.txt"
done
mkdir -p "$H/count"
for a in "base=$BASE" "head=$PR"; do
  flock "$HOME/build-scratch/laptop-timed.lock" env CORES=6-7 NICE=0 XMX=2g MEM=3g "$SW/run1.sh" "$C/RangeReadCount.java" "${a#*=}" 25 "$H/count/${a%%=*}" || { echo "count failed: ${a%%=*}"; exit 1; }
  cat "$H/count/${a%%=*}.txt"
done
echo "RUN COMPLETE"
