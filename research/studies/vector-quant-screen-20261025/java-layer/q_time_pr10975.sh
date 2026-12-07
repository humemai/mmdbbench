#!/usr/bin/env bash
# q_time_pr10975.sh: laptop night-queue entry for the TIMED PR #10975 cell (README "BINARY search, PR 10975"; the queue runs scripts without arguments). Queue line:
#   vector-quant-screen-20261025/java-layer OUT=pr10975-dbpedia-100k SCRIPT=q_time_pr10975.sh CELL=dbpedia-openai3-1536-100000
# The merge sha is not known when the line is written: it is read from pr10975.merge-sha (written by pr10975_cell.sh from the jars dir verify_on_merge.sh fetched) and cross-checked against the first path of the verify_on_merge
# PINS file (merge first, parent second). Times ad-NONE ad-BINARY jv-BQ jv-FP32 on the merge's jars at their calibrated (ef, rerank), lat / qps1 / qpsN, cores 6,7, the timed lock, in layer1-out-main-<sha10>/<cell>/ab/.
set -u; H=$(cd "$(dirname "$0")" && pwd); CELL=${CELL:-dbpedia-openai3-1536-100000}; PINS=${PINS:-$HOME/build-scratch/verify-on-merge/PINS.bin10968}
die() { echo "q_time_pr10975: $*" >&2; exit 4; }
[ "$CELL" = dbpedia-openai3-1536-100000 ] || die "only dbpedia-openai3-1536-100000 is pre-registered"
[ -s "$H/pr10975.merge-sha" ] || die "no pr10975.merge-sha: the merge was not prepared (pr10975_cell.sh)"
S=$(awk 'NR==1{print $1}' "$H/pr10975.merge-sha"); [ ${#S} -eq 10 ] || die "bad sha '$S'"
[ -s "$PINS" ] && { p1=$(awk '$1=="path"{print $2; exit}' "$PINS"); case $p1 in */jars-$S/arcadedb-lib) ;; *) die "PINS first path '$p1' is not the merge $S";; esac; } || die "no PINS file $PINS"
[ -e "$H/pr10975-prep-$S-$CELL.OK" ] && [ -e "$H/pr10975-dry-$S.OK" ] || die "prep or dry OK marker missing for $S"
export L1MAIN=$S L1BINRR=1 ARMS="ad-NONE ad-BINARY jv-BQ jv-FP32" CELL HEAP=${HEAP:-5g}
exec bash "$H/run_ab_java.sh" time "$CELL"
