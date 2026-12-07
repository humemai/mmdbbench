#!/usr/bin/env bash
# Runs INSIDE the container. Builds (1) the G1 static libs from labs-openjdk PR #48, (2) GraalVM CE native-image from oracle/graal at the paired commit,
# (3) smoke-tests --gc=G1 and --gc=serial with a HelloWorld GC loop. Idempotent: finished steps are skipped (stamp files in /work/out).
set -euo pipefail
W=/work; O=$W/out; S=$W/src; mkdir -p $O $S; cd $W
LABS_PR_REF=refs/pull/48/head; LABS_EXPECT=1c93748f7a          # PR head (chaeubl/GR-77360) when written: 2026-10-24
GRAAL_SHA=7b7825ae92c83d91bb20d76bc64b68b344449cf3             # oracle/graal "[GR-59690] Add G1 metaspace support", the commit PR #48 pairs with
MX_TAG=7.86.0                                                  # common.json mx_version at GRAAL_SHA
JDK_TAG=jvmci-25.4-b23; JDK_FILE=labsjdk-ce-25.0.4.1.1+1-jvmci-25.4-b23-linux-amd64.tar.gz   # common.json labsjdk-ce-latest at GRAAL_SHA
step() { echo "$1" > $O/last_step; echo "=== [$(date -Is)] $1"; }
stamp() { [ -e "$O/$1.ok" ]; }; ok() { date -Is > "$O/$1.ok"; }
export MX_PYTHON=python3 MX_CACHE_DIR=$W/home/mx-cache PATH=$S/mx:$PATH

step fetch-jdk
if ! stamp jdk; then
  mkdir -p $W/jdk && cd $W/jdk
  U=https://github.com/graalvm/labs-openjdk/releases/download/$JDK_TAG/${JDK_FILE//+/%2B}
  curl -fL --retry 3 -o jdk.tgz "$U"; curl -fL --retry 3 -o jdk.sha1 "$U.sha1"
  echo "$(cut -d' ' -f1 jdk.sha1)  jdk.tgz" | sha1sum -c -
  mkdir -p home && tar xzf jdk.tgz -C home --strip-components=1 && rm jdk.tgz; ok jdk; cd $W
fi
export JAVA_HOME=$W/jdk/home; $JAVA_HOME/bin/java -version 2>&1 | head -3

step fetch-mx
if ! stamp mx; then rm -rf $S/mx; git clone -q --depth 1 --branch $MX_TAG https://github.com/graalvm/mx.git $S/mx; ok mx; fi
mx version

step fetch-labs-openjdk
if ! stamp labs; then
  rm -rf $S/labs-openjdk; git init -q $S/labs-openjdk; cd $S/labs-openjdk
  git fetch -q --depth 1 https://github.com/graalvm/labs-openjdk.git $LABS_PR_REF; git checkout -q FETCH_HEAD
  git rev-parse HEAD | tee $O/labs-openjdk.sha; case "$(git rev-parse HEAD)" in $LABS_EXPECT*) ;; *) echo "NOTE: PR #48 head moved (expected $LABS_EXPECT*); G1Library.VERSION may not match graal $GRAAL_SHA";; esac
  grep -rn "250501\|nativeImageVersion\|NI_VERSION" src/hotspot/svm 2>/dev/null | head -5 || true
  ok labs; cd $W
fi

step fetch-graal
if ! stamp graalsrc; then
  rm -rf $S/graal; git init -q $S/graal; cd $S/graal
  git fetch -q --depth 1 https://github.com/oracle/graal.git $GRAAL_SHA; git checkout -q FETCH_HEAD
  git rev-parse HEAD | tee $O/graal.sha; ok graalsrc; cd $W
fi

step build-g1-libs
if ! stamp g1libs; then
  cd $S/labs-openjdk
  mx build 2>&1 | tee $W/logs/mx-build-g1libs.log
  LIB=$(find $S/labs-openjdk -name 'libg1gc-cr.a' -path '*glibc*' -o -name 'libg1gc-cr.a' -path '*SVM_G1GC*' | head -1)
  [ -n "$LIB" ] || { echo "ERROR: libg1gc-cr.a not found after mx build"; find $S/labs-openjdk -name 'libg1gc*' | head; exit 3; }
  rm -rf $O/g1lib; mkdir -p $O/g1lib/linux-amd64/include
  # layout expected by native-image (-H:CLibraryPath): <dir>/libg1gc-{cr,ur}.a and <dir>/include/g1GCStructs.h
  for f in cr ur; do L=$(find $S/labs-openjdk -name "libg1gc-$f.a" | grep -E 'SVM_G1GC|glibc' | head -1); [ -n "$L" ] && cp "$L" $O/g1lib/linux-amd64/; done
  H=$(find $S/labs-openjdk -name g1GCStructs.h | head -1); cp "$H" $O/g1lib/linux-amd64/include/
  ls -la $O/g1lib/linux-amd64 $O/g1lib/linux-amd64/include; ok g1libs
fi

step patch-graal
# 2026-10-25: oracle/graal 7b7825ae92 ships the G1 Java sources but NOT the `--gc=G1` selector (no @APIOption(name = "G1", group = GCGroup.class)
# anywhere in the public tree, also on master); the CE native-image then says "'G1' is not an accepted value. Accepted values are 'epsilon', 'serial'".
# g1-use-option.patch re-adds SubstrateOptions.DeprecatedOptions.UseG1GC (the block simonis/graal branch simonis/GR-70306-upstream carries, with a null guard on
# the -H:-UseG1GC path). Public code only; nothing from the closed Oracle GraalVM tree. Rebuilds native-image after a new application.
if ! stamp graalpatch; then
  cd $S/graal
  SO=substratevm/src/com.oracle.svm.core/src/com/oracle/svm/core/SubstrateOptions.java
  if git apply --check /scripts/g1-use-option.patch 2>/dev/null; then git apply /scripts/g1-use-option.patch; echo "applied g1-use-option.patch"
  elif grep -q 'HostedOptionKey<Boolean> UseG1GC' $SO; then echo "UseG1GC option already present"
  else echo "ERROR: g1-use-option.patch does not apply to $(git rev-parse --short HEAD)"; exit 8; fi
  grep -c 'name = "G1"' $SO | grep -qx 1 || { echo "ERROR: G1 APIOption missing after patch"; exit 8; }
  rm -f $O/graalce.ok; ok graalpatch; cd $W
fi

step build-graal-ce
# 2026-10-25: components `ni,tflsm`. `ni` alone has no Truffle SVM macro; ArcadeDB's native module pulls truffle-api 25.0.2 (polyglot engine, JS), whose
# native-image.properties says `Args = --macro:truffle-svm ...`, so the server build died with "Unknown name in option specification: macro:truffle-svm".
# `tflsm` is "Truffle SVM Macro" (mx.substratevm/mx_substratevm.py, dir_name truffle-svm; depends on `svmt`, the Truffle Runtime SVM builder jar). It sits in
# the same substratevm suite, so no dynamic import is needed. Rebuilding drops the smoke and precheck stamps: the new native-image is smoked again.
COMPS=ni,tflsm
if ! stamp graalce-tflsm; then
  cd $S/graal
  rm -f $O/graalce.ok $O/smoke.ok $O/macro.ok $O/trufflepre.ok
  mx --primary-suite=substratevm --components=$COMPS build 2>&1 | tee $W/logs/mx-build-graal-tflsm.log
  GH=$(mx --primary-suite=substratevm --components=$COMPS graalvm-home 2>/dev/null | tail -1)
  [ -x "$GH/bin/native-image" ] || GH=$(readlink -f $S/graal/sdk/latest_graalvm_home)
  [ -x "$GH/bin/native-image" ] || { echo "ERROR: no native-image in $GH"; exit 4; }
  echo "$GH" > $O/graalvm_home; "$GH/bin/native-image" --version | tee $O/native-image.version; ok graalce; ok graalce-tflsm
fi
GH=$(cat $O/graalvm_home)

step verify-macro
# The macro must exist in this native-image before the long server build. Checks: the version call with the macro, the macro files in the home, and the macro
# listed among the available ones (the error text of an unknown macro lists them). A HelloWorld image with the macro alone cannot be built: 2026-10-25 it died
# with "Module org.graalvm.polyglot not found, required by org.graalvm.truffle.runtime.svm" (the polyglot jar comes from the application classpath), so the
# functional test is the truffle-precheck below, which has polyglot and truffle-api on the classpath.
if ! stamp macro; then
  "$GH/bin/native-image" --macro:truffle-svm --version | tee $O/macro-version.txt
  [ -f "$GH/lib/svm/macros/truffle-svm/native-image.properties" ] || { echo "ERROR: $GH/lib/svm/macros/truffle-svm/native-image.properties missing"; exit 9; }
  RJ=$(find "$GH" -name truffle-runtime-svm.jar | head -1); [ -n "$RJ" ] || { echo "ERROR: truffle-runtime-svm.jar missing in $GH"; exit 9; }; echo "truffle-runtime-svm.jar: $RJ"
  set +e; "$GH/bin/native-image" --macro:no-such-macro-x > $W/logs/macro-list.log 2>&1; grep -q -- '--macro:truffle-svm' $W/logs/macro-list.log; rl=$?; set -e
  [ $rl -eq 0 ] || { echo "ERROR: --macro:truffle-svm is not among the available macros (see $W/logs/macro-list.log)"; cat $W/logs/macro-list.log; exit 9; }
  grep -- '--macro:' $W/logs/macro-list.log | tr -s ' ' | tr '\n' ' '; echo
  echo "macro:truffle-svm OK" | tee $O/macro.txt; ok macro
fi

step smoke
mkdir -p $W/smoke && cd $W/smoke
cat > GcLoop.java <<'JEOF'
public class GcLoop {
  static Object[] keep = new Object[200_000];
  public static void main(String[] a) {
    long t = System.nanoTime(); int k = 0;
    for (int i = 0; i < 40_000_000; i++) { Object o = new long[8]; if ((i & 63) == 0) keep[k++ % keep.length] = o; }
    System.out.println("GcLoop done ms=" + (System.nanoTime() - t) / 1_000_000);
  }
}
JEOF
$GH/bin/javac GcLoop.java
LP=$O/g1lib/linux-amd64
# Full builder output goes to /work/logs (host: $W/logs/smoke-*.log). Never pipe it through tail: on 2026-10-25 the G1 image failed with a
# BUILDER_ERROR whose message precedes "Failed generating", and `| tail -3` kept only "The build process encountered 2 warnings." (cause lost).
set +e
$GH/bin/native-image --no-fallback --gc=serial -o gcloop-serial GcLoop > /work/logs/smoke-serial-build.log 2>&1; rc_s=$?
$GH/bin/native-image --no-fallback --gc=G1 -H:CLibraryPath=$LP -H:+ReportExceptionStackTraces -o gcloop-g1 GcLoop > /work/logs/smoke-g1-build.log 2>&1; rc_g=$?
set -e
echo "smoke image builds: serial rc=$rc_s, g1 rc=$rc_g"
if [ $rc_s -ne 0 ] || [ ! -x gcloop-serial ]; then echo "ERROR: serial smoke image failed"; tail -40 /work/logs/smoke-serial-build.log; exit 6; fi
if [ $rc_g -ne 0 ] || [ ! -x gcloop-g1 ]; then
  echo "ERROR: G1 smoke image failed (rc=$rc_g). First error lines, then the last 60 lines of smoke-g1-build.log:"
  grep -n -m15 -iE 'error|undefined reference|fatal|exception|failed|must be' /work/logs/smoke-g1-build.log || true
  echo "..."; tail -60 /work/logs/smoke-g1-build.log; exit 6
fi
for g in serial g1; do echo "--- run $g"; ./gcloop-$g -Xmx256m -XX:+PrintGC -XX:+VerboseGC > run-$g.log 2>&1; echo "run $g rc=$?"; tail -8 run-$g.log; done
grep -qi "pause" run-g1.log || { echo "ERROR: G1 smoke produced no GC pause lines"; exit 5; }
ok smoke

step truffle-precheck
# Is this builder (graal 25.5.5-dev: its Truffle SVM jar) usable with the truffle-api/-runtime 25.0.2 that ArcadeDB's native module pulls from Maven?
# native/scripts/build-native.sh warns that a builder/Truffle skew fails minutes into the build ("NoSuchMethodError: OptimizedTruffleRuntime.getLoopNodeFactory()"),
# so a tiny image with the same jars (Engine.create, serial and G1) decides in ~3 minutes instead of after the 30-minute server build.
# Verdict file $O/polyglot-mode: `truffle` = build the server as is; `exclude` = build it for BOTH arms without Truffle/JS (probe_build_inner.sh).
if ! stamp trufflepre; then
  P=$W/precheck; mkdir -p $P/jars && cd $P
  M=https://repo1.maven.org/maven2/org/graalvm
  for a in sdk/graal-sdk sdk/nativeimage sdk/word sdk/collections sdk/jniutils polyglot/polyglot truffle/truffle-api truffle/truffle-runtime truffle/truffle-compiler; do
    n=${a#*/}; [ -s jars/$n-25.0.2.jar ] || curl -fsSL --retry 3 -o jars/$n-25.0.2.jar $M/$a/25.0.2/$n-25.0.2.jar
  done
  cat > TruffleCheck.java <<'JEOF'
import org.graalvm.polyglot.Engine;
public class TruffleCheck {
  public static void main(String[] a) {
    try (Engine e = Engine.create()) { System.out.println("engine ok " + e.getImplementationName() + " " + e.getVersion()); }
  }
}
JEOF
  CP=$(ls $P/jars/*.jar | tr '\n' ':'); $GH/bin/javac -cp "$CP" TruffleCheck.java
  set +e
  $GH/bin/native-image --no-fallback --gc=serial -cp "$CP." -o tc-serial TruffleCheck > $W/logs/precheck-serial.log 2>&1; bs=$?
  $GH/bin/native-image --no-fallback --gc=G1 -H:CLibraryPath=$LP -cp "$CP." -o tc-g1 TruffleCheck > $W/logs/precheck-g1.log 2>&1; bg=$?
  rs=skipped; rg=skipped
  [ $bs -eq 0 ] && [ -x tc-serial ] && { timeout 60 ./tc-serial > run-serial.log 2>&1; rs=$?; }
  [ $bg -eq 0 ] && [ -x tc-g1 ] && { timeout 60 ./tc-g1 > run-g1.log 2>&1; rg=$?; }
  set -e
  { echo "precheck truffle-api/-runtime 25.0.2 on $(head -1 $O/native-image.version): build serial rc=$bs, build g1 rc=$bg, run serial rc=$rs, run g1 rc=$rg"
    cat run-serial.log run-g1.log 2>/dev/null || true; } | tee $O/trufflepre.txt
  if [ "$bs" = 0 ] && [ "$bg" = 0 ] && [ "$rs" = 0 ] && [ "$rg" = 0 ]; then echo truffle > $O/polyglot-mode
  else echo exclude > $O/polyglot-mode; echo "SKEW: first error lines of the failing builds:"; grep -h -m5 -iE '^Error|incompatible|NoSuchMethod|exception' $W/logs/precheck-serial.log $W/logs/precheck-g1.log | tee -a $O/trufflepre.txt || true; fi
  echo "polyglot-mode: $(cat $O/polyglot-mode)"; ok trufflepre; cd $W
fi
step done
echo "inner done"
