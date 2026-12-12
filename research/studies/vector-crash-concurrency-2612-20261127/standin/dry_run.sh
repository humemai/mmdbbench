#!/usr/bin/env bash
# dry_run.sh SCRATCH_DIR: the kit end to end with stand-ins: pins filled from a made-up wheel into a COPY of the kit, every label, every injected
# fault, and the refusals. It builds nothing, loads no engine, and measures nothing. Exit 0 when every expectation holds.
set -euo pipefail
KIT="$(cd "$(dirname "$0")/.." && pwd)"
S="${1:?usage: dry_run.sh SCRATCH_DIR}"
rm -rf "${S:?}/kit" "${S:?}/runs"
mkdir -p "$S/kit" "$S/runs"
cp -r "$KIT/." "$S/kit/"
py() { uv run --no-project --python 3.12 python -I -B "$@"; }
fails=0
check() { # check NAME GOT_RC WANTED_RC [FILE PATTERN]
    if [ "$2" = "$3" ] && { [ $# -lt 5 ] || grep -qE -- "$5" "$4"; }; then
        echo "PASS $1 (rc $2)"
    else
        echo "FAIL $1: rc $2, wanted $3 ${5:-}"
        fails=$((fails + 1))
    fi
}
# the unfilled kit refuses to start
py "$S/kit/standin/refill.py" open "$S/kit"
rc=0
VC_DRYRUN=1 VC_OUT_ROOT="$S/runs/open" OUT=smoke bash "$S/kit/run_ab.sh" >"$S/runs/open.log" 2>&1 || rc=$?
check "open pins are refused" "$rc" 2 "$S/runs/open.log" 'is OPEN'
py "$S/kit/standin/refill.py" fill "$S/kit" "$S/runs"
expect() { # expect NAME WANTED_RC LABEL FAULT PATTERN
    local rc=0
    VC_DRYRUN=1 VC_DRY_FAULT="$4" VC_OUT_ROOT="$S/runs/$1" OUT="$3" bash "$S/kit/run_ab.sh" >"$S/runs/$1.log" 2>&1 || rc=$?
    check "$1" "$rc" "$2" "$S/runs/$1/$3/analysis.txt" "$5"
}
expect smoke 0 smoke "" 'process failures: 0'
expect a-pass 0 a "" 'STUDY A VERDICT: PASS'
expect b-pass 0 b "" 'STUDY B VERDICT: PASS'
expect a-null 0 a null 'child_null_rows'
expect a-recall 0 a recall 'recall_under_matched 1 '
expect a-nocontrol 3 a nocontrol 'STUDY A VERDICT: INCOMPLETE'
expect a-few 3 a few 'STUDY A VERDICT: INCOMPLETE'
expect b-null 0 b null 'STUDY B VERDICT: FAIL'
expect b-crash 4 b crash 'process failures: [1-9]'
rc=0
VC_DRYRUN=1 VC_OUT_ROOT="$S/runs/a-pass" OUT=a bash "$S/kit/run_ab.sh" >"$S/runs/twice.log" 2>&1 || rc=$?
check "a label runs once" "$rc" 2 "$S/runs/twice.log" 'holds a run already'
rc=0
HUMEM_HOST_CPUS= OUT=b VC_OUT_ROOT="$S/runs/refuse" bash "$S/kit/run_ab.sh" >"$S/runs/refuse.log" 2>&1 || rc=$?
check "b refused without its own cpus" "$rc" 5 "$S/runs/refuse.log" 'refused'
echo "dry run: $fails failures"
exit $((fails > 0))
