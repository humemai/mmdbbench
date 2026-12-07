#!/usr/bin/env bash
# REMOVE WHEN: the bindings A/B study (README.md here) is finished.
# calibrate.sh: UNTIMED wall-clock sizing of whole runs (start to exit, setup and check included) at 100k and 1M rows, 4g heap, cores 4,5,8,9,12,13,
# to estimate plan.sh's total. One run per line of calibration.txt: `<seconds wall> <program> <args>`. These are not measurements of the APIs.
H=$(cd "$(dirname "$0")" && pwd); O=$HOME/build-scratch/bindings-ab-overlay; export BENCH_HEAP=4g; CPUS=4,5,8,9,12,13; : > "$H/calibration.txt"
c() { local ov=$1; shift; local s=$(date +%s.%N); OVERLAY=$O/$ov taskset -c $CPUS "$H/py.sh" "$@" > "$H/smoke/cal.log" 2>&1; local ok=FAIL; grep -q "^CHECK ok" "$H/smoke/cal.log" && ok=ok
  echo "$(echo "$(date +%s.%N) - $s" | bc) $ok $* $(grep -a -o 'RESULT total [0-9.e+-]*\|RESULT seconds [0-9.e+-]*' "$H/smoke/cal.log" | cut -d' ' -f3)" >> "$H/calibration.txt"; }
for a in "ingest.py --arm insert_columns --rows 1000000 --shape numeric" "ingest.py --arm insert_many --rows 1000000 --shape mixed" "ingest.py --arm insert_dataframe_pandas --rows 1000000 --shape temporal" \
  "ingest.py --arm insert_dataframe_pandas --rows 100000 --shape mixed" "ingest.py --arm row_loop --rows 10000 --shape mixed"; do c pr390 $a; done
for a in "materialize.py --arm to_list --rows 1000000 --shape strings" "materialize.py --arm to_columns --rows 1000000 --shape numeric" "materialize.py --arm to_polars --rows 1000000 --shape strings" "materialize.py --arm to_list --rows 100000 --shape numeric"; do c pr390 $a; done
for a in "udf.py --arm python_function --mode select --rows 1000000" "udf.py --arm sql_expression --mode where --rows 1000000" "callbacks.py --arm after_create_noop --rows 1000000 --via insert_many" "callbacks.py --arm none --rows 1000000 --via insert_columns"; do c pr391 $a; done
