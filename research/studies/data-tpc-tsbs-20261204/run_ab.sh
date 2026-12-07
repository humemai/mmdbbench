#!/usr/bin/env bash
# Data kit of humemai/mmdbbench#341 (TPC-H and TPC-C data, table lanes) and #339 (TSBS devops generator, time series lane).
# The Worker starts it on the mini's BULK lane as `bash ./run_ab.sh` with OUT=<label> in the environment. Untimed: disk and cpu, and network where a label says so.
# Labels (OUT): tpch-smoke  tpch-sf1  tpch-sf1-answers  tpch-sf10  tpch-sf10-answers  tpch-xcheck2  tpcc-smoke  tpcc-small  tpcc-large  tsbs-smoke  tsbs-small  tsbs-large
# Results (logs, manifests, check files) under ./results/$OUT; the data itself under DATA_ROOT (config.env). The last line of run.log (and of stdout) is `FINAL PASS ...` or `FINAL FAIL ...`.
# Exit: 0 PASS, 2 usage or SHA256SUMS differ or not the bulk lane, 4 a precondition or an integrity check failed, 5 not confined to the lane's cpus, other: it broke.
# Env: DATAKIT_LOCAL=1 skips the lane check (a laptop test of the kit); DATA_ROOT, WORK_ROOT, TPCH_SF1_ROOT, TPCH_KIT_TREE, TPCH_KIT_ZIP override config.env; DK_NICE sets nice;
#      DK_WORKERS overrides the worker count (default: the cpus allowed, at most 6). The smoke labels write their data below results/$OUT/data.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"
export PATH="$HOME/.local/bin:$PATH"
sha256sum --quiet -c SHA256SUMS || { echo "the files differ from SHA256SUMS: a partial copy or an edit; copy the kit again, never edit it" >&2; exit 2; }
set -a
# shellcheck source=config.env
. "$HERE/config.env"
set +a
OUT="${OUT:-}"
case "$OUT" in
tpch-smoke | tpch-sf1 | tpch-sf1-answers | tpch-sf10 | tpch-sf10-answers | tpch-xcheck2 | tpcc-smoke | tpcc-small | tpcc-large | tsbs-smoke | tsbs-small | tsbs-small2 | tsbs-large) ;;
*) echo "OUT must be one of: tpch-smoke tpch-sf1 tpch-sf1-answers tpch-sf10 tpch-sf10-answers tpch-xcheck2 tpcc-smoke tpcc-small tpcc-large tsbs-smoke tsbs-small tsbs-small2 tsbs-large; got '$OUT'" >&2; exit 2 ;;
esac
allowed="$(sed -n 's/^Cpus_allowed_list:[[:space:]]*//p' /proc/self/status)"
cpus="${HUMEM_HOST_CPUS:-}"
expand() { local part a b; for part in ${1//,/ }; do a=${part%-*}; b=${part#*-}; seq "$a" "$b"; done | tr '\n' ' '; }
R="$HERE/results/$OUT"
mkdir -p "$R"
if [ "${DATAKIT_LOCAL:-0}" != 1 ]; then
    if [ "${HUMEM_HOST_LANE:-}" != bulk ]; then echo "refused: HUMEM_HOST_LANE=${HUMEM_HOST_LANE:-} (this kit runs on the bulk lane only; DATAKIT_LOCAL=1 for a laptop test)" | tee "$R/REFUSED.txt" >&2; exit 2; fi
    if [ -z "$cpus" ] || [ "$(expand "$allowed")" != "$(expand "$cpus")" ]; then
        printf 'refused: Cpus_allowed_list=%s HUMEM_HOST_CPUS=%s HUMEM_HOST_LANE=%s; the job must run confined to its lane\n' "$allowed" "$cpus" "${HUMEM_HOST_LANE:-}" | tee "$R/REFUSED.txt" >&2
        exit 5
    fi
fi
ncpu="$(expand "$allowed" | wc -w)"
W="${DK_WORKERS:-$(( ncpu < 6 ? ncpu : 6 ))}"
NICE="${DK_NICE:-0}"
{
    printf 'started %s\nhost %s\nkernel %s\nlabel %s\nnproc %s\nCpus_allowed_list %s\nworkers %s\nnice %s\n' "$(date -Is)" "$(hostname)" "$(uname -srm)" "$OUT" "$(nproc)" "$allowed" "$W" "$(nice)"
    printf 'HUMEM_HOST_LANE=%s HUMEM_HOST_CPUS=%s HUMEM_HOST_LANE_CLASS=%s HUMEM_HOST_MEMORY_GB=%s\n' "${HUMEM_HOST_LANE:-}" "$cpus" "${HUMEM_HOST_LANE_CLASS:-}" "${HUMEM_HOST_MEMORY_GB:-}"
    grep -E 'MemTotal|MemAvailable' /proc/meminfo
    df -h "$R" | tail -1
    printf 'kit sums:\n'
    cat SHA256SUMS
} >"$R/env.txt"
PY=(uv run --no-project --quiet --python 3.12)
PYD=(uv run --no-project --quiet --python 3.12 --with "duckdb==$TPCH_DUCKDB")
PYFLAGS=(python -s -E)
GIB=1000000000
rc=0
: >"$R/run.log"
run() { nice -n "$NICE" "$@" 2>&1 | tee -a "$R/run.log" || rc=${PIPESTATUS[0]}; }
case "$OUT" in
tpch-smoke)
    D="$R/data"; rm -rf "$D"
    run "${PYD[@]}" "${PYFLAGS[@]}" tpch_kit.py gen --root "$D" --out "$R" --scale 0.01 --updates 2 --procs "$W" --bindings 2 --seed "$TPCH_BIND_SEED"
    [ "$rc" = 0 ] && run "${PYD[@]}" "${PYFLAGS[@]}" tpch_kit.py answers --root "$D" --out "$R/answers-run" --memory-gb "$TPCH_ANSWER_MEMORY_GB"
    ;;
tpch-sf1)
    run "${PY[@]}" "${PYFLAGS[@]}" tpch_kit.py verify1 --root "$TPCH_SF1_ROOT" --out "$R"
    ;;
tpch-sf1-answers)
    run "${PYD[@]}" "${PYFLAGS[@]}" tpch_kit.py answers --root "$TPCH_SF1_ROOT" --out "$R" --kit-answers "$TPCH_SF1_ROOT/answers" --memory-gb "$TPCH_ANSWER_MEMORY_GB"
    ;;
tpch-sf10)
    xargs=()
    if [ -f "$TPCH_PARQUET_DIR/${TPCH_PARQUET_PREFIX}_lineitem.parquet" ]; then xargs=(--crosscheck-dir "$TPCH_PARQUET_DIR" --crosscheck-prefix "$TPCH_PARQUET_PREFIX" --memory-gb "$TPCH_ANSWER_MEMORY_GB"); fi
    run "${PYD[@]}" "${PYFLAGS[@]}" tpch_kit.py gen --root "$TPCH_SF10_ROOT" --out "$R" --scale 10 --updates "$TPCH_UPDATE_SETS" --procs "$W" --bindings "$TPCH_BIND_PER_QUERY" --seed "$TPCH_BIND_SEED" "${xargs[@]}"
    ;;
tpch-sf10-answers)
    [ -f "$TPCH_SF10_ROOT/data/lineitem.tbl" ] || { echo "no SF10 data at $TPCH_SF10_ROOT (run tpch-sf10 first)" >&2; exit 4; }
    run "${PYD[@]}" "${PYFLAGS[@]}" tpch_kit.py answers --root "$TPCH_SF10_ROOT" --out "$R" --memory-gb "$TPCH_ANSWER_MEMORY_GB"
    ;;
tpch-xcheck2)
    [ -f "$TPCH_SF10_ROOT/data/lineitem.tbl" ] || { echo "no SF10 data at $TPCH_SF10_ROOT (run tpch-sf10 first)" >&2; exit 4; }
    run "${PYD[@]}" "${PYFLAGS[@]}" tpch_kit.py colcheck --pair "$TPCH_SF1_ROOT:sf1" --pair "$TPCH_SF10_ROOT:sf10" --parquet-dir "$TPCH_PARQUET_DIR" --out "$R" --memory-gb "$TPCH_ANSWER_MEMORY_GB"
    ;;
tpcc-smoke | tpcc-small | tpcc-large)
    case "$OUT" in tpcc-smoke) WH=1; D="$R/data" ;; tpcc-small) WH="$TPCC_SMALL_WAREHOUSES"; D="$TPCC_ROOT_BASE/small-w$WH-20261204" ;; tpcc-large) WH="$TPCC_LARGE_WAREHOUSES"; D="$TPCC_ROOT_BASE/large-w$WH-20261204" ;; esac
    mkdir -p "$(dirname "$D")"
    "${PY[@]}" "${PYFLAGS[@]}" -c "import common,sys; common.need_free(sys.argv[1], int(sys.argv[2]), 2.0)" "$(dirname "$D")" "$(( WH * 80000000 + 10000000 ))" 2>&1 | tee -a "$R/run.log" || { echo "FINAL FAIL disk precondition" | tee -a "$R/run.log"; exit 4; }
    run "${PY[@]}" "${PYFLAGS[@]}" tpcc_gen.py --out "$D" --warehouses "$WH" --seed "$TPCC_SEED" --workers "$W" --manifest "$R/tpcc_manifest.json"
    if [ "$rc" = 0 ]; then
        run "${PY[@]}" "${PYFLAGS[@]}" tpcc_check.py --dir "$D" --manifest "$R/tpcc_manifest.json" --out "$R/tpcc_check.json"
    else
        echo "FINAL FAIL tpcc_gen.py exited $rc" | tee -a "$R/run.log"
    fi
    ;;
tsbs-smoke | tsbs-small | tsbs-small2 | tsbs-large)
    SZ="${OUT#tsbs-}"; SZ="${SZ%2}"  # tsbs-small2 is a rerun of small
    case "$SZ" in smoke) D="$R/data"; EST=$(( 1 * GIB )) ;; small) D="$TSBS_ROOT_BASE/small-s$TSBS_SMALL_SCALE-20261204"; EST=$(( 2 * GIB )) ;; large) D="$TSBS_ROOT_BASE/large-s$TSBS_LARGE_SCALE-20261204"; EST=$(( 14 * GIB )) ;; esac
    mkdir -p "$WORK_ROOT"
    run "${PY[@]}" "${PYFLAGS[@]}" tsbs_kit.py --size "$SZ" --root "$D" --out "$R" --work "$WORK_ROOT/tsbs-work" --est-bytes "$EST"
    ;;
esac
if ! tail -n 1 "$R/run.log" | grep -q '^FINAL '; then echo "FINAL FAIL the stage exited $rc without a verdict" | tee -a "$R/run.log"; [ "$rc" != 0 ] || rc=4; fi
# the verdict line must be the last line of run.log and of stdout
tail -n 1 "$R/run.log" | grep -q 'FINAL PASS' || { [ "$rc" != 0 ] || rc=4; }
exit "$rc"
