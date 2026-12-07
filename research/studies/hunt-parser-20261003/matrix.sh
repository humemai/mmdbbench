#!/usr/bin/env bash
# matrix.sh FILE...: runs each final/FILE.java on lib-oct, lib-cecb, lib-2691 and on JDK 25 and 21; output in final/out/FILE-LIB-jdkJ.txt (stdout + [stderr] lines)
HERE=$(cd "$(dirname "$0")" && pwd)
for F in "$@"; do for L in oct cecb 2691; do for J in 25 21; do
  CPUS=${CPUS:-8-11} ERRLINES=6 $HERE/run-p.sh $HERE/final/$F.java $L $J > $HERE/final/out/$F-$L-jdk$J.txt 2>&1
done; done; done
