#!/usr/bin/env bash
# Runs INSIDE the container. Builds (1) the Shenandoah static libs from simonis/labs-openjdk (branch simonis/GR-77360-GenShen), (2) GraalVM CE native-image from
# simonis/graal (branch simonis/GR-70306-upstream, merge base = oracle/graal 7b7825ae92, the commit the G1 study used), (3) smoke-tests --gc=shenandoah vs
# --gc=serial with a GcLoop and keeps the Shenandoah log as the format sample for shen_parse.py. Idempotent: finished steps are skipped (stamp files in /work/out).
# Adapted from ../build_inner.sh. Differences: both sources come from simonis' public branches pinned by SHA; no g1-use-option.patch (the branch already carries
# the `--gc=shenandoah` and `--gc=G1` selectors, checked in step verify-pairing); the libs are libshenandoahgc-{cr,ur}.a + include/shenandoahGCStructs.h.
set -euo pipefail
W=/work; O=$W/out; S=$W/src; mkdir -p $O $S; cd $W
# Heads read on 2026-10-26 (git ls-remote / gh api). A moved head stops the build (exit 10) unless SHEN_ALLOW_MOVED=1.
LABS_URL=https://github.com/simonis/labs-openjdk.git; LABS_BRANCH=simonis/GR-77360-GenShen; LABS_SHA=d3b9008124257869a8be417336dd3f1d2699026d
LABS_BASE=1c93748f7af7fdb410de6973d52172367fb5d06a            # graalvm/labs-openjdk PR #48 head, the G1 study's labs commit; ancestor of LABS_SHA
GRAAL_URL=https://github.com/simonis/graal.git; GRAAL_BRANCH=simonis/GR-70306-upstream; GRAAL_SHA=81cf43403168f31bd69c987be1da87bb4f2a1ec5
GRAAL_BASE=7b7825ae92c83d91bb20d76bc64b68b344449cf3           # oracle/graal merge base = the G1 study's graal commit; ancestor of GRAAL_SHA (merge bce2cb535f)
MX_TAG=7.86.0                                                  # common.json mx_version at GRAAL_SHA (same as at GRAAL_BASE)
JDK_TAG=jvmci-25.4-b23; JDK_FILE=labsjdk-ce-25.0.4.1.1+1-jvmci-25.4-b23-linux-amd64.tar.gz   # common.json labsjdk-ce-latest at GRAAL_SHA (same as the G1 study)
SHEN_MODE=${SHEN_MODE:-satb}                                   # -H:ShenandoahGCMode: satb (default, non-generational concurrent), generational, passive
step() { echo "$1" > $O/last_step; echo "=== [$(date -Is)] $1"; }
stamp() { [ -e "$O/$1.ok" ]; }; ok() { date -Is > "$O/$1.ok"; }
export MX_PYTHON=python3 MX_CACHE_DIR=$W/home/mx-cache PATH=$S/mx:$PATH
# Resume (2026-11-03): every step below that has a stamp is skipped, so a rerun after a failed smoke does NOT repeat the toolchain build. Only `smoke` (never stamped before it passes) and the steps after it run.
echo "RESUME: stamps present in $O: $(cd $O && ls *.ok 2>/dev/null | tr '\n' ' ')(steps with a stamp are skipped; smoke and later steps run again unless stamped)"

step check-heads
if ! stamp heads; then
  for pair in "$LABS_URL $LABS_BRANCH $LABS_SHA" "$GRAAL_URL $GRAAL_BRANCH $GRAAL_SHA"; do
    set -- $pair; head_now=$(git ls-remote "$1" "refs/heads/$2" | cut -f1)
    echo "$2: pinned $3, remote head ${head_now:-<none>}"
    if [ "$head_now" != "$3" ] && [ "${SHEN_ALLOW_MOVED:-0}" != 1 ]; then
      echo "ERROR: head of $2 moved (pinned $3, now ${head_now:-<branch gone>}). Re-read the diff, update the pins in build_inner.sh and README.md, or run with SHEN_ALLOW_MOVED=1 to build the pinned SHA anyway."; exit 10
    fi
  done; ok heads
fi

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
  git fetch -q --depth 300 $LABS_URL $LABS_SHA; git checkout -q FETCH_HEAD   # the branch is 95 commits ahead of LABS_BASE (gh api compare, 2026-10-26): depth 30 would cut the base off
  [ "$(git rev-parse HEAD)" = "$LABS_SHA" ] || { echo "ERROR: labs-openjdk checkout is $(git rev-parse HEAD), expected $LABS_SHA"; exit 11; }
  git merge-base --is-ancestor $LABS_BASE HEAD || echo "WARNING: $LABS_BASE (PR #48 head) not found as an ancestor of $LABS_SHA within the fetched 300 commits (shallow history; gh api compare said 95 ahead, 0 behind on 2026-10-26). The pairing check below is the hard gate."

  git rev-parse HEAD | tee $O/labs-openjdk.sha; ok labs; cd $W
fi

step fetch-graal
if ! stamp graalsrc; then
  rm -rf $S/graal; git init -q $S/graal; cd $S/graal
  git fetch -q --depth 300 $GRAAL_URL $GRAAL_SHA; git checkout -q FETCH_HEAD   # 27 commits ahead of GRAAL_BASE plus a merge from oracle/graal master (gh api compare, 2026-10-26)
  [ "$(git rev-parse HEAD)" = "$GRAAL_SHA" ] || { echo "ERROR: graal checkout is $(git rev-parse HEAD), expected $GRAAL_SHA"; exit 11; }
  git merge-base --is-ancestor $GRAAL_BASE HEAD || echo "WARNING: $GRAAL_BASE not found as an ancestor of $GRAAL_SHA within the fetched 300 commits (shallow history; gh api compare said 27 ahead, 0 behind on 2026-10-26). The pairing check below is the hard gate."

  git rev-parse HEAD | tee $O/graal.sha; ok graalsrc; cd $W
fi

step verify-pairing
# The two halves must agree on the interface version (ShenandoahLibrary.VERSION on the Java side, expected_native_image_version in svmToShenandoahGC.cpp) and the
# selector must be in the Java tree (no patch is applied, unlike ../build_inner.sh step patch-graal).
JV=$(grep -oE 'VERSION = [0-9]+' $S/graal/substratevm/src/com.oracle.svm.core/src/com/oracle/svm/core/gc/shenandoah/nativelib/ShenandoahLibrary.java | grep -oE '[0-9]+')
CV=$(grep -oE 'expected_native_image_version = [0-9]+' $S/labs-openjdk/src/hotspot/svm/svmToShenandoahGC.cpp | grep -oE '[0-9]+')
echo "ShenandoahLibrary.VERSION=$JV, svmToShenandoahGC.cpp expected_native_image_version=$CV"
[ -n "$JV" ] && [ "$JV" = "$CV" ] || { echo "ERROR: native image interface version mismatch (java $JV, native $CV)"; exit 12; }
SO=$S/graal/substratevm/src/com.oracle.svm.core/src/com/oracle/svm/core/SubstrateOptions.java
grep -c 'name = "shenandoah"' $SO | grep -qx 1 || { echo "ERROR: no @APIOption(name = \"shenandoah\", group = GCGroup.class) in SubstrateOptions.java: --gc=shenandoah is not selectable; a patch like ../g1-use-option.patch is needed"; exit 8; }
grep -q 'Shenandoah("shenandoah")' $S/graal/substratevm/src/com.oracle.svm.core/src/com/oracle/svm/core/option/GCOptionValue.java || { echo "ERROR: GCOptionValue has no Shenandoah"; exit 8; }
echo "selector OK: --gc=shenandoah (GCOptionValue.Shenandoah), mode option -H:ShenandoahGCMode=$SHEN_MODE"

step build-shenandoah-libs
if ! stamp shenlibs; then
  cd $S/labs-openjdk
  mx build 2>&1 | tee $W/logs/mx-build-shenlibs.log
  findlib() { find $S/labs-openjdk -name "$1" | grep -E 'SVM_SHENANDOAHGC|glibc' | grep -v musl | head -1 || true; }
  LIB=$(findlib libshenandoahgc-cr.a)
  [ -n "$LIB" ] || { echo "ERROR: libshenandoahgc-cr.a not found after mx build"; find $S/labs-openjdk -name 'libshenandoahgc*' -o -name 'libg1gc*' | head -20; exit 3; }
  rm -rf $O/shenlib; mkdir -p $O/shenlib/linux-amd64/include
  # layout expected by native-image (-H:CLibraryPath): <dir>/libshenandoahgc-{cr,ur}.a and <dir>/include/shenandoahGCStructs.h
  for f in cr ur; do L=$(findlib libshenandoahgc-$f.a); [ -n "$L" ] && cp "$L" $O/shenlib/linux-amd64/; done
  H=$S/labs-openjdk/src/hotspot/svm/exports/shenandoahGCStructs.h; [ -f "$H" ] || { echo "ERROR: shenandoahGCStructs.h not found"; exit 3; }
  cp "$H" $O/shenlib/linux-amd64/include/
  if ! cmp -s "$H" $S/graal/substratevm/src/com.oracle.svm.core/src/com/oracle/svm/core/gc/shenandoah/include/shenandoahGCStructs.h; then echo "NOTE: labs shenandoahGCStructs.h differs from the copy in the graal tree"; fi
  ls -la $O/shenlib/linux-amd64 $O/shenlib/linux-amd64/include; ok shenlibs
fi
LP=$O/shenlib/linux-amd64

step build-graal-ce
# Same components as the G1 study (see ../build_inner.sh): `ni` plus `tflsm` (Truffle SVM macro that truffle-api's native-image.properties asks for).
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
if ! stamp macro; then
  "$GH/bin/native-image" --macro:truffle-svm --version | tee $O/macro-version.txt
  [ -f "$GH/lib/svm/macros/truffle-svm/native-image.properties" ] || { echo "ERROR: $GH/lib/svm/macros/truffle-svm/native-image.properties missing"; exit 9; }
  RJ=$(find "$GH" -name truffle-runtime-svm.jar | head -1); [ -n "$RJ" ] || { echo "ERROR: truffle-runtime-svm.jar missing in $GH"; exit 9; }; echo "truffle-runtime-svm.jar: $RJ"
  set +e; "$GH/bin/native-image" --macro:no-such-macro-x > $W/logs/macro-list.log 2>&1; grep -q -- '--macro:truffle-svm' $W/logs/macro-list.log; rl=$?; set -e
  [ $rl -eq 0 ] || { echo "ERROR: --macro:truffle-svm is not among the available macros (see $W/logs/macro-list.log)"; cat $W/logs/macro-list.log; exit 9; }
  echo "macro:truffle-svm OK" | tee $O/macro.txt; ok macro
fi

step smoke
mkdir -p $W/smoke && cd $W/smoke && rm -f gcloop-serial gcloop-shen run-serial.log run-shen.log
cat > GcLoop.java <<'JEOF'
public class GcLoop {
  static Object[] keep = new Object[200_000];
  public static void main(String[] a) {
    long t = System.nanoTime();
    for (int i = 0; i < 20_000_000; i++) keep[i % keep.length] = new long[16];   // every object escapes into a static array: ~2.9 GB allocated, ~29 MB live, in a 259 MB heap
    System.out.println("GcLoop done ms=" + (System.nanoTime() - t) / 1_000_000);
  }
}
JEOF
$GH/bin/javac GcLoop.java
# Full builder output goes to /work/logs (never through tail, see ../build_inner.sh).
set +e
$GH/bin/native-image --no-fallback --gc=serial -o gcloop-serial GcLoop > /work/logs/smoke-serial-build.log 2>&1; rc_s=$?
$GH/bin/native-image --no-fallback --gc=shenandoah -H:ShenandoahGCMode=$SHEN_MODE -H:CLibraryPath=$LP -H:+ReportExceptionStackTraces -o gcloop-shen GcLoop > /work/logs/smoke-shen-build.log 2>&1; rc_h=$?
set -e
echo "smoke image builds: serial rc=$rc_s, shenandoah rc=$rc_h"
if [ $rc_s -ne 0 ] || [ ! -x gcloop-serial ]; then echo "ERROR: serial smoke image failed"; tail -40 /work/logs/smoke-serial-build.log; exit 6; fi
if [ $rc_h -ne 0 ] || [ ! -x gcloop-shen ]; then
  echo "ERROR: Shenandoah smoke image failed (rc=$rc_h). First error lines, then the last 60 lines of smoke-shen-build.log:"
  grep -n -m15 -iE 'error|undefined reference|fatal|exception|failed|must be' /work/logs/smoke-shen-build.log || true
  echo "..."; tail -60 /work/logs/smoke-shen-build.log; exit 6
fi
for g in serial shen; do echo "--- run $g"; ./gcloop-$g -Xmx256m -XX:+PrintGC -XX:+VerboseGC > run-$g.log 2>&1; echo "run $g rc=$?"; tail -8 run-$g.log; done
cp run-shen.log $O/smoke-shen-run.log   # the real log format sample, kept for the README
# A pause END line as shen_parse.py counts it: '[..][info][gc...] GC(n) Pause <title> [B->A(T)] <ms>ms'. Loose `grep pause` would also match the init lines.
grep -qE '\[info\]\[gc[^]]*\] GC\([0-9]+\) Pause .*[0-9]ms *$' run-shen.log || { echo "ERROR: Shenandoah smoke produced no GC pause lines (GcLoop must allocate far more than the heap, see GcLoop.java)"; grep -c 'GC(' run-shen.log || true; tail -30 run-shen.log; exit 5; }
# The parser must read the REAL log of this build before any measured run: selftest (synthetic sample) plus the smoke log (exit 5 = format differs from what shen_parse.py expects).
python3 -I /scripts/shen_parse.py --selftest && python3 -I /scripts/shen_parse.py run-shen.log 10 | tee $O/smoke-shen-parse.txt || { echo "ERROR: shen_parse.py does not parse the real Shenandoah log (see $O/smoke-shen-run.log); fix the parser before measuring"; exit 5; }
grep -qE 'stw_pauses [1-9]' $O/smoke-shen-parse.txt || { echo "ERROR: shen_parse.py counted no stop-the-world pause in the smoke log"; exit 5; }
grep -m3 -E 'Using |Mode:|Heuristics:|Heap Max Capacity' run-shen.log || true
ok smoke

step truffle-precheck
# Same check as ../build_inner.sh (truffle-api/-runtime 25.0.2 from Maven against this builder). The G1 arms were built WITHOUT Truffle/JS (verdict `exclude`);
# probe_build.sh forces the same mode for the Shenandoah image whatever this verdict says, and warns when the verdicts differ.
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
  $GH/bin/native-image --no-fallback --gc=shenandoah -H:ShenandoahGCMode=$SHEN_MODE -H:CLibraryPath=$LP -cp "$CP." -o tc-shen TruffleCheck > $W/logs/precheck-shen.log 2>&1; bg=$?
  rs=skipped; rg=skipped
  [ $bs -eq 0 ] && [ -x tc-serial ] && { timeout 60 ./tc-serial > run-serial.log 2>&1; rs=$?; }
  [ $bg -eq 0 ] && [ -x tc-shen ] && { timeout 60 ./tc-shen > run-shen.log 2>&1; rg=$?; }
  set -e
  { echo "precheck truffle-api/-runtime 25.0.2 on $(head -1 $O/native-image.version): build serial rc=$bs, build shenandoah rc=$bg, run serial rc=$rs, run shenandoah rc=$rg"
    cat run-serial.log run-shen.log 2>/dev/null || true; } | tee $O/trufflepre.txt
  if [ "$bs" = 0 ] && [ "$bg" = 0 ] && [ "$rs" = 0 ] && [ "$rg" = 0 ]; then echo truffle > $O/polyglot-mode
  else echo exclude > $O/polyglot-mode; echo "SKEW: first error lines of the failing builds:"; grep -h -m5 -iE '^Error|incompatible|NoSuchMethod|exception' $W/logs/precheck-serial.log $W/logs/precheck-shen.log | tee -a $O/trufflepre.txt || true; fi
  echo "polyglot-mode: $(cat $O/polyglot-mode)"; ok trufflepre; cd $W
fi
step done
echo "inner done"
