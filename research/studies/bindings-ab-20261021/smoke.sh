#!/usr/bin/env bash
# REMOVE WHEN: the bindings A/B study (README.md here) is finished.
# smoke.sh: every program once per arm at its smallest size, UNTIMED (BENCH_HEAP=1g, cores 4,5,8,9,12,13), against the PR overlays from
# setup_overlay.sh (pr390 for ingest/materialize, pr391 for udf/callbacks). Prints one line per run: PASS/FAIL, the RESULT lines. Output: smoke/*.log.
H=$(cd "$(dirname "$0")" && pwd); O=$HOME/build-scratch/bindings-ab-overlay; mkdir -p "$H/smoke"
export BENCH_HEAP=${BENCH_HEAP:-1g}; CPUS=${CPUS:-4,5,8,9,12,13}
run() { local ov=$1 name=$2; shift 2; OVERLAY=$O/$ov taskset -c $CPUS "$H/py.sh" "$@" > "$H/smoke/$name.log" 2>&1
  if grep -q "^CHECK ok" "$H/smoke/$name.log"; then echo "PASS $name $(grep -a -o 'RESULT [a-z_]* [0-9.e+-]* [A-Za-z/]*' "$H/smoke/$name.log" | cut -d' ' -f2- | tr '\n' ';')"; else echo "FAIL $name: $(grep -a -E 'Error|Exception|assert' "$H/smoke/$name.log" | tail -2 | tr '\n' ' ')"; fi; }
for shape in numeric mixed temporal; do
  for arm in insert_dataframe_pandas insert_dataframe_polars insert_arrow insert_columns insert_many row_loop insert_dataframe_pandas+declared insert_columns+declared "insert_dataframe_pandas@bs1000"; do
    run pr390 "ingest-$shape-$arm" ingest.py --arm "$arm" --rows 10000 --shape $shape; done; done
for shape in numeric strings; do for arm in to_polars to_arrow to_dataframe to_columns to_list; do
  run pr390 "materialize-$shape-$arm" materialize.py --arm $arm --rows 1000 --shape $shape; done; done
for mode in select where; do for arm in python_function python_function_det sql_expression; do run pr391 "udf-$mode-$arm" udf.py --arm $arm --mode $mode --rows 10000; done; done
for via in insert_many insert_columns; do for arm in none after_create_noop before_create_noop before_create_veto_none after_create_count; do
  run pr391 "callbacks-$via-$arm" callbacks.py --arm $arm --rows 100000 --via $via; done; done
