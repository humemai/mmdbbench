#!/usr/bin/env bash
# REMOVE WHEN: the candidates of the 2026-10-17 crash-consistency hunt are filed or dropped.
# hunt-ic.sh [RUNS=6]: candidate 1 (T[k] index has more entries than records after index compaction): kill -9 runs (tag icd-*) and clean-stop runs (icc-*), doc workload, 1 thread, default flush.
S=$(cd "$(dirname "$0")" && pwd); R=${1:-6}
export XJ="-Darcadedb.indexCompactionMinPagesSchedule=2 -Darcadedb.indexDefaultPageSize=16384" CLS=cls5 LOGSYNC=0
for r in $(seq 1 "$R"); do
  "$S/cycle.sh" doc 1 default 25 icd-doc-t1-fdefault-r$r-j25 15 20 >> "$S/out/matrix.log" 2>&1
  CLEAN=1 "$S/cycle.sh" doc 1 default 25 icc-doc-t1-fdefault-r$r-j25 15 20 >> "$S/out/matrix.log" 2>&1
done
echo "HUNT-IC DONE" >> "$S/out/matrix.log"
