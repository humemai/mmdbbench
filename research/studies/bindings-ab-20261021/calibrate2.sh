#!/usr/bin/env bash
# REMOVE WHEN: the bindings A/B study (README.md here) is finished.
# calibrate2.sh: UNTIMED wall-clock sizing of whole runs (start to exit) of loadpath.py and vectors.py for plan.sh's estimate, 4g heap, cores 12,13, nice 10, 300 s cap per run,
# pr390 overlay or WHEEL. One line per run in calibration2.txt: `<seconds wall> <ok|FAIL> <program> <args> <RESULT total>`. Not measurements of the APIs.
H=$(cd "$(dirname "$0")" && pwd); export BENCH_HEAP=4g; [ -z "${WHEEL:-}" ] && export OVERLAY=${OVERLAY:-$HOME/build-scratch/bindings-ab-overlay/pr390}; O=${CAL_OUT:-$H/calibration2.txt}; : > "$O"; mkdir -p "$H/smoke"
c() { local s=$(date +%s.%N); timeout 300 nice -n 10 taskset -c 12,13 "$H/py.sh" "$@" > "$H/smoke/cal2.log" 2>&1; local ok=FAIL; grep -q "^CHECK ok" "$H/smoke/cal2.log" && ok=ok
  echo "$(echo "$(date +%s.%N) - $s" | bc) $ok $* $(grep -a -o 'RESULT total [0-9.e+-]*' "$H/smoke/cal2.log" | cut -d' ' -f3)" >> "$O"; }
for n in 100000 300000 1000000; do c loadpath.py --arm idx_unique_after --rows $n --workers 2; done
for a in sync@bk1 par@bk2 async_command@bk2 import_csv@bs5000 idx_unique_before idx_hash_after idx_notunique_after idx_unique_sorted_after; do c loadpath.py --arm $a --rows 1000000 --workers 2; done
for a in sync@bk1 par@bk2 async_command@bk2 import_csv@bs5000 idx_unique_after; do c loadpath.py --arm $a --rows 100000 --workers 2; done
for p in "mbr_default 20000" "mbr_default 100000" "mbr_high+rebuild 100000"; do set -- $p; c vectors.py --arm $1 --rows $2 --dim 128; done
