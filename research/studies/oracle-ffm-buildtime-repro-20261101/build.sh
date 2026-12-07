#!/usr/bin/env bash
# build.sh TOOLCHAIN VARIANT   (TOOLCHAIN = oracle|ce)
# Builds one repro variant with the host toolchain's own javac and native-image, no container, and writes
#   $OUT/build.log and $OUT/result.txt with the line
#   RESULT <toolchain> <variant> ok|fail <first Error line>
# Variants (mode = -J-Dfastops.mode, kind = shared|exe):
#   unbound-shared      mode 1  unbound critical handle, @CEntryPoint, --shared        (the failing pattern)
#   unbound-exe         mode 1  same Kernels class, main(), plain executable
#   nocritical-shared   mode 3  unbound handle without Linker.Option.critical
#   buildbound-shared   mode 4  handle bound to the symbol at build time
#   runtimebound-shared mode 2  handle bound at run time (jextract style; the control the bindings use as mode 2)
#   mode0-shared        mode 0  no handle at all (control: static final is null)
#   shim-shared         mode 1  the real FfmKernels/FastMode source from the bindings, tiny @CEntryPoint, --shared
set -uo pipefail

TC="${1:-}"
VARIANT="${2:-}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT=$BUILD_SCRATCH/oracle-ffm-repro-20261101
SDK="${SDK_M2:-$BUILD_SCRATCH/native-e353330c5c/m2/repository/org/graalvm/sdk}"
SDKV=25.4.4.1.1

case "$TC" in
  oracle) JH=$BUILD_SCRATCH/oracle-graalvm-25/jdk/graalvm-jdk-25.0.4+7.1 ;;
  ce) JH=$BUILD_SCRATCH/graalvm-dl-25.4.4.1.1/graalvm-community-25.4.4.1.1+1.1 ;;
  oracle-25i5) JH=$BUILD_SCRATCH/oracle-graalvm-25i/jdk/graalvm-25.5.5-dev+1.1 ;;   # Oracle GraalVM 25i5 EA 25.0.4.1.1-ea.05 (2026-11-09, for oracle/graal#14860)
  oracle-25i6) JH=$BUILD_SCRATCH/oracle-graalvm-25i/jdk/graalvm-25.6.0-dev+1.1 ;;   # Oracle GraalVM 25i6 EA 25.0.4.1.1-ea.02
  *) echo "usage: build.sh oracle|ce|oracle-25i5|oracle-25i6 VARIANT" >&2; exit 2 ;;
esac

SRC=repro
INIT=repro.FastMode,repro.Kernels
case "$VARIANT" in
  unbound-shared) MODE=1; KIND=shared ;;
  unbound-exe) MODE=1; KIND=exe ;;
  nocritical-shared) MODE=3; KIND=shared ;;
  buildbound-shared) MODE=4; KIND=shared ;;
  runtimebound-shared) MODE=2; KIND=shared ;;
  mode0-shared) MODE=0; KIND=shared ;;
  shim-shared) MODE=1; KIND=shared; SRC=shim
    INIT=io.github.jbellis.jvector.vector.cnative.FastMode,io.github.jbellis.jvector.vector.cnative.FfmKernels ;;
  *) echo "unknown variant: $VARIANT" >&2; exit 2 ;;
esac

OUT="$ROOT/$TC-$VARIANT"
case "$OUT" in
  "$ROOT"/oracle-* | "$ROOT"/ce-*) ;;
  *) echo "refusing odd OUT: $OUT" >&2; exit 2 ;;
esac
rm -rf "$OUT" && mkdir -p "$OUT/classes" "$OUT/tmp" "$OUT/img" || exit 2
LOG="$OUT/build.log"
export TMPDIR="$OUT/tmp"

{
  echo "== toolchain $TC ($JH) variant $VARIANT src=$SRC mode=$MODE kind=$KIND"
  echo "== date $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  "$JH/bin/native-image" --version 2>&1 | head -3
} >"$LOG" 2>&1

finish() { # ok|fail "first error line"
  local line="RESULT $TC $VARIANT $1 $2"
  echo "$line" >>"$LOG"
  echo "$line" >"$OUT/result.txt"
  echo "$line"
  [ "$1" = ok ]
  exit $?
}

# javac sources: the executable gets no @CEntryPoint class, the library gets no main class
mapfile -t FILES < <(find "$HERE/$SRC" -name '*.java' ! -name "$([ "$KIND" = exe ] && echo ReproLib.java || echo ReproMain.java)" | sort)
[ "${#FILES[@]}" -gt 0 ] || finish fail "no sources found under $HERE/$SRC"

SDKCP="$SDK/nativeimage/$SDKV/nativeimage-$SDKV.jar:$SDK/word/$SDKV/word-$SDKV.jar:$SDK/collections/$SDKV/collections-$SDKV.jar"
"$JH/bin/javac" -d "$OUT/classes" -cp "$SDKCP" "${FILES[@]}" >>"$LOG" 2>&1 || finish fail "javac failed (see log)"
"$JH/bin/jar" cf "$OUT/app.jar" -C "$OUT/classes" . >>"$LOG" 2>&1 || finish fail "jar failed"

# -O3, -march=compatibility, --enable-native-access and -H:+ReportExceptionStackTraces match the bindings' native build
ARGS=(--no-fallback -O3 -march=compatibility -H:+ReportExceptionStackTraces -H:-BuildOutputColorful
  --enable-native-access=ALL-UNNAMED
  "--initialize-at-build-time=$INIT"
  "-J-Dfastops.mode=$MODE" -J-Xmx5g "-J-Djava.io.tmpdir=$OUT/tmp" --parallelism=2
  -cp "$OUT/app.jar")
if [ "$KIND" = shared ]; then
  ARGS+=(--shared -o "$OUT/img/libreprolib")
else
  ARGS+=(-o "$OUT/img/repro-exe" repro.ReproMain)
fi

echo "== native-image ${ARGS[*]}" >>"$LOG"
"$JH/bin/native-image" "${ARGS[@]}" >>"$LOG" 2>&1
RC=$?
echo "== native-image rc=$RC" >>"$LOG"

# signature of the bindings failure: NPE in ValueSupplier.eagerValue from SVMHostedValueProvider.readFieldValue
if grep -q 'SVMHostedValueProvider.readFieldValue' "$LOG"; then
  echo "== SIGNATURE same-as-bindings: NPE under SVMHostedValueProvider.readFieldValue" >>"$LOG"
fi

if [ "$RC" -ne 0 ]; then
  ERR="$(grep -m1 -E '^(Fatal error|Error):' "$LOG" | cut -c1-300)"
  [ -n "$ERR" ] || ERR="$(grep -m1 -E 'Exception|error' "$LOG" | cut -c1-300)"
  finish fail "${ERR:-native-image rc=$RC without an Error line}"
fi

# built: check the artifact does what it should (the library only gets a symbol check, the executable runs)
if [ "$KIND" = exe ]; then
  "$OUT/img/repro-exe" hello-ffm >"$OUT/run.log" 2>&1 || finish fail "built but run failed: $(head -1 "$OUT/run.log" | cut -c1-200)"
  cat "$OUT/run.log" >>"$LOG"
else
  SYM=repro_strlen
  [ "$SRC" = shim ] && SYM=shim_cosine
  # 2026-11-01: the first check misread nm in the queue environment (CE exported the symbol); compare the symbol column exactly, with the nm path resolved
  NM=$(command -v nm || echo /usr/bin/nm)
  "$NM" -D --defined-only "$OUT"/img/libreprolib.so 2>/dev/null | awk '{print $NF}' | grep -qx "$SYM" || finish fail "built but $SYM is not exported"
fi
finish ok "-"
