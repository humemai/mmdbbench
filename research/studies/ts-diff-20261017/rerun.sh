#!/usr/bin/env bash
# REMOVE WHEN: the candidates in out/summary.txt are filed or dropped.
# Full rerun, cores 12-15 (docker --cpuset-cpus 12-15 -m 4g, -Xmx2g, jars at /alib, eclipse-temurin:25-jdk + UseCompactObjectHeaders). Needs docker, uv, the jar dirs below.
#   sets: a (12000 rows) b (NaN rows) c (60000 rows) d (NULL tags) e (12000 rows) f (200000 rows)  -> out/<set>/{data.tsv,queries.jsonl,arc.jsonl,duck.jsonl,class.jsonl,compare.txt}
set -eu
cd "$(dirname "$0")"
LIBMAIN=$HOME/build-scratch/jars-a759246daa/arcadedb-lib; LIB2610=$HOME/build-scratch/jars-e5040d0339/arcadedb-lib
SETS="a b c d e" LIB=$LIBMAIN ./run_all.sh                                   # main a759246daa, JDK 25
SETS="a e" LIB=$LIBMAIN JDK=21 SUF=-jdk21 ./run_all.sh                       # main, JDK 21
SETS="a e" LIB=$LIB2610 SUF=-v26102 ./run_all.sh                             # 26.10.2 (e5040d0339), JDK 25
# one command per minimal case (script in repro/, see src/Repro.java):  ./repro.sh repro/<case>.txt   (env LIB, JDK as above)
