#!/usr/bin/env bash
# REMOVE WHEN: the write view differential (2026-10-20) is read. The w1 cases of out-58e00054b1 through jars-<SHA> / JDK 25 / tx with a Graph
# Analytical View over A, B, R, S created before the cases (PRESQL, MODE env, default SYNCHRONOUS); cores 14-15; compared with the plain run.
set -u; cd "$(dirname "$0")"; S=${SHA:-58e00054b1}; M=${MODE:-SYNCHRONOUS}
PRESQL="CREATE VERTEX TYPE A; CREATE VERTEX TYPE B; CREATE EDGE TYPE R; CREATE EDGE TYPE S; CREATE GRAPH ANALYTICAL VIEW g VERTEX TYPES (A, B) EDGE TYPES (R, S) EDGE PROPERTIES (w) UPDATE MODE $M" \
  LIB=$HOME/build-scratch/jars-$S/arcadedb-lib TAG=$S-gav ARC_CPUS=14-15 ./arc2.sh out-58e00054b1/w1.jsonl out-decl/w1.$S.gav-$M.arc.jsonl tx > out-decl/w1.$S.gav-$M.log 2>&1
echo GAVW-DONE
