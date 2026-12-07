#!/usr/bin/env bash
# REMOVE WHEN: the 2eed9d4a93 probe is read. #10500 group commit (arcadedb.txWalGroupCommit=true) under kill -9: every logged (acknowledged) commit must be present after reopen.
# usage: crash-matrix.sh [RUNS=2] [JDK=25] ; one cycle at a time behind quiet_build.sh, cores 12-13.
cd "$REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/fresh-code-2eed9d4a93-20261021"; R=${1:-2}; J=${2:-25}
for fl in 1 2; do for wl in doc graph ts vec; do for nt in 1 2 4; do for r in $(seq 1 "$R"); do
  tag=gc-$wl-t$nt-f$fl-r$r-j$J
  [ -s "out/$tag.txt" ] && grep -q '^RESULT' "out/$tag.txt" && continue
  NEED_GB=6 $REPOS/humemai/arcadedb-embedded-python/.notes/bench/tools/quiet_build.sh env LIB=$HOME/build-scratch/jars-2eed9d4a93/arcadedb-lib XJ="-Darcadedb.txWalGroupCommit=true" ./crash-cycle.sh $wl $nt $fl $J $tag 6 20 >> out/crash-matrix.log 2>&1
done; done; done; done
echo "CRASH MATRIX DONE $(date)" >> out/crash-matrix.log
