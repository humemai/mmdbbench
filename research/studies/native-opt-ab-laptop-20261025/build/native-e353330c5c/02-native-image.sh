#!/usr/bin/env bash
# Step 2: the native image exactly as the Linux step of .github/workflows/test-native.yml ("Build the native image in manylinux_2_28"):
# same container image, MARCH=compatibility, XMX=12g, NI_EXTRA empty, /graalvm ro, /out, /root/.m2 = the private m2 of step 1, build-image.sh /out.
# Differences from CI, on purpose: ARCADEDB_ENGINE_VERSION=26.11.1-SNAPSHOT (the engine of step 1, not a Central release); --cpuset-cpus/-m limits
# (the laptop's heavy lane); chown through a throwaway container instead of sudo. Online (plugins and third-party jars come from Central).
# Queue: MEASURE 0, NEED_GB 14, JOB_MEM_GB 16, HEAVY_CPUS 8-15. Output: $B/lib/{libarcadedb.so,libjvector-x86_64.so,build.log,build.done,sha256.txt}
set -euo pipefail
. $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/native-opt-ab-laptop-20261025/build/native-e353330c5c/common.sh
check_trees
docker image inspect "$IMAGE" > /dev/null
{ echo "image $IMAGE $(docker image inspect --format '{{.Id}}' "$IMAGE")"; date -Is; } > "$B/logs/02-image-id.txt"
rm -f "$B/lib/libarcadedb.so" "$B/lib/build.done" "$B/lib/build.log" "$B/lib/sha256.txt" "$B/lib/libjvector-x86_64.so" "$B/lib/check-runtime.cp"
rm -rf "$NWT/native/target"
mkdir -p "$B/lib"
trap give_back EXIT
cpus="${HEAVY_CPUS:-8-15}"
docker run --rm --cpuset-cpus "$cpus" -m 16g --memory-swap 16g \
  -v "$NWT:/work" -v "$G:/graalvm:ro" -v "$B/lib:/out" -v "$B/m2:/root/.m2" \
  -e GRAALVM_HOME_P5=/graalvm -e ARCADEDB_ENGINE_VERSION="$ENGINE_VER" -e MARCH=compatibility -e XMX=12g -e NI_EXTRA="" \
  "$IMAGE" bash -euo pipefail -c '
    ldd --version | sed -n 1p
    uname -m
    if ! rpm -q zlib-devel unzip which >/dev/null; then dnf install -y --disablerepo="epel*" --setopt=install_weak_deps=False zlib-devel unzip which >/dev/null; fi
    cd /work
    bash native/scripts/build-image.sh /out
  ' || { tail -n 80 "$B/lib/build.log" || true; exit 1; }
give_back
trap - EXIT
cat "$B/lib/build.done"
cat "$B/lib/sha256.txt"
# the workflow's "Glibc floor of the libraries" gate
for so in "$B"/lib/*.so; do
  top="$(objdump -T "$so" | grep -Eo 'GLIBC_[0-9]+\.[0-9]+(\.[0-9]+)?' | sort -uV | tail -n 1)"
  echo "$(basename "$so"): highest $top"
  [ "$(printf '%s\nGLIBC_2.28\n' "$top" | sort -V | tail -n 1)" = "GLIBC_2.28" ] || { echo "$so needs $top, above the manylinux_2_28 floor" >&2; exit 1; }
done
# the engine inside the image must be the one of step 1 (the resource com/arcadedb/arcadedb.properties is linked into the image)
grep -a -o 'buildNumber = [0-9a-fA-F]*' "$B/lib/libarcadedb.so" | sort -u | tee "$B/logs/02-buildnumber.txt"
grep -qx "buildNumber = $WANT_ENGINE" "$B/logs/02-buildnumber.txt" || { echo "libarcadedb.so does not carry engine $WANT_ENGINE" >&2; exit 1; }
echo "native image done" | tee "$B/02.done"
