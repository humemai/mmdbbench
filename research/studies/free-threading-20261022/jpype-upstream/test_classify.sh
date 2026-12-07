#!/usr/bin/env bash
# test_classify.sh: self-test of classify_run on saved samples (samples/*.out, real outputs from the 2026-10-22 runs plus two synthetic). Runs in < 1 s, no JVM.
set -u; D=$(cd "$(dirname "$0")" && pwd); . $D/classify_run.sh; bad=0
t() { local want=$1 got; got=$(classify_run "$2" "$3" "$4" "$D/samples/$5"); [ "$got" = "$want" ] || { echo "FAIL $5 rc=$2 el=$3: want $want got $got"; bad=1; }; }
t clean   0   2   60 clean.out
t crashed 139 1   60 crash-hints.out         # python faulthandler: "Fatal Python error: Segmentation fault"
t crashed 1   1   60 crash-nohints.out       # also by text when the shell reports another rc
t crashed 139 1   60 clean.out               # rc 139 alone is enough
t other   2   0   60 setup-uv-error.out      # the 2026-10-22 master failure: uv rejects the arguments
t other   127 0   60 setup-uv-error.out
t timeout 124 60  60 hang-truncated.out      # timeout's own status
t timeout 137 70  60 hang-truncated.out      # killed after --kill-after
t other   137 3   60 hang-truncated.out      # a 137 well before the limit is an external kill (OOM), not a timeout
in_hints "$D/samples/crash-hints.out"   || { echo "FAIL hints marker missing in crash-hints.out"; bad=1; }
in_hints "$D/samples/crash-nohints.out" && { echo "FAIL hints marker found in crash-nohints.out"; bad=1; }
[ $bad = 0 ] && echo "test_classify: all passed"; exit $bad
