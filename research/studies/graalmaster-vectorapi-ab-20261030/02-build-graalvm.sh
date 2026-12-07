#!/usr/bin/env bash
# Step 2: build GraalVM CE from the pinned oracle/graal master with mx, inside the manylinux_2_28 container (glibc 2.28, gcc 14.2), then smoke-test Vector API
# compilation with the #14751 reproducer (see 02-inner.sh). Output: $B/graalvm (the CE home, relocatable), record/, logs/02-*.log.
# Method (from the repo's vm/README.md and the G1 study's build_inner.sh): labsjdk-ce (JDK 25 + JVMCI, common.json labsjdk-ce-latest) as the base JDK, mx 7.88.0,
# `mx --primary-suite=substratevm --components=ni,tflsm build`; no libgraal (the builder JIT-compiles the compiler: slower image builds than a release, same code).
# Estimates (G1 study: Graal CE build 31 min on 10 cores, ~16 GB container): 35-50 min on 8 cores, container limit 16 GB, disk ~10 GB under $B/src.
# Queue: MEASURE 0, NEED_GB 16, JOB_MEM_GB 17, HEAVY_CPUS 8-15. Online (mx fetches ASM, JLine, JUnit-free build deps from Maven Central and lafo).
set -euo pipefail
. $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/graalmaster-vectorapi-ab-20261030/common.sh
need_done 01
rm -f "$B/02.done"
docker image inspect "$IMAGE" > /dev/null
{ echo "image $IMAGE $(docker image inspect --format '{{.Id}}' "$IMAGE")"; date -Is; } > "$B/logs/02-image-id.txt"
trap give_back EXIT
cpus="${HEAVY_CPUS:-8-15}"
docker run --rm --cpuset-cpus "$cpus" -m 16g --memory-swap 16g -v "$B:/work" -v "$SCRIPT_DIR/02-inner.sh:/w/02-inner.sh:ro" -v "$SCRIPT_DIR/common.sh:/w/common.sh:ro" -e COMPONENTS="$COMPONENTS" "$IMAGE" bash -euo pipefail /w/02-inner.sh 2>&1 | tee "$B/logs/02-container.log"
[ "${PIPESTATUS[0]}" = 0 ] || { tail -n 60 "$B/logs/02-container.log" >&2; exit 1; }
give_back
trap - EXIT
[ -x "$G/bin/native-image" ] && [ -f "$B/record/jvall-panama.txt" ] || { echo "no GraalVM home or no JvAll record" >&2; exit 1; }
(cd "$G" && sha256sum bin/native-image lib/svm/builder/svm.jar 2> /dev/null) | tee "$B/record/graalvm.sha256"
du -sh "$G" "$B/src" | tee "$B/record/sizes-02.txt"
echo "graalvm done: $(sed -n 1p "$B/record/native-image-version.txt") from graal $GRAAL_SHA" | tee "$B/02.done"
