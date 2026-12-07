#!/usr/bin/env bash
# 02-oracle-image.sh ARM (I | O | P | G | Q | R): a native image of arcadedb-python 4d012f3114 + engine e353330c5c built with ORACLE GraalVM 25.0.4+7.1 (GFTC; internal evaluation only: the output stays in $IMG, never in a wheel or a published artifact),
#   or (arm R only) with the GraalVM CE 25.4.4.1.1 toolchain of the reference image.
#   I  instrumented:  --pgo-instrument, NO -O flag, Serial GC  (NOT an arm: only train.sh runs it, to write the PGO profile). 2026-11-01 20:26: Oracle 25.0.4 refuses
#      '-O3' with --pgo-instrument ('Native Image needs to control the optimization level for instrumented builds'), so for I the pom's ${native.opt} buildArg
#      carries a duplicate --no-fallback (harmless) instead of a level, and the build-log check accepts the level native-image chose
#   O  -O3, Serial GC, no PGO                                    (arm O)
#   P  -O3 --pgo=$PGO/warm.iprof,$PGO/ingest.iprof, Serial GC    (arm P; needs $PGO/train.done from train.sh)
#   Q  -O3, Serial GC, no PGO, JAVA VECTOR API ON (-H:+VectorAPISupport, the -H:-VectorAPISupport of build-image.sh removed from the sed copy; provider panama at run time); exploratory arm of OUT=vec only; like G it is dropped by img/Q/SKIP when native-image stops with an Error:
#   G  P + --gc=G1                                               (arm G; on a native-image "Error:" the build writes img/G/SKIP and exits 0: G is then dropped, README "G1")
#   R  CE -O3, Serial GC, no PGO, with the SAME run-time initialization of FfmKernels as every Oracle arm (README "Amendment 2026-11-01 23:5x"): the matched CE reference of OUT=vec. Toolchain = the CE of native-e353330c5c, container -m 16g, builder -Xmx12g (the recipe of native-opt's 02-arm.sh B).
# AMENDMENT 2026-11-01 (oracle/graal#14860): Oracle 25.0.4 fails analysis on a downcall MethodHandle created at build time, which is what the pom's `--initialize-at-build-time=...cnative.FastMode,...cnative.FfmKernels` does (FfmKernels.UNBOUND).
#   EVERY arm of this script (I O P G Q R) is therefore built from a copy of the pom, native/pom-rtinit.xml (common.sh rt_init_pom, anchor count asserted), in which FfmKernels is no longer in the build-time list and `--initialize-at-run-time=...FfmKernels`
#   is added; FastMode stays at build time (its value, -J-Dfastops.mode=1, is frozen into the image exactly as in the shipped CE wheel, so the run-time class keeps mode 1 and the isolate needs no extra -D argument). The build-image copy runs mvnw with `-f pom-rtinit.xml`.
# Recipe = native-opt's build/02-arm.sh (same manylinux_2_28 container, own detached worktree at 4d012f3114 + own copy of the private m2, a sed-parameterised copy of native/scripts/build-image.sh with an asserted anchor count),
# with ONLY the toolchain (-v $TC:/graalvm:ro), -Dnative.opt=-O3, the pom copy above and NI_EXTRA (the PGO / GC flags, appended to NATIVE_IMAGE_OPTIONS by build-image.sh) different from the CE reference image (-march=compatibility, XMX raised to 14g for the Oracle arms; R keeps 12g).
# Queue: Oracle arms MEASURE 1, NEED_GB 19, JOB_MEM_GB 20, HEAVY_CPUS 8-15; the container gets -m 20g (outside the systemd scope). Estimate: Maven 2-3 min + image generation 4-10 min; peak builder RSS about 15-19 GB (-O3 and PGO builds are heavier than the CE -O2 ones).
#   Arm R: NEED_GB 14, JOB_MEM_GB 16 (the CE image lines), container -m 16g, XMX 12g, about 6 min.
# Output: $IMG/<ARM>/{libarcadedb.so,libjvector-x86_64.so,build.log,build.done,sha256.txt,info.txt,version.txt,arm.done}.
set -euo pipefail
ARM=${1:?usage: 02-oracle-image.sh I|O|P|G|Q|R}
. "$(dirname "$0")/common.sh"
CE=$G                                                                 # the CE toolchain of native-e353330c5c (common.sh); only arm R uses it
TC=$OG; WANT_PROV="Oracle GraalVM 25.0.4"; CMEM=20g; CXMX=14g          # the toolchain: Oracle GraalVM, mounted read-only into the same container as the CE builds
NOPT=-O3
PGOLIST=$(for n in $TRAIN_NAMES; do printf "/pgo/%s.iprof," "$n"; done); PGOLIST=${PGOLIST%,}   # one profile per training workload (env.sh TRAIN_NAMES), merged by --pgo
PGOARGS="--pgo=$PGOLIST -H:+PGOPrintProfileQuality"
case $ARM in I) NOPT=--no-fallback; NI_EXTRA="--pgo-instrument"; WANT_GC="serial gc"; WANT_PGO=instrument;; O) NI_EXTRA=""; WANT_GC="serial gc"; WANT_PGO=off;;
  P) NI_EXTRA="$PGOARGS"; WANT_GC="serial gc"; WANT_PGO=user-provided;; G) NI_EXTRA="$PGOARGS --gc=G1"; WANT_GC="g1"; WANT_PGO=user-provided;; Q) NI_EXTRA="-H:+VectorAPISupport"; WANT_GC="serial gc"; WANT_PGO=off;;
  R) NI_EXTRA=""; WANT_GC="serial gc"; WANT_PGO=off; TC=$CE; WANT_PROV="GraalVM CE 25.4.4.1.1"; CMEM=16g; CXMX=12g;; *) echo "bad arm $ARM" >&2; exit 1;; esac
G=$TC
O=$BASE/build; OW=$HOME/build-scratch/wt-oracle-eval-e353330c5c; OM2=$O/m2; OUT=$IMG/$ARM
# 2026-11-02 (README amendment, teardown fix): the instrumented image I is built from its OWN worktree, whose glue gets one extra entry point
# (build/i_cancel_timer.py: arcadedb_n_cancel_global_timer) so the training teardown can write the profile; every arm keeps the shared, unpatched worktree.
[ "$ARM" = I ] && OW=$HOME/build-scratch/wt-oracle-eval-e353330c5c-I
[ -f "$B/04.done" ] || { echo "native-e353330c5c is not verified (no 04.done): stop" >&2; exit 1; }
if [ "$ARM" = R ]; then [ -x "$CE/bin/native-image" ] || { echo "$CE is not a GraalVM toolchain (no bin/native-image): stop" >&2; exit 1; }
else [ -x "$OG/bin/native-image" ] && grep -q 'IMPLEMENTOR="Oracle Corporation"' "$OG/release" && grep -q 'GRAALVM_VERSION="25.0.4"' "$OG/release" || { echo "$OG is not Oracle GraalVM 25.0.4: stop" >&2; exit 1; }; fi
case $ARM in P|G) [ -f "$PGO/train.done" ] && [ "$(awk '{print $2}' "$PGO/PROFILES.sha256" | sort | tr '\n' ' ')" = "$(for n in $TRAIN_NAMES; do echo "$n.iprof"; done | sort | tr '\n' ' ')" ] && [ "$(for n in $TRAIN_NAMES; do [ -s "$PGO/$n.iprof" ] && echo ok; done | wc -l)" = "$(echo $TRAIN_NAMES | wc -w)" ] || { echo "no PGO profile ($PGO/train.done): run train.sh first" >&2; exit 1; }
  ( cd "$PGO" && sha256sum -c --quiet PROFILES.sha256 ) || { echo "PGO profile does not match PROFILES.sha256: stop" >&2; exit 1; };; esac
mkdir -p "$OUT" "$O/logs" "$IMG"
rm -f "${OUT:?}"/libarcadedb.so "${OUT:?}"/libjvector-x86_64.so "${OUT:?}"/build.log "${OUT:?}"/build.done "${OUT:?}"/sha256.txt "${OUT:?}"/SKIP "${OUT:?}"/info.txt "${OUT:?}"/version.txt "${OUT:?}"/arm.done
if [ ! -d "$OW/native" ]; then git -C "$NWT" worktree add --detach "$OW" "$WANT_PY"; fi
[ "$(git -C "$OW" rev-parse HEAD | cut -c1-10)" = "$WANT_PY" ] || { echo "worktree $OW is not at $WANT_PY" >&2; exit 1; }
[ "$ARM" = I ] && [ -d "$OW/native" ] && git -C "$OW" checkout -- native/src/main/java/org/humemai/nativelib/NativeExtras.java   # undo the previous I patch, so the clean-tree check below holds
[ -z "$(git -C "$OW" status --porcelain --untracked-files=no)" ] || { echo "worktree $OW has tracked changes" >&2; exit 1; }
[ "$ARM" = I ] && { python3 -I "$(dirname "$0")/i_cancel_timer.py" "$OW" || { echo "I glue patch failed" >&2; exit 1; }; }
if [ ! -d "$OM2/repository" ]; then mkdir -p "$OM2" && cp -a "$B/m2/repository" "$OM2/" && cp -a "$B/m2"/. "$OM2"/; fi
EJ=$OM2/repository/com/arcadedb/arcadedb-engine/$ENGINE_VER/arcadedb-engine-$ENGINE_VER.jar
[ "$(unzip -p "$EJ" com/arcadedb/arcadedb.properties | sed -n 's/^buildNumber *= *//p' | tr -d ' \r')" = "$WANT_ENGINE" ] || { echo "buildNumber of $EJ is not $WANT_ENGINE" >&2; exit 1; }
SRC=$OW/native/scripts/build-image.sh; DST=$OW/native/scripts/build-image-arm.sh
[ "$(grep -c -F -e '-Dnative.opt=-O2' "$SRC")" = 1 ] || { echo "anchor '-Dnative.opt=-O2' is not exactly once in $SRC" >&2; exit 1; }
[ "$(grep -c -F -e ' -f pom.xml ' "$SRC")" = 2 ] || { echo "anchor ' -f pom.xml ' is not exactly twice in $SRC" >&2; exit 1; }
sed -e 's/-Dnative\.opt=-O2/-Dnative.opt=${NOPT:--O2}/' -e 's/ -f pom\.xml / -f pom-rtinit.xml /' "$SRC" > "$DST"
[ "$(grep -c -F -e '-Dnative.opt=${NOPT:--O2}' "$DST")" = 1 ] && [ "$(grep -c -F -e ' -f pom-rtinit.xml ' "$DST")" = 2 ] && [ "$(grep -c -F -e ' -f pom.xml ' "$DST")" = 0 ] && bash -n "$DST" || { echo "patched copy failed its check" >&2; exit 1; }
rt_init_pom "$OW"   # native/pom-rtinit.xml: FfmKernels initialized at RUN time (common.sh; asserts the anchor count and the diff, returns 1 on a mismatch)
if [ "$ARM" = Q ]; then   # Vector API ON: drop the shipped -H:-VectorAPISupport from this arm's copy (Oracle 25.0.4 defaults to -H:-VectorAPISupport, so NI_EXTRA sets +)
  # 2026-11-02: anchor on the NATIVE_IMAGE_OPTIONS export, not the bare flag (the header comment of build-image.sh names it too, so the old check could never pass)
  [ "$(grep -c -F -e '-J-Xmx$XMX -H:-VectorAPISupport -march' "$DST")" = 1 ] || { echo "anchor '-J-Xmx\$XMX -H:-VectorAPISupport -march' is not exactly once in $DST" >&2; exit 1; }
  sed -i 's/-J-Xmx\$XMX -H:-VectorAPISupport -march/-J-Xmx$XMX -march/' "$DST"; [ "$(grep -E '^export NATIVE_IMAGE_OPTIONS=' "$DST" | grep -c -F 'VectorAPISupport')" = 0 ] && bash -n "$DST" || { echo "Q patch failed its check" >&2; exit 1; }
fi
docker image inspect "$IMAGE" > /dev/null
give_back2() { docker run --rm -v "$O:$O" -v "$OW:$OW" -v "$IMG:$IMG" -v "$PGO:$PGO" "$IMAGE" chown -R "$(id -u):$(id -g)" "$OM2" "$OW/native/target" "$IMG" 2> /dev/null || true; }
rm -rf "$OW/native/target"; trap give_back2 EXIT
mkdir -p "$PGO"; T0=$(date +%s); rc=0
docker run --rm --cpuset-cpus "${HEAVY_CPUS:-8-15}" -m "$CMEM" --memory-swap "$CMEM" \
  -v "$OW:/work" -v "$TC:/graalvm:ro" -v "$OUT:/out" -v "$OM2:/root/.m2" -v "$PGO:/pgo:ro" \
  -e GRAALVM_HOME_P5=/graalvm -e ARCADEDB_ENGINE_VERSION="$ENGINE_VER" -e MARCH=compatibility -e NOPT="$NOPT" -e XMX="$CXMX" -e NI_EXTRA="$NI_EXTRA" \
  "$IMAGE" bash -euo pipefail -c '
    if ! rpm -q zlib-devel unzip which >/dev/null; then dnf install -y --disablerepo="epel*" --setopt=install_weak_deps=False zlib-devel unzip which >/dev/null; fi
    cd /work && bash native/scripts/build-image-arm.sh /out
  ' || rc=$?
WALL=$(( $(date +%s) - T0 )); give_back2; trap - EXIT
if [ "$rc" != 0 ]; then
  tail -n 60 "$OUT/build.log" 2>/dev/null || true
  if { [ "$ARM" = G ] || [ "$ARM" = Q ]; } && grep -a -q '^Error: ' "$OUT/build.log" 2>/dev/null; then { echo "$ARM build failed rc=$rc after ${WALL}s; native-image errors:"; grep -a '^Error: ' "$OUT/build.log" | head -5; } > "$OUT/SKIP"; echo "arm $ARM dropped: $(cat "$OUT/SKIP")"; exit 0; fi
  echo "arm $ARM: build failed rc=$rc" >&2; exit 1
fi
cat "$OUT/build.done"
# checks: engine inside the image, jvector, glibc floor, the log's level / machine / PGO / GC lines, the provider string inside the image
grep -a -o 'buildNumber = [0-9a-fA-F]*' "$OUT/libarcadedb.so" | sort -u > "$O/logs/02-$ARM-buildnumber.txt"
[ "$(cat "$O/logs/02-$ARM-buildnumber.txt")" = "buildNumber = $WANT_ENGINE" ] || { echo "arm $ARM: libarcadedb.so does not carry exactly engine $WANT_ENGINE" >&2; exit 1; }
[ "$(sed -n 's/^\([0-9a-f]*\)  .*libjvector.*/\1/p' "$OUT/sha256.txt")" = "$REF_JV_SHA" ] || { echo "arm $ARM: libjvector differs from the reference one: stop" >&2; exit 1; }
for so in "$OUT"/*.so; do top=$(objdump -T "$so" | grep -Eo 'GLIBC_[0-9]+\.[0-9]+(\.[0-9]+)?' | sort -uV | tail -n 1); [ "$(printf '%s\nGLIBC_2.28\n' "$top" | sort -V | tail -n 1)" = "GLIBC_2.28" ] || { echo "$so needs $top" >&2; exit 1; }; done
gl=$(grep -a -m1 'optimization level:' "$OUT/build.log"); level=$(printf '%s' "$gl" | sed -n 's/.*optimization level: \([0-9a-z]*\),.*/\1/p'); machine=$(printf '%s' "$gl" | sed -n 's/.*target machine: \([^,]*\).*/\1/p'); pgo=$(printf '%s' "$gl" | sed -n 's/.*PGO: \([a-z-]*\).*/\1/p')
{ [ "$ARM" = I ] || [ "$level" = 3 ]; } && [ "$machine" = compatibility ] || { echo "arm $ARM: build log says '$gl' (wanted level 3, compatibility): stop" >&2; exit 1; }
pgofull=$(printf '%s' "$gl" | sed -n 's/.*PGO: \([^,]*\).*/\1/p')   # 2026-11-02: Oracle 25.0.4 writes e.g. "PGO: sampling+instrument" for --pgo-instrument; check the whole field
case "$WANT_PGO" in
  instrument) pgo_ok=$(printf '%s' "$pgofull" | { grep -c instrument || true; });;
  user-provided) pgo_ok=$(printf '%s' "$pgofull" | { grep -c user-provided || true; });;
  *) pgo_ok=$(printf '%s' "$pgofull" | { grep -c -E 'instrument|user-provided' || true; } | sed 's/^0$/ok/; s/^[1-9].*/0/; s/^ok$/1/');;   # 2026-11-02: grep -c exits 1 on a zero count, which under pipefail + set -e ended R (CE, no PGO field) silently
esac
[ -z "$pgofull" ] || [ "$pgo_ok" = 1 ] || { echo "arm $ARM: build log says PGO: $pgofull, wanted $WANT_PGO: stop" >&2; exit 1; }
gcl=$(grep -a -m1 -i 'Garbage collector:' "$OUT/build.log" || true)
[ -z "$gcl" ] || printf '%s' "$gcl" | grep -qi "$WANT_GC" || { echo "arm $ARM: build log says '$gcl', wanted $WANT_GC: stop" >&2; exit 1; }
strings -n 8 "$OUT/libarcadedb.so" | grep -m1 -E 'GraalVM [^(]*\([^)]*gc[^)]*\)' > "$OUT/version.txt" || true
grep -q -F "$WANT_PROV" "$OUT/version.txt" && grep -qi "$WANT_GC" "$OUT/version.txt" || { echo "arm $ARM: version string '$(cat "$OUT/version.txt")' is not $WANT_PROV / $WANT_GC: stop" >&2; exit 1; }
# the run-time initialization really reached native-image (the plugin logs its full command line): FfmKernels at run time, FastMode alone at build time, FfmKernels in no build-time list
exe=$(grep -a -m1 'Executing: .*bin/native-image' "$OUT/build.log" || true)
{ printf '%s' "$exe" | grep -q -F -e "--initialize-at-run-time=$RT_FFM" && printf '%s' "$exe" | grep -q -F -e "--initialize-at-build-time=$RT_FAST " && ! printf '%s' "$exe" | grep -q -E -e "--initialize-at-build-time=[^ ]*FfmKernels"; } || { echo "arm $ARM: the native-image command line in build.log does not show FfmKernels at run time and FastMode alone at build time: stop" >&2; exit 1; }
bs=$(sed -n "s/.*Finished generating 'libarcadedb' in \(.*\)\.$/\1/p" "$OUT/build.log" | head -1)
bs_s=$(printf '%s' "$bs" | awk '{s=0; for(i=1;i<=NF;i++){v=$i; n=substr(v,1,length(v)-1); if(v~/h$/)s+=n*3600; else if(v~/m$/)s+=n*60; else if(v~/s$/)s+=n}; print s}')
opts=$(grep -a -m1 'Picked up NATIVE_IMAGE_OPTIONS' "$OUT/build.log")
case $ARM in P|G) printf '%s' "$opts" | grep -q -e "--pgo=$PGOLIST" || { echo "arm $ARM: NATIVE_IMAGE_OPTIONS echo has no --pgo: stop" >&2; exit 1; };;
  Q) { printf '%s' "$opts" | grep -q -e '-H:+VectorAPISupport' && ! printf '%s' "$opts" | grep -q -e '-H:-VectorAPISupport'; } || { echo "arm Q: NATIVE_IMAGE_OPTIONS echo does not show -H:+VectorAPISupport alone: stop" >&2; exit 1; };; esac
if [ "$ARM" = R ]; then PROVLINE="GraalVM CE 25.4.4.1.1"; else PROVLINE="Oracle GraalVM 25.0.4+7.1 (GFTC)"; fi
{ echo "arm=$ARM"; echo "provider=$PROVLINE"; echo "flags=$NOPT -march=compatibility $NI_EXTRA"; echo "gc=$WANT_GC"; echo "pgo=$WANT_PGO"; echo "image_generation=$bs"; echo "build_s=$bs_s"; echo "wall_s=$WALL"
  echo "size_bytes=$(stat -c %s "$OUT/libarcadedb.so")"; echo "sha256=$(sha256sum "$OUT/libarcadedb.so" | cut -d' ' -f1)"; echo "opt_level=$level"; echo "target_machine=$machine"
  echo "rtinit=$RT_FFM at run time; $RT_FAST at build time (pom-rtinit.xml sha256 $(sha256sum "$OW/native/pom-rtinit.xml" | cut -d' ' -f1))"
  [ "$ARM" = I ] && echo "glue=patched by build/i_cancel_timer.py (NativeExtras.java sha256 $(sha256sum "$OW/native/src/main/java/org/humemai/nativelib/NativeExtras.java" | cut -d' ' -f1))"
  echo "pgo_profiles_sha256=$( [ -s "$PGO/PROFILES.sha256" ] && sha256sum "$PGO/PROFILES.sha256" | cut -d' ' -f1 || true)"; echo "native_image_options=$opts"
  echo "peak_rss=$(grep -a -m1 -E 'Peak RSS' "$OUT/build.log" || true)"; echo "gc_line=$gcl"; echo "version=$(cat "$OUT/version.txt")"; } > "$OUT/info.txt"
echo "arm $ARM done: level $level, machine $machine, image generation $bs, wall ${WALL}s, size $(stat -c %s "$OUT/libarcadedb.so"), $(cat "$OUT/version.txt")" | tee "$OUT/arm.done"
