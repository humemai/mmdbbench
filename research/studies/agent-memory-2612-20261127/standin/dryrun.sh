#!/usr/bin/env bash
# dryrun.sh ROOT: call run_ab.sh the way the Worker calls it (cd kit; OUT=<label> bash ./run_ab.sh) with AM_DRYRUN=1, one case per label and fault,
# and compare exit codes and verdict lines. ROOT is a new scratch folder. Exit 0 when every case matches.
set -uo pipefail
kit="$(cd "$(dirname "$0")/.." && pwd)"
root="${1:?usage: dryrun.sh ROOT}"
mkdir -p "$root"
bad=0
case_() { # case_ NAME FAULT LABEL ROOTNAME EXPECTED_RC EXPECTED_LINE_REGEX
    local name=$1 fault=$2 label=$3 d="$root/$4" want=$5 re=$6 rc=0
    mkdir -p "$d"
    (cd "$kit" && AM_DRYRUN=1 AM_DRY_FAULT="$fault" AM_OUT_ROOT="$d" OUT="$label" bash ./run_ab.sh >"$root/$name.night.log" 2>&1) || rc=$?
    if [ "$rc" = "$want" ] && grep -qE "$re" "$root/$name.night.log"; then
        echo "ok   $name rc=$rc"
    else
        echo "FAIL $name rc=$rc want=$want line=/$re/"; tail -n 8 "$root/$name.night.log" | cut -c1-220; bad=1
    fi
}
smoke() { case_ "$1-smoke" "" "smoke-$2" "$1" 0 '^SMOKE OK'; }
smoke pass native
case_ native-ok "" native pass 0 '^VALIDITY: OK'
case_ finished-label "" native pass 2 'is finished'
case_ native-r2 "" native-r2 pass 0 '^VALIDITY: OK'
smoke jvmroot jvm
case_ jvm-ok "" jvm jvmroot 0 '^VALIDITY: OK'
case_ no-smoke "" native fresh 2 'no passed smoke-native'
smoke aa native
case_ aa-invalid aa native aa 2 '^VALIDITY: INVALID'
smoke th native
case_ throttle-weak throttle native th 3 '^VALIDITY: WEAK'
smoke fl native
case_ failed-run-weak fail native fl 3 '^VALIDITY: WEAK \(1 run'
smoke ms native
case_ miss-read miss native ms 0 '^\| ratio-low .*\| NO \|'
case_ unknown-label "" zz fresh 2 'OUT must be'
[ "$bad" = 0 ] && echo "DRYRUN OK" || echo "DRYRUN FAILED"
exit "$bad"
