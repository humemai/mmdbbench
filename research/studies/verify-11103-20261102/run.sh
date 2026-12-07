#!/usr/bin/env bash
# run.sh JDK   (JDK = 21 | 25; the commits are in shas.sh): the whole verification of ArcadeData/arcadedb#11103 (fix for #11071) on one JDK: ab11103.sh with
# A = PRE c92aafe785 (before #11006), B = PARENT bc35db341d (PR base), C = HEAD (PR head), on 1536 and 128 dimensions. Checks first that each jars folder holds its commit
# (made by jars.sh), then hands the commits to ab11103.sh, which checks them again and the engine jar sha256 inside every query container.
# Output: ~/build-scratch/verify-11103-20261102/jdk<JDK>/out (rounds.tsv, info.txt, SUMMARY.txt, one log per container); databases in .../jdk<JDK>/work (about 2.5 GB).
# Env passed through (defaults in ab11103.sh): ROUNDS=10 DIMS="1536 128" CPUS=14,15 MEM_GB=7 BUILD_HEAP=4g QUERY_HEAP=3g Q1536 W1536 Q128 W128 EF N.
# Exit 0 only when ab11103.sh finished (every container step and every RESULT line present).
set -u
H=$(cd "$(dirname "$0")" && pwd); . "$H/shas.sh"
JDK=${1:?usage: run.sh 21|25}
case "$JDK" in 21|25) ;; *) echo "run.sh: JDK must be 21 or 25" >&2; exit 2;; esac
for full in "$PRE" "$PARENT" "$HEAD"; do
  s=${full:0:10}
  grep -q "$full" "$HOME/build-scratch/jars-$s/BUILD-INFO.txt" 2>/dev/null || { echo "run.sh: $HOME/build-scratch/jars-$s does not hold $full: run jars.sh first" >&2; exit 1; }
  [ -d "$HOME/build-scratch/jars-$s/arcadedb-lib" ] || { echo "run.sh: jars-$s/arcadedb-lib missing" >&2; exit 1; }
done
export EXP_A=$PRE EXP_B=$PARENT EXP_C=$HEAD
export IMAGE=eclipse-temurin:$JDK-jdk
exec bash "$H/ab11103.sh" "$HOME/build-scratch/jars-${PRE:0:10}/arcadedb-lib" "$HOME/build-scratch/jars-${PARENT:0:10}/arcadedb-lib" "$HOME/build-scratch/jars-${HEAD:0:10}/arcadedb-lib"
