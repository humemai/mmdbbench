#!/usr/bin/env bash
# Rough single-thread search screen on the laptop, only to check a shape inside a real search. Nothing from it is posted.
set -euo pipefail
S=$BUILD_SCRATCH/tv169/screen
M=(--add-modules jdk.incubator.vector)
reps=$1
shift
for r in $(seq "$reps"); do
    for jv in 21 25; do
        J=$BUILD_SCRATCH/exact-scan-micro-20261106/jdk$jv
        for n in "$@"; do
            f="$S/out/search-$jv-$n-$r.txt"
            taskset -c 2 "$J/bin/java" -Xms1g -Xmx1g "${M[@]}" -cp "$S/out/shape-$n:$S/out/harness:$S/out/lib" ai.humem.tiervec.SearchP50 >"$f" 2>&1 || { echo "FAIL $jv $n"; tail -5 "$f"; continue; }
            printf 'jdk%s rep%s %-11s ' "$jv" "$r" "$n"
            sed -n 's/^SEARCH .*p50_ns=\([0-9]*\) .*recall=\([0-9.]*\) .*/p50_ns=\1 recall=\2/p' "$f"
        done
    done
done
