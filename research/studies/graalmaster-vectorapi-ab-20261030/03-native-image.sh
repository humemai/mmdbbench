#!/usr/bin/env bash
# Step 3: the native image, exactly as $N/02-native-image.sh (same container image, MARCH=compatibility, NI_EXTRA empty, same engine jars, build-image.sh of the
# commit 4d012f3114) with two deliberate differences: (1) /graalvm is the GraalVM CE of step 2 (oracle/graal master at the #14786 merge), (2) -H:-VectorAPISupport is
# LEFT OFF the command line, so the builder's default (VectorAPISupport = true, SubstrateOptions.java) applies and the engine's --add-modules=jdk.incubator.vector counts.
# build-image.sh hardcodes the flag on its `export NATIVE_IMAGE_OPTIONS=` line; the checkout is never edited: a COPY is written to $B/patched/ (the flag removed from
# that one line, WT pinned to /work because the original derives WT from its own location), asserted line by line, and mounted at /patched.
# Also differs on purpose: XMX=14g and container 18 GB (builder heap only; the reference peaked at 11.98 GiB RSS with 12g and Vector API analysis adds work). Override: XMX=, CONTAINER_GB=.
# Estimates (reference image: 2m25s native-image, 02:32 mvn, peak RSS 11.98 GiB, CPU load 6.6 on 8 cores): 4-10 min with this builder (no libgraal), peak RSS 12-16 GiB.
# Queue: MEASURE 0, NEED_GB 18, JOB_MEM_GB 19, HEAVY_CPUS 8-15.
# Run once per variant: VARIANT=compat (MARCH=compatibility) or VARIANT=v3 (MARCH=x86-64-v3); both with Vector API support on. Output: $B/lib-<VARIANT>/{libarcadedb.so,libjvector-x86_64.so,build.log,build.done,sha256.txt} and record/<VARIANT>/{image.sha256,vectorapi-signal-03.txt}
set -euo pipefail
. $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/graalmaster-vectorapi-ab-20261030/common.sh
need_done 02; variant_init
check_trees
docker image inspect "$IMAGE" > /dev/null
{ echo "image $IMAGE $(docker image inspect --format '{{.Id}}' "$IMAGE")"; date -Is; } > "$REC/03-image-id.txt"
rm -f "$B/03-$VARIANT.done" "$LIBD/libarcadedb.so" "$LIBD/build.done" "$LIBD/build.log" "$LIBD/sha256.txt" "$LIBD/libjvector-x86_64.so"
rm -rf "$BWT/native/target"      # our own worktree, not $NWT
mkdir -p "$LIBD" "$B/patched"
# ---- the patched COPY of build-image.sh
src=$BWT/native/scripts/build-image.sh
dst=$B/patched/build-image.sh
[ "$(grep -c '^export NATIVE_IMAGE_OPTIONS=' "$src")" = 1 ] || { echo "build-image.sh: not exactly one export NATIVE_IMAGE_OPTIONS line" >&2; exit 1; }
[ "$(grep '^export NATIVE_IMAGE_OPTIONS=' "$src" | grep -c -- ' -H:-VectorAPISupport')" = 1 ] || { echo "build-image.sh: the flag is not on the export line exactly once" >&2; exit 1; }
[ "$(grep -c '^WT=\$(cd "\$(dirname "\$0")/../.." && pwd)$' "$src")" = 1 ] || { echo "build-image.sh: WT line changed" >&2; exit 1; }
sed -e '/^export NATIVE_IMAGE_OPTIONS=/ s/ -H:-VectorAPISupport//' -e 's|^WT=\$(cd "\$(dirname "\$0")/../.." \&\& pwd)$|WT=/work|' "$src" > "$dst.new"
bash -n "$dst.new"
[ "$(grep -v '^[[:space:]]*#' "$dst.new" | grep -c 'VectorAPISupport')" = 0 ] || { echo "patched copy still has VectorAPISupport outside comments" >&2; exit 1; }
[ "$(grep -c '^WT=/work$' "$dst.new")" = 1 ]
grep '^export NATIVE_IMAGE_OPTIONS=' "$dst.new" | tee "$REC/native-image-options-line.txt"
diff "$src" "$dst.new" > "$REC/build-image.sh.diff" || true     # diff exits 1 when the files differ: expected
[ "$(grep -c '^[<>]' "$REC/build-image.sh.diff")" = 4 ] || { echo "unexpected diff size between build-image.sh and the patched copy" >&2; cat "$REC/build-image.sh.diff" >&2; exit 1; }
mv "$dst.new" "$dst"
# ---- the build
trap give_back EXIT
cpus="${HEAVY_CPUS:-8-15}"
gb="${CONTAINER_GB:-18}"
docker run --rm --cpuset-cpus "$cpus" -m "${gb}g" --memory-swap "${gb}g" \
  -v "$BWT:/work" -v "$G:/graalvm:ro" -v "$LIBD:/out" -v "$B/m2:/root/.m2" -v "$B/patched:/patched:ro" \
  -e GRAALVM_HOME_P5=/graalvm -e ARCADEDB_ENGINE_VERSION="$ENGINE_VER" -e MARCH="$MARCH" -e XMX="${XMX:-14g}" -e NI_EXTRA="${NI_EXTRA:-}" \
  "$IMAGE" bash -euo pipefail -c '
    ldd --version | sed -n 1p
    uname -m
    if ! rpm -q zlib-devel unzip which >/dev/null; then dnf install -y --disablerepo="epel*" --setopt=install_weak_deps=False zlib-devel unzip which >/dev/null; fi
    cd /work
    bash /patched/build-image.sh /out
  ' || { grep -a -n -m8 -E 'GraalError|failed guarantee|SharedArena|Vector API|Error:' "$LIBD/build.log" >&2 || true; tail -n 80 "$LIBD/build.log" >&2 || true; exit 1; }
give_back
trap - EXIT
cat "$LIBD/build.done"
cat "$LIBD/sha256.txt"
# ---- the Vector API signal in the build output (hard gates)
L=$LIBD/build.log
{
  echo "== options picked up:"; grep -a 'Picked up NATIVE_IMAGE_OPTIONS' "$L"
  echo "== count of -H:-VectorAPISupport in build.log (must be 0): $(grep -a -c -- '-H:-VectorAPISupport' "$L" || true)"
  echo "== count of VectorAPISupport mentions in build.log: $(grep -a -c 'VectorAPISupport' "$L" || true)"
  echo "== builder identity:"; grep -a -m6 -E 'GraalVM CE|native-image-builder|Java version|Vendor version' "$L" || true
  echo "== -H options listed with an origin:"; grep -a -E "^ - '-H:" "$L" | sed -n 1,40p || true
} | tee "$REC/vectorapi-signal-03.txt"
[ "$(grep -a 'Picked up NATIVE_IMAGE_OPTIONS' "$L" | grep -c 'VectorAPISupport')" = 0 ] || { echo "build.log shows VectorAPISupport on the command line" >&2; exit 1; }
[ "$(grep -a -c -- '-H:-VectorAPISupport' "$L" || true)" = 0 ] || { echo "build.log mentions -H:-VectorAPISupport: the flag was not removed" >&2; exit 1; }
grep -a -q -- '--add-modules=jdk.incubator.vector' "$L" || { echo "build.log does not show --add-modules=jdk.incubator.vector: Vector API module absent, the option would have no effect" >&2; exit 1; }
grep -a -q 'GraalVM CE' "$L" || { echo "build.log does not name GraalVM CE as the builder" >&2; exit 1; }
# the workflow's "Glibc floor of the libraries" gate
for so in "$LIBD"/*.so; do
  top="$(objdump -T "$so" | grep -Eo 'GLIBC_[0-9]+\.[0-9]+(\.[0-9]+)?' | sort -uV | tail -n 1)"
  echo "$(basename "$so"): highest $top"
  [ "$(printf '%s\nGLIBC_2.28\n' "$top" | sort -V | tail -n 1)" = "GLIBC_2.28" ] || { echo "$so needs $top, above the manylinux_2_28 floor" >&2; exit 1; }
done
grep -a -o 'buildNumber = [0-9a-fA-F]*' "$LIBD/libarcadedb.so" | sort -u | tee "$REC/03-buildnumber.txt"
grep -qx "buildNumber = $WANT_ENGINE" "$REC/03-buildnumber.txt" || { echo "libarcadedb.so does not carry engine $WANT_ENGINE" >&2; exit 1; }
cmp -s "$LIBD/libarcadedb.so" "$OLD_LIB" && { echo "new libarcadedb.so is byte-identical to the reference image: the toolchain did not change anything" >&2; exit 1; }
(cd "$LIBD" && sha256sum libarcadedb.so libjvector-x86_64.so) | tee "$REC/image.sha256"
cmp "$LIBD/libjvector-x86_64.so" "$N/lib/libjvector-x86_64.so"     # the Highway library comes from the jvector jar: identical
ls -l "$LIBD/libarcadedb.so" "$OLD_LIB" | awk '{print $5, $9}'
echo "native image done (Vector API support on)" | tee "$B/03-$VARIANT.done"
