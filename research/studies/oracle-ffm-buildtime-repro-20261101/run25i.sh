#!/usr/bin/env bash
# run25i.sh: the repro variants of build.sh on the two Oracle GraalVM early-access builds (25i5 ea.05, 25i6 ea.02), one build at a time; each build.sh run writes
# $ROOT/<toolchain>-<variant>/result.txt (RESULT line). Run through tools/quiet_build.sh (memory gated); summary in run25i.out.
H=$(cd "$(dirname "$0")" && pwd)
for tc in oracle-25i5 oracle-25i6; do
  for v in unbound-shared unbound-exe nocritical-shared buildbound-shared runtimebound-shared shim-shared; do
    bash "$H/build.sh" "$tc" "$v" > /dev/null 2>&1
    echo "$(date +%T) $tc $v rc=$? $(cat $BUILD_SCRATCH/oracle-ffm-repro-20261101/$tc-$v/result.txt 2>/dev/null | head -1)"
  done
done
echo ALLDONE
