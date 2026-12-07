#!/usr/bin/env bash
# Third queue (2026-10-04), after runall2.sh. Cores 4-5, one container at a time, balanced profile only.
# A3: re-runs of A2-oct-jdk25 and A2-98a1-jdk25, whose containers recorded a memory stall (8,117 us and 892 us in
#     total); the A2 files stay in out/ as recorded and the pin/main comparison on JDK 25 uses A1 and A3.
# Y: the comparator yardstick (yardstick.sh, 3 reps of ArcadeDB pin, ArcadeDB main, Milvus, Qdrant).
cd "$(dirname "$0")"
chk() { p=$(powerprofilesctl get); [ "$p" = balanced ] || { echo "PROFILE $p, stopping"; exit 3; }; }
J() { chk; local out=$1; shift; ERRLINES=30 timeout 3000 ./run.sh "$@" > "out/$out" 2>&1; echo "[$(date -u +%TZ)] $out rc=$?"; }
OPS=idx,serial,bmw,walk,taatcur,count,lane,rid,fixed,taat
OUT_TAG=A3-oct-jdk25 J A3-oct-jdk25.txt src/SparseHunt.java oct 25 100000 6 $OPS
OUT_TAG=A3-98a1-jdk25 J A3-98a1-jdk25.txt src/SparseHunt.java 98a1 25 100000 6 $OPS
chk
./yardstick.sh 3
echo "[$(date -u +%TZ)] yardstick rc=$?"
echo ALL-DONE
