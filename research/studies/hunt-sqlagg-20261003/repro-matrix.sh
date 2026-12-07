#!/usr/bin/env bash
# repro-matrix.sh NAME...: runs repro/NAME.java on main/oct/2691 x JDK 25/21, output in repro/out/NAME-LIB-JDK.txt
cd "$(dirname "$0")"; mkdir -p repro/out
for n in "$@"; do
  for l in main oct 2691; do
    for j in 25 21; do
      CPUS=${CPUS:-0-3} ./run.sh repro/$n.java $l $j > repro/out/$n-$l-$j.txt 2>&1
    done
  done
done
