#!/usr/bin/env bash
# Runs INSIDE the maven:3.9-eclipse-temurin-<JDK> container (started by build_test.sh as the host user).
# Mounts: /src (checkout, read-only), /study (this folder, read-only), /work (writable), /out (writable), /m2 (maven repo cache).
# Env: PHASES ("compactor mergecheck full"), PROFILE (jdk20), PHASE_TIMEOUT (seconds per phase), MC_* (MergeCheck parameters).
set -uo pipefail
PHASES=${PHASES:-compactor}
PROFILE=${PROFILE:-jdk20}
PHASE_TIMEOUT=${PHASE_TIMEOUT:-3600}
mkdir -p /work/src /work/tmp /work/home /out
cd /work
tar -C /src --exclude=.git -cf - . | tar -C /work/src -xf -
cd /work/src
case " $PHASES " in
  *" mergecheck "*)
    mkdir -p jvector-tests/src/test/java/mergecheck
    cp /study/MergeCheck.java jvector-tests/src/test/java/mergecheck/MergeCheck.java ;;
esac
{ java -version 2>&1; mvn -v 2>&1; echo "profile=$PROFILE phases=$PHASES cpus=$(nproc)"; } | tee /out/env.txt
# -Pjdk20 = Panama SIMD tests, no native module (the default profile also builds jvector-native: release 22, meson, gcc, highway submodule).
MVN=(mvn -B -ntp -Dmaven.repo.local=/m2 -P"$PROFILE" -pl jvector-tests -am test -Dsurefire.failIfNoSpecifiedTests=false)
worst=0
for phase in $PHASES; do
  case $phase in
    compactor)  sel=(-Dtest='TestOnDiskGraphIndexCompactor*') ;;
    mergecheck) sel=(-Dtest='MergeCheck') ;;
    full)       sel=() ;;
    *) echo "unknown phase $phase" >&2; exit 2 ;;
  esac
  rm -rf jvector-tests/target/surefire-reports "/out/$phase"
  echo "$(date -Is) phase $phase start"
  start=$(date +%s)
  MC_RESULT=/out/mergecheck.result timeout "$PHASE_TIMEOUT" "${MVN[@]}" "${sel[@]}" > "/out/$phase.mvn.log" 2>&1
  rc=$?
  echo "$(date -Is) phase $phase rc=$rc seconds=$(( $(date +%s) - start ))"
  echo "$rc" > "/out/$phase.rc"
  echo "$(( $(date +%s) - start ))" > "/out/$phase.seconds"
  mkdir -p "/out/$phase"
  cp -r jvector-tests/target/surefire-reports/. "/out/$phase/" 2>/dev/null || echo "no surefire reports for $phase" >&2
  [ "$rc" -gt "$worst" ] && worst=$rc
done
exit "$worst"
