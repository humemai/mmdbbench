#!/usr/bin/env bash
# run.sh (2026-11-04): verify ArcadeData/arcadedb PR 11217 (fix for our issue 11212) with the issue's own repro
# (../async-pending-20261103/WaitCompletionThenIdle.java, unchanged): head = PR head 444191929d, base = its merge base b34a11bc75,
# both full lib sets from humemai/arcadedb-embedded-python "Build ArcadeDB engine jars" (exclude-ha-raft-shaded=true), in
# ~/build-scratch/verify-11217/{head,base}. JDK 21 and 25 (Temurin containers), cores 14,15, parallel 1 and 3, ROUNDS rounds each,
# the same number of rounds on base and head (a 0 on head needs as many base runs). Correctness counts only, no timing claim.
# Output: out-jdk21.txt, out-jdk25.txt, then SUMMARY.txt (summary.py). Exit nonzero on missing jars, a build line that does not name
# the expected commit, or incomplete output.
set -euo pipefail
D=$(cd "$(dirname "$0")" && pwd); J=$HOME/build-scratch/verify-11217; R=$D/../async-pending-20261103
ROUNDS=${ROUNDS:-2000}
for a in head base; do ls "$J/$a"/arcadedb-engine-*.jar > /dev/null || { echo "jars missing in $J/$a"; exit 2; }; done
for jdk in 21 25; do
  if [ $jdk = 21 ]; then img=maven:3.9-eclipse-temurin-21; else img=eclipse-temurin:25-jdk; fi
  docker run --rm --cpuset-cpus 14,15 -v "$J:/jars:ro" -v "$R:/r:ro" -e ROUNDS="$ROUNDS" "$img" bash -c '
    java -version 2>&1 | head -1
    for arm in base head; do for p in 1 3; do echo "== engine=$arm parallel=$p"; java -cp "/jars/$arm/*" /r/WaitCompletionThenIdle.java "$ROUNDS" 50 $p; done; done' > "$D/out-jdk$jdk.txt" 2>&1
  grep -q '== engine=head parallel=3' "$D/out-jdk$jdk.txt" || { echo "incomplete output jdk$jdk"; exit 3; }
  echo ALLDONE >> "$D/out-jdk$jdk.txt"
done
python3 -I "$D/summary.py" > "$D/SUMMARY.txt"
cat "$D/SUMMARY.txt"
