#!/usr/bin/env bash
# Builds libpgorepro.so (Oracle GraalVM native-image --shared --pgo-instrument) and ./build/caller, inside the
# manylinux_2_28 container of the oracle-graalvm-eval study (Oracle GraalVM mounted read-only). Run through the MEASURE queue.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
OG=${OG:-$HOME/build-scratch/oracle-graalvm-25/jdk/graalvm-jdk-25.0.4+7.1}   # env.sh of oracle-graalvm-eval-laptop-20261101
IMAGE=${IMAGE:-quay.io/pypa/manylinux_2_28_x86_64:latest}                    # common.sh of native-e353330c5c
[ -x "$OG/bin/native-image" ] && grep -q 'IMPLEMENTOR="Oracle Corporation"' "$OG/release" && grep -q 'GRAALVM_VERSION="25.0.4"' "$OG/release" \
  || { echo "$OG is not Oracle GraalVM 25.0.4: stop" >&2; exit 1; }
docker image inspect "$IMAGE" > /dev/null
rm -rf "${HERE:?}/build" && mkdir -p "$HERE/build"
rc=0
docker run --rm --cpuset-cpus "${HEAVY_CPUS:-12-15}" -m 6g --memory-swap 6g \
  -v "$HERE:/work" -v "$OG:/graalvm:ro" -e HOME=/tmp -e HOST_UID="$(id -u)" -e HOST_GID="$(id -g)" -e PGO_EXTRA="${PGO_EXTRA:-}" \
  "$IMAGE" bash -euo pipefail -c '
    if ! rpm -q zlib-devel >/dev/null; then dnf install -y --disablerepo="epel*" --setopt=install_weak_deps=False zlib-devel >/dev/null; fi
    cd /work/build && mkdir classes
    /graalvm/bin/javac --add-modules org.graalvm.nativeimage -d classes ../Lib.java
    # no -O flag: Oracle 25.0.4 refuses -O3 with --pgo-instrument (see the eval study README)
    # PGO_EXTRA (2026-11-10, oracle/graal#14861 reply of wirthi): -H:+UnlockExperimentalVMOptions -H:+ProfilingEnableProfileDumpHooks -H:-UnlockExperimentalVMOptions
    /graalvm/bin/native-image --shared --pgo-instrument $PGO_EXTRA -J-Xmx4g -cp classes -o libpgorepro 2>&1 | tee native-image.log
    ls -l libpgorepro.so libpgorepro.h graal_isolate.h
    gcc -O1 -Wall -o caller ../caller.c -I. -L. -lpgorepro -Wl,-rpath,"\$ORIGIN"
    chown -R "$HOST_UID:$HOST_GID" /work/build
  ' || rc=$?
[ "$rc" = 0 ] || { echo "build failed rc=$rc" >&2; exit 1; }
grep -a 'PGO:' "$HERE/build/native-image.log" || echo "WARNING: no 'PGO:' line in build/native-image.log" >&2
echo "built: $HERE/build/libpgorepro.so, $HERE/build/caller"
