#!/usr/bin/env bash
# 02-arm.sh ARM (B | C | D | Z): the native image of arcadedb-python 4d012f3114 + engine e353330c5c (the images of the native-opt-ab-laptop-20261025 study, re-pin 2026-10-30)
# = native-e353330c5c/02-native-image.sh (same container, same private-m2 content, XMX 12g, NI_EXTRA empty) with ONLY -Dnative.opt and -march changed (arm_flags below).
# Arm A is NOT built here: it is native-e353330c5c/lib (-O2 compatibility, the image inside the verified wheel; prep.sh of the study copies it).
# Differences from 02-native-image.sh, on purpose: an own detached worktree and an own copy of the private m2 (nothing of native-e353330c5c is touched); a copy of build-image.sh whose
# `-Dnative.opt=-O2` is parameterised (the original hard-codes it; the copy is made by sed with an asserted anchor count); output in the study's img/<ARM>.
# Queue: MEASURE 1, NEED_GB 14, JOB_MEM_GB 16, HEAVY_CPUS 8-15 (the values of native-e353330c5c-image). Needs 15 GB free, one build about 5-6 min (image generation 2.3 min -O2, 3.3 min -O3).
# Output: $IMG/<ARM>/{libarcadedb.so,libjvector-x86_64.so,build.log,build.done,sha256.txt,info.txt}; NOOP when the build log's `optimization level:` differs from the request (README rule N).
set -euo pipefail
ARM=${1:?usage: 02-arm.sh B|C|D|Z}
arm_flags() { case $1 in Z) echo "-O2 compatibility";; B) echo "-O3 compatibility";; C) echo "-O2 x86-64-v3";; D) echo "-O3 x86-64-v3";; *) echo "bad arm $1" >&2; return 1;; esac; }   # "<native.opt> <march>"
read -r NOPT MARCH <<< "$(arm_flags "$ARM")"
. $REPOS/humemai/arcadedb-embedded-python/.notes/bench/repros/native-opt-ab-laptop-20261025/build/native-e353330c5c/common.sh        # B (= native-e353330c5c dir), NWT, G, WANT_ENGINE, WANT_PY, ENGINE_VER, IMAGE
O=$BUILD_SCRATCH/native-opt-e353330c5c; OW=$BUILD_SCRATCH/wt-native-opt-e353330c5c; OM2=$O/m2
IMG=$BUILD_SCRATCH/native-opt-ab-e353330c5c/img; OUT=$IMG/$ARM
[ -f "$B/04.done" ] || { echo "native-e353330c5c is not verified (no 04.done): stop" >&2; exit 1; }
mkdir -p "$OUT" "$O/logs"
rm -f "$OUT"/libarcadedb.so "$OUT"/libjvector-x86_64.so "$OUT"/build.log "$OUT"/build.done "$OUT"/sha256.txt "$OUT"/NOOP "$OUT"/info.txt
if [ ! -d "$OW/native" ]; then git -C "$NWT" worktree add --detach "$OW" "$WANT_PY"; fi
[ "$(git -C "$OW" rev-parse HEAD | cut -c1-10)" = "$WANT_PY" ] || { echo "worktree $OW is not at $WANT_PY" >&2; exit 1; }
[ -z "$(git -C "$OW" status --porcelain --untracked-files=no)" ] || { echo "worktree $OW has tracked changes" >&2; exit 1; }
if [ ! -d "$OM2/repository" ]; then mkdir -p "$OM2" && cp -a "$B/m2/repository" "$OM2/" && cp -a "$B/m2"/. "$OM2"/ ; fi
EJ=$OM2/repository/com/arcadedb/arcadedb-engine/$ENGINE_VER/arcadedb-engine-$ENGINE_VER.jar
[ "$(unzip -p "$EJ" com/arcadedb/arcadedb.properties | sed -n 's/^buildNumber *= *//p' | tr -d ' \r')" = "$WANT_ENGINE" ] || { echo "buildNumber of $EJ is not $WANT_ENGINE" >&2; exit 1; }
# the parameterised copy of build-image.sh (untracked file in the own worktree)
SRC=$OW/native/scripts/build-image.sh; DST=$OW/native/scripts/build-image-arm.sh
[ "$(grep -c -F -e '-Dnative.opt=-O2' "$SRC")" = 1 ] || { echo "anchor '-Dnative.opt=-O2' is not exactly once in $SRC" >&2; exit 1; }
sed 's/-Dnative\.opt=-O2/-Dnative.opt=${NOPT:--O2}/' "$SRC" > "$DST"
[ "$(grep -c -F -e '-Dnative.opt=${NOPT:--O2}' "$DST")" = 1 ] && bash -n "$DST" || { echo "patched copy failed its check" >&2; exit 1; }
docker image inspect "$IMAGE" > /dev/null
give_back2() { docker run --rm -v "$O:$O" -v "$OW:$OW" -v "$IMG:$IMG" "$IMAGE" chown -R "$(id -u):$(id -g)" "$OM2" "$OW/native/target" "$IMG" 2> /dev/null || true; }
rm -rf "$OW/native/target"; trap give_back2 EXIT
docker run --rm --cpuset-cpus "${HEAVY_CPUS:-8-15}" -m 16g --memory-swap 16g \
  -v "$OW:/work" -v "$G:/graalvm:ro" -v "$OUT:/out" -v "$OM2:/root/.m2" \
  -e GRAALVM_HOME_P5=/graalvm -e ARCADEDB_ENGINE_VERSION="$ENGINE_VER" -e MARCH="$MARCH" -e NOPT="$NOPT" -e XMX=12g -e NI_EXTRA="" \
  "$IMAGE" bash -euo pipefail -c '
    if ! rpm -q zlib-devel unzip which >/dev/null; then dnf install -y --disablerepo="epel*" --setopt=install_weak_deps=False zlib-devel unzip which >/dev/null; fi
    cd /work && bash native/scripts/build-image-arm.sh /out
  ' || { tail -n 60 "$OUT/build.log" || true; exit 1; }
give_back2; trap - EXIT
cat "$OUT/build.done"
# checks: engine inside the image, glibc floor, the log's optimization level and target machine (README rule N)
grep -a -o 'buildNumber = [0-9a-fA-F]*' "$OUT/libarcadedb.so" | sort -u > "$O/logs/02-$ARM-buildnumber.txt"
[ "$(cat "$O/logs/02-$ARM-buildnumber.txt")" = "buildNumber = $WANT_ENGINE" ] || { echo "arm $ARM: libarcadedb.so does not carry exactly engine $WANT_ENGINE" >&2; exit 1; }
[ "$(sed -n 's/^\([0-9a-f]*\)  .*libjvector.*/\1/p' "$OUT/sha256.txt")" = "323494d562c7a7b24d242ccf69e80c1c1dcf41772b8f9572356604ef7a227e33" ] || { echo "arm $ARM: libjvector differs from the shipped one: stop" >&2; exit 1; }
for so in "$OUT"/*.so; do top=$(objdump -T "$so" | grep -Eo 'GLIBC_[0-9]+\.[0-9]+(\.[0-9]+)?' | sort -uV | tail -n 1); [ "$(printf '%s\nGLIBC_2.28\n' "$top" | sort -V | tail -n 1)" = "GLIBC_2.28" ] || { echo "$so needs $top" >&2; exit 1; }; done
lvl=$(sed -n 's/.*optimization level: \([0-9a-z]*\), target machine: \(.*\)$/\1 \2/p' "$OUT/build.log" | head -1); level=${lvl%% *}; machine=${lvl#* }
[ "$machine" = "$MARCH" ] || { echo "arm $ARM: build log says target machine '$machine', wanted '$MARCH': stop" >&2; exit 1; }
bs=$(sed -n "s/.*Finished generating 'libarcadedb' in \(.*\)\.$/\1/p" "$OUT/build.log" | head -1)
{ echo "arm=$ARM"; echo "flags=$NOPT -march=$MARCH"; echo "image_generation=$bs"; echo "size_bytes=$(stat -c %s "$OUT/libarcadedb.so")"; echo "sha256=$(sha256sum "$OUT/libarcadedb.so" | cut -d' ' -f1)"
  echo "opt_level=$level"; echo "target_machine=$machine"; echo "native_image_options=$(grep -a -m1 'Picked up NATIVE_IMAGE_OPTIONS' "$OUT/build.log")"; echo "resources=$(grep -a -m1 -E 'of memory' "$OUT/build.log")"; } > "$OUT/info.txt"
if [ "$level" != "${NOPT#-O}" ]; then echo "$level" > "$OUT/NOOP"; echo "arm $ARM: asked $NOPT, the build log says optimization level $level: NOOP marker written (README rule N)"; fi
echo "arm $ARM done: level $level, machine $machine, image generation $bs, size $(stat -c %s "$OUT/libarcadedb.so")" | tee "$OUT/arm.done"
