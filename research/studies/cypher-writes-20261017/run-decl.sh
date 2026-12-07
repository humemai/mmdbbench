#!/usr/bin/env bash
# REMOVE WHEN: the declared-edge-type differential (2026-10-20) is read. The w1 case set of out-58e00054b1 through ArcadeDB 58e00054b1 /
# JDK 25 / tx with R and S declared UNIDIRECTIONAL (EDGEDECL), cores 14-15; compared with the plain-type run out-58e00054b1/w1.arc.jsonl.
set -u; cd "$(dirname "$0")"
LIB=$HOME/build-scratch/jars-58e00054b1/arcadedb-lib TAG=58e00054b1-uni EDGEDECL=UNIDIRECTIONAL ARC_CPUS=14-15 ./arc2.sh out-58e00054b1/w1.jsonl out-decl/w1.uni.arc.jsonl tx > out-decl/w1.uni.arc.log 2>&1
echo DECL-UNI-DONE
