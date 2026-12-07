#!/usr/bin/env bash
# REMOVE WHEN: the index differential (2026-10-20) is read. The w1 cases of out-58e00054b1 through 58e00054b1 / JDK 25 / tx with k and i of
# A and B declared LONG (typed), and the same plus a NOTUNIQUE index on each (idx); cores 14-15. typed vs plain: coercion only expected;
# idx vs typed: nothing expected (an index must not change an answer).
set -u; cd "$(dirname "$0")"; L=$HOME/build-scratch/jars-${SHA:-58e00054b1}/arcadedb-lib; S=${SHA:-58e00054b1}
TY="CREATE VERTEX TYPE A; CREATE VERTEX TYPE B; CREATE PROPERTY A.k LONG; CREATE PROPERTY B.k LONG; CREATE PROPERTY A.i LONG; CREATE PROPERTY B.i LONG"
IX="$TY; CREATE INDEX ON A (k) NOTUNIQUE; CREATE INDEX ON B (k) NOTUNIQUE; CREATE INDEX ON A (i) NOTUNIQUE; CREATE INDEX ON B (i) NOTUNIQUE"
PRESQL="$TY" LIB=$L TAG=$S-ty ARC_CPUS=14-15 ./arc2.sh out-58e00054b1/w1.jsonl out-decl/w1.$S.typed.arc.jsonl tx > out-decl/w1.$S.typed.log 2>&1
PRESQL="$IX" LIB=$L TAG=$S-ix ARC_CPUS=14-15 ./arc2.sh out-58e00054b1/w1.jsonl out-decl/w1.$S.idx.arc.jsonl tx > out-decl/w1.$S.idx.log 2>&1
echo IDX-DONE
