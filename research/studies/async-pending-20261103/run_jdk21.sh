#!/usr/bin/env bash
# run_jdk21.sh (2026-11-03): the WaitCompletionThenIdle repro on JDK 21 (temurin 21 in a container, cores 14,15), against the engine jars of the
# passing run (old = dc99d16b7) and the failing run (new = 7399c0d73), both from the arcadedb-jars CI artifacts (kept in ~/build-scratch/async-pending-jars).
# JDK 25 was run by hand earlier (README of this folder / the hand-back). Correctness counts only, no timing claim. Output: out-jdk21.txt.
set -euo pipefail
D=$(cd "$(dirname "$0")" && pwd); J=$HOME/build-scratch/async-pending-jars
[ -f "$J/old/arcadedb-engine-26.11.1-SNAPSHOT.jar" ] && [ -f "$J/new/arcadedb-engine-26.11.1-SNAPSHOT.jar" ] || { echo "jars missing in $J"; exit 2; }
docker run --rm --cpuset-cpus 14,15 -v "$J:/jars:ro" -v "$D:/r:ro" maven:3.9-eclipse-temurin-21 bash -c '
  java -version 2>&1 | head -1
  for jar in old new; do for p in 1 3; do echo "== engine=$jar parallel=$p"; java -cp "/jars/$jar/*" /r/WaitCompletionThenIdle.java 1000 50 $p; done; done' > "$D/out-jdk21.txt" 2>&1
grep -q '== engine=new parallel=3' "$D/out-jdk21.txt" || { echo "incomplete output"; exit 3; }
echo ALLDONE >> "$D/out-jdk21.txt"
