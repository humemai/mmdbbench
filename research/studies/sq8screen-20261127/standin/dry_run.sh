#!/usr/bin/env bash
# dry_run.sh SCRATCH_DIR: the kit end to end with stand-ins (every label and every injected fault), plus prep.py on a tiny made-up set.
# It builds nothing, loads no engine, and measures nothing. Exit 0 when every expectation holds.
set -euo pipefail
KIT="$(cd "$(dirname "$0")/.." && pwd)"
S="${1:?usage: dry_run.sh SCRATCH_DIR}"
mkdir -p "$S"
fails=0
expect() { # expect NAME WANTED_RC LABEL FAULT PATTERN
    local rc=0
    rm -rf "${S:?}/$1"
    SQ_DRYRUN=1 SQ_DRY_FAULT="$4" SQ_OUT_ROOT="$S/$1" OUT="$3" bash "$KIT/run_ab.sh" >"$S/$1.log" 2>&1 || rc=$?
    if [ "$rc" = "$2" ] && grep -qE -- "$5" "$S/$1/$3/analysis.txt"; then
        echo "PASS $1 (rc $rc)"
    else
        echo "FAIL $1: rc $rc, wanted $2 and '$5'"
        tail -n 15 "$S/$1.log"
        fails=$((fails + 1))
    fi
}
expect smoke 0 smoke "" 'failed runs: none'
expect m100 0 main100k "" 'recall 0.95: SQ8 FASTER'
expect m100close 0 main100k "" 'NO SPEED CLAIM'
expect m1m 0 main1m "" 'SQ8 SLOWER'
expect throttle 0 main100k throttle 'sift128 100k jvm: pairs [6-8], clean 5'
expect floor 0 main1m floor 'recall 0.95: NOT JUDGED'
expect fail 4 main100k fail 'failed runs: 1'
rc=0
OUT=nope bash "$KIT/run_ab.sh" >"$S/usage.log" 2>&1 || rc=$?
if [ "$rc" = 2 ]; then echo "PASS usage (rc 2)"; else echo "FAIL usage: rc $rc"; fails=$((fails + 1)); fi
rc=0
HUMEM_HOST_LANE= OUT=smoke SQ_OUT_ROOT="$S/refuse" bash "$KIT/run_ab.sh" >"$S/refuse.log" 2>&1 || rc=$?
if [ "$rc" = 5 ]; then echo "PASS refused outside the lane (rc 5)"; else echo "FAIL refusal: rc $rc"; fails=$((fails + 1)); fi
rm -rf "${S:?}/prep"
if uv run --no-project --python 3.12 --with numpy==2.3.4 python -B "$KIT/standin/prep_check.py" "$KIT" "$S/prep"; then echo "PASS prep.py"; else echo "FAIL prep.py"; fails=$((fails + 1)); fi
echo "dry run: $fails failures"
exit $((fails > 0))
