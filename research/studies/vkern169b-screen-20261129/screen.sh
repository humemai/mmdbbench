#!/usr/bin/env bash
# Rough screen on the laptop, only to choose between shapes of the lane sum. Not a measurement; nothing from it is posted.
# screen.sh build | screen.sh run REPS SHAPE...
set -euo pipefail
S=$BUILD_SCRATCH/tv169/screen
W=$BUILD_SCRATCH/tv169/wt
KIT=$REPOS/humemai/mmdbbench/.notes/bench/repros/vkern169-20261128
J21=$BUILD_SCRATCH/exact-scan-micro-20261106/jdk21
J25=$BUILD_SCRATCH/exact-scan-micro-20261106/jdk25
M=(--add-modules jdk.incubator.vector)
if [ "$1" = build ]; then
    rm -rf "$S/out"
    mkdir -p "$S/out/lib" "$S/out/harness"
    find "$W/src/main/java" -name '*.java' >"$S/out/sources.txt"
    "$J21/bin/javac" -J-Xmx1g -d "$S/out/lib" "${M[@]}" @"$S/out/sources.txt" 2>&1 | grep -v 'incubator' || true
    "$J21/bin/javac" -J-Xmx1g -d "$S/out/harness" "${M[@]}" -cp "$S/out/lib" "$KIT/harness/ai/humem/tiervec/KernMicro.java" 2>&1 | grep -v 'incubator' || true
    for d in "$S"/shapes/*/; do
        n=$(basename "$d")
        mkdir -p "$S/out/shape-$n"
        "$J21/bin/javac" -J-Xmx1g -d "$S/out/shape-$n" "${M[@]}" -cp "$S/out/lib" -sourcepath '' "$d/VKern.java" 2>&1 | grep -v 'incubator' || true
        test -f "$S/out/shape-$n/ai/humem/tiervec/VKern.class"
    done
    echo built
    exit 0
fi
reps=$2
shift 2
for r in $(seq "$reps"); do
    for jv in 21 25; do
        if [ "$jv" = 21 ]; then J=$J21; else J=$J25; fi
        for n in "$@"; do
            f="$S/out/run-$jv-$n-$r.txt"
            taskset -c 2 "$J/bin/java" -Xms512m -Xmx512m "${M[@]}" -Dm.warm="${WARM:-600}" -Dm.blocks=7 -Dm.b768=25600 -Dm.b128=102400 \
                -cp "$S/out/shape-$n:$S/out/harness:$S/out/lib" ai.humem.tiervec.KernMicro >"$f" 2>&1 || { echo "FAIL $jv $n"; tail -5 "$f"; continue; }
            printf 'jdk%s rep%s %-11s ' "$jv" "$r" "$n"
            sed -n 's/^MICRO kernel=\([a-z0-9]*\) n=\([0-9]*\) ns=[0-9.]* ns_med=\([0-9.]*\) .* alloc_b_per_call=\([0-9.]*\)/\1_\2=\3(\4)/p' "$f" | tr '\n' ' '
            sed -n 's/^BITS .* first=\([0-9a-f]*\) warm=\([0-9a-f]*\) last=\([0-9a-f]*\)/\1 \2 \3/p' "$f" | awk '$1!=$2||$2!=$3{c=1} END{print (c?"BITS-CHANGED":"bits-stable")}'
        done
    done
done
