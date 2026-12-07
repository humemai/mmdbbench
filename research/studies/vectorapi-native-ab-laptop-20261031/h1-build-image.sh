#!/usr/bin/env bash
# REMOVE WHEN: the vectorapi-native-ab-laptop study is finished (arm H1 of its README). h1-build-image.sh: the H1 native image = the graalmaster-vectorapi-ab-20261030/03-native-image.sh recipe (VARIANT=compat: same container image, MARCH=compatibility, NI_EXTRA empty, same engine jars,
# the bindings commit 4d012f3114, the GraalVM CE of oracle/graal master e9274fd5f8 at /graalvm) with ONE deliberate difference in the other direction: 03-native-image.sh patches -H:-VectorAPISupport OUT of build-image.sh; this script KEEPS the original flag, so the image has the Vector API OFF like the shipped
# H0 image, but is built by the master toolchain. H1 against H0 is then the GraalVM-version effect (25.4.4.1.1 -> 25.6.0-dev) with the Vector API off on both sides; P1 against H1 is the Vector API effect with the toolchain and -march fixed. build-image.sh is run UNPATCHED from the worktree mounted at /work (its WT line resolves to /work).
# Output: $B/lib-compat-off/{libarcadedb.so,libjvector-x86_64.so,build.log,build.done,sha256.txt}, record/compat-off/. Needs 02.done (the GraalVM CE of step 2). Hard gates after the build: the options line shows -H:-VectorAPISupport and -march=compatibility, GraalVM CE 25.6.0-dev is the builder, the engine buildNumber is e353330c5c, glibc floor 2.28,
# the image is not byte-identical to the shipped H0 image nor to the master Vector-API-on compat image (the toolchain or the flag changed something), libjvector is the Highway library of the other images.
# Queue: MEASURE-QUEUE line, MEASURE 0, NEED_GB 18, JOB_MEM_GB 19, HEAVY_CPUS 8-15 (as graalmaster-image-compat); about 2 to 3 min of native-image (the compat build took 1m46s), peak RSS 12-16 GiB; the heavy lane starts it after 03:00 KST.
set -euo pipefail
. $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/graalmaster-vectorapi-ab-20261030/common.sh
need_done 02
MARCH=compatibility; LIBD=$B/lib-compat-off; REC=$B/record/compat-off
mkdir -p "$LIBD" "$REC"
check_trees
docker image inspect "$IMAGE" > /dev/null
{ echo "image $IMAGE $(docker image inspect --format '{{.Id}}' "$IMAGE")"; date -Is; } > "$REC/03-image-id.txt"
rm -f "$B/03-compat-off.done" "$LIBD/libarcadedb.so" "$LIBD/build.done" "$LIBD/build.log" "$LIBD/sha256.txt" "$LIBD/libjvector-x86_64.so"
rm -rf "$BWT/native/target"      # our own worktree, not $NWT
# ---- the original build-image.sh must carry the flag exactly once (so the unpatched run is the shipped recipe) and derive WT from its own location
src=$BWT/native/scripts/build-image.sh
[ "$(grep -c '^export NATIVE_IMAGE_OPTIONS=' "$src")" = 1 ] || { echo "build-image.sh: not exactly one export NATIVE_IMAGE_OPTIONS line" >&2; exit 1; }
[ "$(grep '^export NATIVE_IMAGE_OPTIONS=' "$src" | grep -c -- ' -H:-VectorAPISupport')" = 1 ] || { echo "build-image.sh: the flag is not on the export line exactly once" >&2; exit 1; }
[ "$(grep -c '^WT=\$(cd "\$(dirname "\$0")/../.." && pwd)$' "$src")" = 1 ] || { echo "build-image.sh: WT line changed" >&2; exit 1; }
grep '^export NATIVE_IMAGE_OPTIONS=' "$src" | tee "$REC/native-image-options-line.txt"
# ---- the build
trap give_back EXIT
cpus="${HEAVY_CPUS:-8-15}"
gb="${CONTAINER_GB:-18}"
docker run --rm --cpuset-cpus "$cpus" -m "${gb}g" --memory-swap "${gb}g" \
  -v "$BWT:/work" -v "$G:/graalvm:ro" -v "$LIBD:/out" -v "$B/m2:/root/.m2" \
  -e GRAALVM_HOME_P5=/graalvm -e ARCADEDB_ENGINE_VERSION="$ENGINE_VER" -e MARCH="$MARCH" -e XMX="${XMX:-14g}" -e NI_EXTRA="${NI_EXTRA:-}" \
  "$IMAGE" bash -euo pipefail -c '
    ldd --version | sed -n 1p
    uname -m
    if ! rpm -q zlib-devel unzip which >/dev/null; then dnf install -y --disablerepo="epel*" --setopt=install_weak_deps=False zlib-devel unzip which >/dev/null; fi
    cd /work
    bash /work/native/scripts/build-image.sh /out
  ' || { grep -a -n -m8 -E 'GraalError|failed guarantee|SharedArena|Vector API|Error:' "$LIBD/build.log" >&2 || true; tail -n 80 "$LIBD/build.log" >&2 || true; exit 1; }
give_back
trap - EXIT
cat "$LIBD/build.done"
cat "$LIBD/sha256.txt"
# ---- the signals in the build output (hard gates)
L=$LIBD/build.log
{
  echo "== options picked up:"; grep -a 'Picked up NATIVE_IMAGE_OPTIONS' "$L"
  echo "== count of -H:-VectorAPISupport in build.log (must be >= 1): $(grep -a -c -- '-H:-VectorAPISupport' "$L" || true)"
  echo "== builder identity:"; grep -a -m6 -E 'GraalVM CE|native-image-builder|Java version|Vendor version' "$L" || true
} | tee "$REC/vectorapi-signal-03.txt"
grep -a 'Picked up NATIVE_IMAGE_OPTIONS' "$L" | grep -q -- '-H:-VectorAPISupport' || { echo "build.log does not show -H:-VectorAPISupport on the command line: the Vector API would be ON, this is not H1" >&2; exit 1; }
grep -a 'Picked up NATIVE_IMAGE_OPTIONS' "$L" | grep -q -- '-march=compatibility' || { echo "build.log does not show -march=compatibility" >&2; exit 1; }
grep -a -q 'vendor version: GraalVM CE 25.6.0-dev' "$L" || { echo "build.log does not name GraalVM CE 25.6.0-dev (master) as the builder" >&2; exit 1; }
for so in "$LIBD"/*.so; do
  top="$(objdump -T "$so" | grep -Eo 'GLIBC_[0-9]+\.[0-9]+(\.[0-9]+)?' | sort -uV | tail -n 1)"
  echo "$(basename "$so"): highest $top"
  [ "$(printf '%s\nGLIBC_2.28\n' "$top" | sort -V | tail -n 1)" = "GLIBC_2.28" ] || { echo "$so needs $top, above the manylinux_2_28 floor" >&2; exit 1; }
done
grep -a -o 'buildNumber = [0-9a-fA-F]*' "$LIBD/libarcadedb.so" | sort -u | tee "$REC/03-buildnumber.txt"
grep -qx "buildNumber = $WANT_ENGINE" "$REC/03-buildnumber.txt" || { echo "libarcadedb.so does not carry engine $WANT_ENGINE" >&2; exit 1; }
cmp -s "$LIBD/libarcadedb.so" "$OLD_LIB" && { echo "H1 is byte-identical to the shipped H0 image: the toolchain changed nothing" >&2; exit 1; }
cmp -s "$LIBD/libarcadedb.so" "$B/lib-compat/libarcadedb.so" && { echo "H1 is byte-identical to the Vector-API-on master image (P1): the flag changed nothing" >&2; exit 1; }
(cd "$LIBD" && sha256sum libarcadedb.so libjvector-x86_64.so) | tee "$REC/image.sha256"
cmp "$LIBD/libjvector-x86_64.so" "$N/lib/libjvector-x86_64.so"     # the Highway library comes from the jvector jar: identical
ls -l "$LIBD/libarcadedb.so" "$OLD_LIB" | awk '{print $5, $9}'
echo "native image done (Vector API support OFF, master toolchain, compat): H1 of vectorapi-native-ab-laptop-20261031" | tee "$B/03-compat-off.done"
