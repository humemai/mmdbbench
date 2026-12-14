#!/usr/bin/env bash
# The E-core neighbour check on the LAPTOP (humemai/mmdbbench#378, #618) ONE whole-host claim (cpu all). The Worker starts it as `bash ./run_ab.sh` with OUT=<label>,
# HUMEM_HOST_CPU, HUMEM_HOST_MEMORY_GB and HUMEM_HOST_CPUS. Read README.md first: the rules are registered there.
#   OUT=en     setup (harness at HARNESS_SHA, traces, load, qualify; untimed), then 18 blocks (QUIET, LOADED_E, LOADED_LPE, ABCCBA repeated), then the analysis
#   OUT=smoke  the same under ~/build-scratch, tiny data, 1 copy, 2 blocks per arm; OUT=probe: real small profile, 1 copy, 2 blocks per arm; never data (run through nice and a systemd scope, see README)
# Last line of $OUT/run.log: FINAL PASS $OUT or FINAL FAIL $OUT rc=N. FINAL PASS means the run finished; the verdict is in $OUT/verdict.md.
set -euo pipefail
cd "$(dirname "$0")"
HERE=$(pwd)
OUT="${OUT:?OUT is the label: en, smoke or probe}"
case "$OUT" in
  smoke)      # tiny profile, 1 copy, 1 block pair per arm: shows rows are scored and verdict.md is written; the foreign bound is off (64) because a 0.3 s cell is mostly start-up and the laptop is shared
    export WORK_ROOT="${WORK_ROOT:-$HOME/build-scratch/e-neighbour-laptop-smoke}" KV_PROFILE="${KV_PROFILE:-smoke}" HARNESS_URL="${HARNESS_URL:-$HOME/repos/humemai/mmdbbench}"
    export N_COPIES="${N_COPIES:-1}" COPY_SETS="${COPY_SETS:-0}" BLOCKS_PER_ARM="${BLOCKS_PER_ARM:-2}" NB_WARMUP_S="${NB_WARMUP_S:-3}" BLOCK_GAP_S="${BLOCK_GAP_S:-3}" NB_BUSY_MIN="${NB_BUSY_MIN:-0.01}" NB_MEM_MAX_MB="${NB_MEM_MAX_MB:-1024}" FOREIGN_CORES_MAX="${FOREIGN_CORES_MAX:-64}" QUIET_BUSY_MAX="${QUIET_BUSY_MAX:-1}" ;;
  probe)      # real small profile, 1 copy, 2 blocks per arm, real timings (rest 20 s): measures the block time for est_hours and whether the 1-client cell is CPU bound; never data; the foreign bound is off, the figures are recorded
    export WORK_ROOT="${WORK_ROOT:-$HOME/build-scratch/e-neighbour-laptop-probe}" HARNESS_URL="${HARNESS_URL:-$HOME/repos/humemai/mmdbbench}"
    export N_COPIES="${N_COPIES:-1}" COPY_SETS="${COPY_SETS:-0}" BLOCKS_PER_ARM="${BLOCKS_PER_ARM:-2}" NB_MEM_MAX_MB="${NB_MEM_MAX_MB:-1024}" FOREIGN_CORES_MAX="${FOREIGN_CORES_MAX:-64}" ;;
  en) ;;
  *) echo "unknown OUT=$OUT" >&2; exit 2 ;;
esac
export PATH="$HOME/.local/bin:$PATH"
sha256sum --quiet -c SHA256SUMS || { echo "the files differ from SHA256SUMS: rebuild the folder, never edit it" >&2; exit 2; }
set -a; . ./config.env; set +a
mkdir -p "$OUT" "$WORK_ROOT"
LOG="$OUT/run.log"
exec >>"$LOG" 2>&1
set +e
(
set -euo pipefail
echo "== e-neighbour $OUT $(date -u +%FT%TZ) host $(hostname) cpus $HUMEM_HOST_CPUS cpu ${HUMEM_HOST_CPU:-none} memory_gb ${HUMEM_HOST_MEMORY_GB:-none}"
# 1. the harness at the pinned commit
if [ ! -d "$HARNESS/.git" ]; then git clone --quiet "$HARNESS_URL" "$HARNESS"; fi
git -C "$HARNESS" cat-file -e "$HARNESS_SHA^{commit}" 2>/dev/null || git -C "$HARNESS" fetch --quiet origin
git -C "$HARNESS" checkout --quiet "$HARNESS_SHA"
[ "$(git -C "$HARNESS" rev-parse HEAD)" = "$HARNESS_SHA" ] || { echo "harness is not at $HARNESS_SHA" >&2; exit 2; }
export KV_CLI="$HARNESS/experiments/key_value_lane/key_value_cli.py"
export KV_DATA="$WORK_ROOT/data" KV_WORK="$WORK_ROOT/work" STUDY_WORK="$WORK_ROOT/study" KV_MEM_GB DUCKDB_PIN
mkdir -p "$KV_DATA" "$KV_WORK" "$STUDY_WORK"
cli() { uv run --no-project python -I "$KV_CLI" "$@"; }
COMMON=(--data-root "$KV_DATA" --work "$KV_WORK" --mem-gb "$KV_MEM_GB" --cpus "$HUMEM_HOST_CPUS" --clients "$CELL_CLIENTS")
# 2. untimed setup (before the first block): traces, SQLite load, integrity, forms
if [ -f "$KV_DATA/inputs.json" ] && cli check-data "${COMMON[@]}" >/dev/null 2>&1; then echo "inputs present and checked"; else cli make-inputs --data-root "$KV_DATA" --profile "$KV_PROFILE"; cli check-data "${COMMON[@]}"; fi
[ -f "$KV_WORK/params.json" ] || cli prepare "${COMMON[@]}"
[ -f "$KV_WORK/store/$CELL_BACKEND/load.json" ] || cli load "${COMMON[@]}" --backend "$CELL_BACKEND"
cli integrity "${COMMON[@]}" --backend "$CELL_BACKEND"
[ -f "$KV_WORK/forms_$CELL_BACKEND.json" ] || cli qualify "${COMMON[@]}" --backend "$CELL_BACKEND"
# the neighbour needs the DuckDB package: fail now, not as a skipped load inside a block
uv run --no-project --with "duckdb==$DUCKDB_PIN" python -I -c "import duckdb; print('duckdb', duckdb.__version__)"
export CELL_JSON="{\"backend\": \"$CELL_BACKEND\", \"lane\": \"key_value\", \"scale\": \"ycsb_$KV_PROFILE\", \"workload\": \"$CELL_WORKLOAD\", \"durability_class\": \"-\"}"
echo "cell $CELL_JSON"
# 3. the timed part: this process starts the copies and the neighbour itself
uv run --no-project python -I "$HERE/e_neighbour.py" selftest
uv run --no-project python -I "$HERE/e_neighbour.py" plan
uv run --no-project python -I "$HERE/e_neighbour.py" run
uv run --no-project python -I "$HERE/e_neighbour.py" analyze
)
rc=$?
cp -f "$WORK_ROOT"/study/blocks.json "$WORK_ROOT"/study/blocks.jsonl "$WORK_ROOT"/study/verdict.json "$WORK_ROOT"/study/verdict.md "$OUT"/ 2>/dev/null || true
cp -f "$WORK_ROOT"/work/params.json "$OUT"/ 2>/dev/null || true
mkdir -p "$OUT/nb-logs" && cp -f "$WORK_ROOT"/study/logs/nb-* "$OUT/nb-logs/" 2>/dev/null || true
if [ "$rc" -eq 0 ]; then echo "FINAL PASS $OUT"; else echo "FINAL FAIL $OUT rc=$rc"; fi
exit "$rc"
