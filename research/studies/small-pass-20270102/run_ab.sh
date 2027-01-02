#!/usr/bin/env bash
# The small-size run of MMDBBench (humemai/mmdbbench#794, #1065): ONE shared queue over every lane and suite (experiments/mixed_pass.py), every cell until it has 3 valid runs.
# The queue has two parts, both with two physical cores per test and four tests at once: the tests without a client count (`one`), then the tests with 1, 2, and 4 clients (`clients`).
# The rules are in README.txt, the claims in claims.tsv. The Worker starts it as `bash ./run_ab.sh` with OUT=<label>, one claim per label.
# The workers follow from the cores of the claim (experiments/worker_sets.py). The memory budget follows from the host's memory (config.env, QUEUE_BUDGET_GB).
# Labels:
#   setup             clone the harness at HARNESS_SHA (detached), check disk and docker, pull each pinned image that is missing (by digest), build the two local images
#   envs              build the two Python environments, the driver one (arcadedb-jvm) and the native one (arcadedb), and assert the engine behind each. Only this label writes them
#   smoke             every lane and suite at the smallest scale for every engine, TPC-C with one warehouse; smoke_check.py asserts scored rows for EVERY engine
#   smoke-vector      the vector lane of `smoke` again, after a smoke that failed there; the rows of the other lanes stay, and smoke_check.py asserts all of them
#   graph-inputs      check the LDBC and LSQB archives against datasets/manifest.json, unpack them, and make and check the four graph data roots
#   <lane>-prep       table, document, text, cross_model: the lane's inputs, check and prepare, once, before its data labels (table: also DuckDB, the reference of the other
#                     engines' ratio and average columns, and the TPC-C data)
#   loads             every load of every database and dataset, 3 times each, on the booked host through the shared queue (experiments/load_queue.py); whole host, nothing beside it.
#                     A stopped one goes on where it was. The published load time and load memory are the medians; the store of the last load is what the tests copy
#   <lane>-data[-<group>]  check the loaded stores of the engines of one lane or group, once each, after `loads`; the groups are arcadedb, arcadedb-embedded, arcadedb-server,
#                     surrealdb, rest. An engine that has ended is not checked again when the label is queued again (lifecycle has no load: its inputs and check); one that fails is listed in results/<label>/failed.tsv, the others are still loaded, and the label fails
#   sample-check      after text-data-rest, once, untimed: SQLite scores the T02 sample and every judged question side by side; the results page needs the file (#857)
#   answers           after every data label: the SHA-256 of every file of expected answers, to commit beside this kit before the first timed run
#   audit             each database with the mixed pass quota on two and on all performance cores (#975)
#   vector-prep       the vector lane's data root: check the SIFT and Cohere files, link them, and make the exact cosine answers of the three Cohere tests
#   vector-plan       the vector lane's schedule-three.json
#   vector-build      one built store per vector database and dataset (VEC_STORES), whole host, nothing beside it, under a cell's memory limit and CPU quota, for the tests with 1, 2, and 4 clients; a store that is there is not built again
#   dry-run           each lane's `plan`, then every cell with its estimated hours and memory (dry_run.py); nothing starts
#   mixed-calibrate   each lane's `plan` (peak fallback, first calibration cap), then `mixed_pass.py calibrate`: the cells without a peak, once each, never as data
#   mixed-plan        the merged queue of each part, written, nothing timed
#   mixed-balance     prints the balance of the two queues (the operator reads it)
#   mixed-par         plan and parallel of every cell without a client count; whole host
#   mixed-par-clients  plan and parallel of every cell with 1, 2, or 4 clients, after mixed-par; then analyze of the whole pass; whole host
# Exit: 0 PASS, 1 a step failed, 2 usage or SHA256SUMS differ, 4 precondition (disk, docker, missing data). PAR_LOCAL=1 skips the SHA and pin checks (a laptop smoke or dry run, never a result).
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"
export PATH="$HOME/.local/bin:$PATH"
OUT="${OUT:-}"
[ -n "$OUT" ] || { echo "OUT is a label: see the head of run_ab.sh" >&2; exit 2; }
[ "${PAR_LOCAL:-0}" = 1 ] || sha256sum --quiet -c SHA256SUMS || { echo "the files differ from SHA256SUMS: copy the kit again, never edit it" >&2; exit 2; }
set -a
# shellcheck source=config.env
. "${PAR_CONFIG:-$HERE/config.env}"
set +a
case "$WORK_ROOT" in /tmp/* | /dev/shm/*) echo "refused: WORK_ROOT $WORK_ROOT is RAM" >&2; exit 2 ;; esac
# every row carries the harness commit (#878): the harness folder on a host may be a copy without .git, so the commit is given by env in every phase
if [ "${PAR_LOCAL:-0}" = 1 ]; then MMDB_HARNESS_COMMIT="$(git -C "$HARNESS" rev-parse HEAD 2> /dev/null || echo local)"; else MMDB_HARNESS_COMMIT="$HARNESS_SHA"; fi
export MMDB_HARNESS_COMMIT
R="${LOAD_RESULTS:-$HERE/results/$OUT}"
mkdir -p "$R" "$WORK_ROOT"
free_gb() { df -P --block-size=1G "${1:-$WORK_ROOT}" | awk 'NR==2 {print $4}'; }
# check_disk <GB the work folder needs> <GB docker's data root needs>: on one filesystem it needs the first figure plus the third argument (default: the second figure)
check_disk() {
    local root w d both="${3:-$2}"
    root="$(docker info --format '{{.DockerRootDir}}')" && [ -n "$root" ] || { echo "disk: docker does not name its data root"; return 4; }
    w="$(free_gb "$WORK_ROOT")" && d="$(free_gb "$root")" && [ -n "$w" ] && [ -n "$d" ] || { echo "disk: cannot read the free space of $WORK_ROOT or $root"; return 4; }
    echo "disk: work folder $WORK_ROOT has $w GB free, docker's data root $root has $d GB free"
    if [ "$(stat -c %d "$WORK_ROOT")" = "$(stat -c %d "$root")" ]; then
        [ "$w" -ge "$(($1 + both))" ] || { echo "disk: SHORT: the one filesystem of the work folder and docker's data root has $w GB free, the kit needs $1 + $both GB"; return 4; }
        return 0
    fi
    local rc=0
    [ "$w" -ge "$1" ] || { echo "disk: SHORT: the work folder ($WORK_ROOT) has $w GB free, the kit needs $1 GB"; rc=4; }
    [ "$d" -ge "$2" ] || { echo "disk: SHORT: docker's data root ($root) has $d GB free, the kit needs $2 GB"; rc=4; }
    return "$rc"
}
# the cpus of the one-client workers, from the cores of the claim
worker_cpus() {
    WORKER_CPUS="$(uv run --no-project python -I -c 'import sys
sys.path.insert(0, sys.argv[1])
import worker_sets as w
n = w.MIXED_ONE_CLIENT_CORES  # the same for the tests with a client count (CLIENT_COUNT_CORES)
layout = w.worker_sets(n)
print(w.describe(n, *layout), file=sys.stderr)
print(w.sq.format_cpus(layout[2]))' "$(EXP)")" || return 4
    cpus="${HUMEM_HOST_CPUS:-$WORKER_CPUS}"
}
pinned_harness() {
    local head_sha
    head_sha="$(git -C "$HARNESS" rev-parse HEAD 2> /dev/null || true)"
    if [ "${PAR_LOCAL:-0}" = 1 ]; then echo "harness (local) $head_sha"; worker_cpus; return; fi
    [ "$head_sha" = "$HARNESS_SHA" ] || { echo "refused: harness $HARNESS is at '$head_sha', pinned $HARNESS_SHA (run OUT=setup first)" | tee "$R/REFUSED.txt" >&2; return 2; }
    [ -z "$(git -C "$HARNESS" status --porcelain --untracked-files=no)" ] || { echo "refused: harness checkout has local edits" | tee "$R/REFUSED.txt" >&2; return 2; }
    echo "harness $head_sha"
    worker_cpus
}
need_shape() {
    : "${QUEUE_BUDGET_GB:?config.env sets QUEUE_BUDGET_GB}" "${QUEUE_MARGIN_MB:?config.env sets QUEUE_MARGIN_MB}"
}
EXP() { echo "$HARNESS/experiments"; }
# a data label runs its steps under the memory cap of a timed cell, or not at all: asked once, at the start of the label, with the harness's own probe
need_scope() {
    uv run --no-project python -I -c 'import sys
sys.path[:0] = [sys.argv[1], sys.argv[1] + "/table_lanes"]
import table_core
sys.exit(0 if table_core.can_scope() else 4)' "$(EXP)" || { echo "refused: no memory-limited scope can be created here, so $OUT would load without a cap"; return 4; }
}
# The pinned TSBS generator, for the append file of the time series lane (#908): the loaded data is adopted from the data kit, and its next time steps come from
# the same generator. Pins (commit, Go) are that kit's config.env; the lane refuses a longer run that does not start with the loaded file. Sets TSBS_GEN_BIN.
build_tsbs() {
    local w="$WORK_ROOT/tsbs-$TS_TSBS_COMMIT" # a generator built from another commit is never used again
    TSBS_GEN_BIN="$w/bin/tsbs_generate_data"
    [ -x "$TSBS_GEN_BIN" ] && return 0
    # every step is chained with &&: `set -e` does nothing here, because the caller reads the status (`build_tsbs || return 1`)
    (
        . "$HARNESS/research/studies/data-tpc-tsbs-20261204/config.env" &&
            [ "$TSBS_COMMIT" = "$TS_TSBS_COMMIT" ] &&
            rm -rf "$w/go" "$w/tsbs-src" &&
            mkdir -p "$w" &&
            curl -fsSL -o "$w/go.tgz" "$GO_URL" &&
            echo "$GO_SHA256  $w/go.tgz" | sha256sum --quiet -c - &&
            tar -xzf "$w/go.tgz" -C "$w" &&
            git clone -q https://github.com/timescale/tsbs.git "$w/tsbs-src" &&
            git -C "$w/tsbs-src" checkout -q --detach "$TSBS_COMMIT" &&
            cd "$w/tsbs-src" &&
            GOROOT="$w/go" GOPATH="$w/gopath" GOCACHE="$w/gocache" GOTOOLCHAIN=local GOFLAGS=-mod=readonly CGO_ENABLED=0 "$w/go/bin/go" build -trimpath -o "$w/bin/" ./cmd/tsbs_generate_data
    )
}
STUDYQ() { printf -- '--solo-cpus %s --budget-gb %s --margin-mb %s --run-name %s' "$WORKER_CPUS" "${QUEUE_BUDGET_GB:-unset}" "${QUEUE_MARGIN_MB:-unset}" "$RUN"; }
# graph_def <graph lane>: GDATA, GWORK and GBACKS, the data root, work folder and engines of the graph lane's own queries or of one suite
graph_def() {
    case "$1" in
    graph) GDATA=$GL_DATA; GWORK=$GL_WORK; GBACKS=$GL_BACKENDS ;;
    graph_lsqb) GDATA=$LSQB_DATA; GWORK=$LSQB_WORK; GBACKS=$GL_BACKENDS ;;
    graph_snb) GDATA=$SNB_DATA; GWORK=$SNB_WORK; GBACKS=$SNB_BACKENDS ;;
    graph_snb_bi) GDATA=$SNBBI_DATA; GWORK=$SNBBI_WORK; GBACKS=$GL_BACKENDS ;;
    esac
}
# lane_def <lane>: CLI (the lane CLI), WORKF (its work folder), ARGS (the arguments its run_ab.sh gives `parallel`, minus the word), BACKS (its engines)
lane_def() {
    local E m
    E="$(EXP)"; m="--mem-gb $MEM_GB_CELL --cpus ${WORKER_CPUS:-0}"
    case "$1" in
    table) CLI=$E/table_lanes/table_cli.py; WORKF=$TL_WORK; BACKS=$TL_BACKENDS
        ARGS="--data-root $TL_DATA --work $TL_WORK $m --backends $TL_BACKENDS --tpcc $TPCC_WAREHOUSES $(STUDYQ)" ;;
    document) CLI=$E/document_lanes/document_cli.py; WORKF=$DL_WORK; BACKS=$DL_BACKENDS
        ARGS="--data-root $DL_DATA --work $DL_WORK $m --profile $PROFILE --backends $DL_BACKENDS $(STUDYQ)" ;;
    kv) CLI=$E/key_value_lane/key_value_cli.py; WORKF=$KV_WORK; BACKS=$KV_BACKENDS
        ARGS="--data-root $KV_DATA --work $KV_WORK $m --backends $KV_BACKENDS $(STUDYQ)" ;;
    lifecycle) CLI=$E/lifecycle_lane/lifecycle_cli.py; WORKF=$LL_WORK; BACKS=$LL_BACKENDS
        ARGS="--data-root $LL_DATA --work $LL_WORK $m --kills 10 --settle-s 0 --backends $LL_BACKENDS --scale $PROFILE $(STUDYQ)" ;;
    ts) CLI=$E/time_series_lane/time_series_cli.py; WORKF=$TS_WORK; BACKS=$TS_BACKENDS
        ARGS="--data-root $TS_DATA --work $TS_WORK $m --profile $PROFILE --backends $TS_BACKENDS $(STUDYQ)" ;;
    text) CLI=$E/text_search_lane/text_search_cli.py; WORKF=$TX_WORK; BACKS=$TX_BACKENDS
        ARGS="--data-root $TX_DATA --work $TX_WORK $m --profile $PROFILE --backends $TX_BACKENDS --datasets $TX_DATASETS --configs $TX_CONFIGS $(STUDYQ)" ;;
    cross_model) CLI=$E/cross_model_lane/cross_model_cli.py; WORKF=$CM_WORK; BACKS=$CM_BACKENDS
        ARGS="--data-root $CM_DATA --work $CM_WORK $m --backends $CM_BACKENDS $(STUDYQ)" ;;  # the lane has no --profile: the data root says `small`
    graph | graph_lsqb | graph_snb | graph_snb_bi) CLI=$E/graph_lanes/graph_cli.py; graph_def "$1"; WORKF=$GWORK; BACKS=$GBACKS
        ARGS="--data-root $GDATA --work $GWORK $m --profile $PROFILE --backends $GBACKS $(STUDYQ)" ;;
    *) echo "no lane '$1'" >&2; return 2 ;;
    esac
}
require_vector_plan() {
    [ -f "$VEC_DIR/schedule-three.json" ] || { echo "no fixed-three vector schedule: run OUT=vector-plan first"; return 4; }
}
fixed_three() {
    uv run --no-project python -I - "$1" <<'PY'
import json
import sys

with open(sys.argv[1]) as f:
    q = json.load(f)
if set(q["needed"].values()) != {3} or "needed_spread" in q or "spread_limit" in q:
    sys.exit("expected three valid runs per cell without a spread rule, run mixed-calibrate and mixed-plan again")
PY
}
# the two parts of the queue, in the order they run, and the file of each (mixed_pass.queue_path)
PARTS="one clients"
queue_file() { case "$1" in one) echo queue_mixed ;; clients) echo queue_mixed_clients ;; esac; }
# the timed pass runs only the queues `mixed-balance` passed: it wrote their hashes, and `mixed-plan` after it changes them
balance_passed() {
    sha256sum --quiet -c "$WORK_ROOT/queue/balance.passed" > /dev/null 2>&1 || { echo "mixed-balance did not pass these queues: run mixed-plan and mixed-balance first"; return 1; }
}
lane_specs() { # LANE_ARGS: --lane <spec> for every lane of the pass
    LANE_ARGS=()
    local l
    for l in $LANES; do
        if [ "$l" = vector ]; then
            LANE_ARGS+=(--lane "vector=$(EXP)/vector_lane/__main__.py run-plan --schedule $VEC_DIR/schedule-three.json --out-dir $VEC_DIR/run --data-root $VEC_DATA --workdir $VEC_DIR/work --store-root $VEC_STORES --phase queue --run-name $RUN --arcadedb ${JVM_WHEEL##*==}")
        else
            lane_def "$l"; LANE_ARGS+=(--lane "$l=$CLI parallel $ARGS")
        fi
    done
}
# make_env <name> <deps...>: a persistent environment under WORK_ROOT made with the project workflow (`uv init`, `uv add`): the ephemeral `uv run --with` one is removed when it ends, and a cell child needs a path that stays.
# `uv init --bare` writes no .python-version, so `uv python pin` writes it: without one `uv add` takes the newest interpreter of the host
make_env() {
    local name="$1" d="$WORK_ROOT/env-$1" pk=() x; shift
    for x in "$@"; do [ "$x" = --with ] || pk+=("$x"); done  # `mixed_pass.py deps` prints `--with <spec>` pairs
    mkdir -p "$d"
    (cd "$d" && { [ -e pyproject.toml ] || uv init --bare --name "mmdb-env-$name" --python 3.12 > /dev/null; } && uv python pin --quiet 3.12 > /dev/null && uv add --quiet "${pk[@]}" > /dev/null) || return 1
    [ -x "$d/.venv/bin/python" ] || return 1
    "$d/.venv/bin/python" -I -c 'import sys; sys.exit(sys.version_info[:2] != (3, 12))' || { echo "$d/.venv is not Python 3.12" >&2; return 1; }
    echo "$d/.venv/bin/python"
}
# the two environments: DEPS is the union of the lanes' --with packages with the JVM wheel (the driver and every JVM or non-ArcadeDB cell); NDEPS is the same with the native wheel
build_envs() {
    lane_specs
    mapfile -t DEPS < <(uv run --no-project python -I "$(EXP)/mixed_pass.py" deps "${LANE_ARGS[@]}")
    [ "${#DEPS[@]}" -gt 0 ] || { echo "deps printed nothing"; return 1; }
    printf '%s\n' "${DEPS[@]}" | grep -qx -- "$JVM_WHEEL" || { echo "the driver environment has no $JVM_WHEEL: a lane wrapper pins another ArcadeDB wheel"; return 1; }
    NDEPS=(); local d
    for d in "${DEPS[@]}"; do if [ "$d" = "$JVM_WHEEL" ]; then NDEPS+=("$NATIVE_WHEEL"); else NDEPS+=("$d"); fi; done
    rm -f "$WORK_ROOT/envs.built"
    make_env jvm "${DEPS[@]}" > /dev/null || return 1
    make_env native "${NDEPS[@]}" > /dev/null || return 1
    use_envs built || return 1
    python_note >> "$R/env.txt"
    printf '%s\n' "$MMDB_HARNESS_COMMIT" > "$WORK_ROOT/envs.built"
}
# Load markers can come from either of the two preparation commits named in config.env.
kept() {
    local c; c="$(cat "$1" 2> /dev/null)"
    [ -n "$c" ] && { [ "$c" = "$MMDB_HARNESS_COMMIT" ] || [ "$c" = "$LOADS_SHA" ] || [ "$c" = "${RECHECK_SHA:-}" ]; }
}
# use_envs [built]: the two environments as `envs` left them, checked, never written
use_envs() {
    [ "${1:-}" = built ] || kept "$WORK_ROOT/envs.built" || { echo "no environments of this harness commit: run OUT=envs first"; return 4; }
    JVM_PY="$WORK_ROOT/env-jvm/.venv/bin/python"; NATIVE_PY="$WORK_ROOT/env-native/.venv/bin/python"
    MX=("$JVM_PY" -I "$(EXP)/mixed_pass.py")
    local jb nb
    jb="$("$JVM_PY" -I -c 'import arcadedb; print(arcadedb.__backend__)')"; nb="$("$NATIVE_PY" -I -c 'import arcadedb; print(arcadedb.__backend__)')"
    echo "driver environment $JVM_PY: arcadedb backend $jb; native environment $NATIVE_PY: arcadedb backend $nb"
    [ "$jb" = jvm ] && [ "$nb" = native ] || { echo "an environment holds the wrong ArcadeDB build"; return 1; }
    MMDB_CHILD_PYTHON="$(uv run --no-project python -I -c 'import json, sys; print(json.dumps({b: sys.argv[1] for b in sys.argv[2].split(",")}))' "$NATIVE_PY" "$NATIVE_EMBEDDED_BACKENDS")"
    export MMDB_CHILD_PYTHON
    echo "MMDB_CHILD_PYTHON $MMDB_CHILD_PYTHON"
}
lane_plan() {
    lane_def "$1"
    local w extra=(--needed 3 --peak-fallback-gb "$FALLBACK_GB")
    case " $FIRST_CAP_LANES " in *" $1 "*) extra+=(--calibration-first-gb "$QUEUE_CALIBRATION_FIRST_GB") ;; esac
    mapfile -t w < <(uv run --no-project python -I "$(EXP)/mixed_pass.py" deps --lane "$1=$CLI parallel $ARGS") || return $?
    echo "plan $1 (${extra[*]})"
    # shellcheck disable=SC2086
    uv run --no-project "${w[@]}" python -I "$CLI" plan $ARGS "${extra[@]}" || return $?
}
# the NQ folder of the text lane: links to the published files and to the converted vectors of the hybrid class (T08), whose hashes are checked first
link_nq() {
    local d="$TX_DATA/nq" f
    for f in corpus.jsonl queries.jsonl qrels; do [ -e "$TX_BEIR_NQ/$f" ] || { echo "no $TX_BEIR_NQ/$f"; return 4; }; done
    [ -L "$d" ] && rm "$d"  # an older kit linked the whole folder, without vectors
    mkdir -p "$d"
    printf '%s  %s\n' "$TX_NQ_CORPUS_F32_SHA256" "$TX_NQ_VECTORS/corpus.f32" "$TX_NQ_QUERIES_F32_SHA256" "$TX_NQ_VECTORS/queries.f32" | sha256sum --quiet -c - || { echo "the NQ vectors in $TX_NQ_VECTORS are missing or differ (#887)"; return 4; }
    for f in "$TX_BEIR_NQ/corpus.jsonl" "$TX_BEIR_NQ/queries.jsonl" "$TX_BEIR_NQ/qrels" "$TX_NQ_VECTORS"; do ln -sfn "$f" "$d/$(basename "$f")"; done
}
# the passages of the T08 store as `prepare` recorded them (params.json) are the pinned ones (#887)
check_t08_set() {
    uv run --no-project python -I -c 'import json, sys
h = json.load(open(sys.argv[1]))["datasets"]["nq"].get("hybrid") or {}
got = (str(h.get("passages")), h.get("ids_sha256"))
sys.exit(0 if got == tuple(sys.argv[2:4]) else f"the T08 passage set is {got}, the kit pins {tuple(sys.argv[2:4])} (#887)")' \
        "$TX_WORK/params.json" "$TX_T08_PASSAGES" "$TX_T08_IDS_SHA256"
}
# the arms of a lane that run on the native wheel (the lane's own names for them), comma separated
native_names() { case "$1" in kv) echo arcadedb ;; vector) echo arcadedb_native ;; graph*) echo arcadedb_embedded_native,arcadedb_embedded_native_nogav ;; *) echo arcadedb_embedded_native ;; esac; }
non_native() { local b out=() n; n=",$(native_names "$2"),"; for b in ${1//,/ }; do case "$n" in *",$b,"*) ;; *) out+=("$b") ;; esac; done; (IFS=,; echo "${out[*]}"); }
# lane_cli_native <lane> args...: the lane CLI in the native environment
lane_cli_native() { local l="$1"; shift; lane_def "$l"; "$NATIVE_PY" -I "$CLI" "$@"; }
# native_text_load / native_text_check <engine> <common arguments>: the phases `load` and `qualify` of the text lane's own run_ab.sh, every dataset in every configuration, for the native arm
native_text_load() {
    local b="$1" d g; shift
    for d in ${TX_DATASETS//,/ }; do for g in ${TX_CONFIGS//,/ }; do
        local sel=(--backend "$b" --dataset "$d" --config "$g")
        lane_cli_native text load "$@" "${sel[@]}" || return 1
        [ "$d" != nq ] || lane_cli_native text load "$@" "${sel[@]}" --vectors || return 1 # the hybrid store (T08)
    done; done
}
native_text_check() {
    local b="$1" d g v; shift
    for d in ${TX_DATASETS//,/ }; do for g in ${TX_CONFIGS//,/ }; do for v in qualify capabilities durability; do
        lane_cli_native text "$v" "$@" --backend "$b" --dataset "$d" --config "$g" || return 1
    done; done; done
}
# --- the untimed steps of one engine, shared by the loads and the data labels ---
# lane_env <lane> <engine>: X is the environment of the lane's run_ab.sh, with this engine as the one that runs
lane_env() {
    local l="$1" b="$2" d c
    case "$l" in
    table) X=(env TL_DATA="$TL_DATA" TL_WORK="$TL_WORK" TL_RUN="$RUN" TL_MEM_GB="$MEM_GB_UNTIMED" TL_BACKENDS="$b") ;;
    document) X=(env DL_KIT="$DL_KIT_SRC" DL_DATA="$DL_DATA" DL_WORK="$DL_WORK" DL_RUN="$RUN" DL_K="$DL_K" DL_PROFILE="$PROFILE" DL_MEM_GB="$MEM_GB_UNTIMED" DL_BACKENDS="$b" DL_REAL="$b") ;;
    kv) c="$KV_ARCADE_PACKAGE"; [ "$b" != arcadedb ] || c="$NATIVE_WHEEL"
        X=(env KV_DATA="$KV_DATA" KV_WORK="$KV_WORK" KV_RUN="$RUN" KV_PROFILE="$PROFILE" KV_MEM_GB="$MEM_GB_UNTIMED" KV_BACKENDS="$KV_BACKENDS" KV_REAL="$b" KV_ARCADE_PACKAGE="$c") ;;
    ts) X=(env TS_DATA="$TS_DATA" TS_WORK="$TS_WORK" TS_RUN="$RUN" TS_PROFILE="$PROFILE" TS_MEM_GB="$MEM_GB_UNTIMED" TS_BACKENDS="$TS_BACKENDS" TS_REAL="$b") ;;
    text) IFS=. read -r b d c _ <<< "$2"
        X=(env TX_DATA="$TX_DATA" TX_WORK="$TX_WORK" TX_RUN="$RUN" TX_PROFILE="$PROFILE" TX_MEM_GB="$MEM_GB_TEXT" TX_BACKENDS="$TX_BACKENDS" TX_REAL="$b" TX_CONFIGS="${d:-$TX_CONFIGS}" TX_DATASETS="${c:-$TX_DATASETS}") ;;
    cross_model) X=(env CM_DATA="$CM_DATA" CM_WORK="$CM_WORK" CM_RUN="$RUN" CM_MEM_GB="$MEM_GB_CM_UNTIMED" HUMEM_HOST_CPUS="$cpus" CM_BACKENDS="$b" CM_REAL="$b") ;;
    graph | graph_lsqb | graph_snb | graph_snb_bi) graph_def "$l"
        X=(env GL_DATA="$GDATA" GL_WORK="$GWORK" GL_RUN="$RUN" GL_PROFILE="$PROFILE" GL_MEM_GB="$MEM_GB_GRAPH_UNTIMED" GL_BACKENDS="$b" GL_REAL="$b") ;;
    *) echo "no untimed step for lane '$l'"; return 1 ;;
    esac
}
# lane_common <lane>: C is --data-root, --work, --mem-gb, --cpus and --profile of the direct commands (the native arm and TPC-C)
lane_common() {
    local d w m="$MEM_GB_UNTIMED"
    case "$1" in
    table) d="$TL_DATA"; w="$TL_WORK" ;;
    document) d="$DL_DATA"; w="$DL_WORK" ;;
    ts) d="$TS_DATA"; w="$TS_WORK" ;;
    text) d="$TX_DATA"; w="$TX_WORK" ;;
    cross_model) d="$CM_DATA"; w="$CM_WORK"; m="$MEM_GB_CM_UNTIMED" ;;
    graph | graph_lsqb | graph_snb | graph_snb_bi) graph_def "$1"; d="$GDATA"; w="$GWORK"; m="$MEM_GB_GRAPH_UNTIMED" ;;
    *) echo "no direct command for lane '$1'"; return 1 ;;
    esac
    C=(--data-root "$d" --work "$w" --mem-gb "$m" --cpus "$cpus")
    case "$1" in table | cross_model) ;; *) C+=(--profile "$PROFILE") ;; esac
}
# a query over its cap ends the table lane's check with exit 3, and the next start goes on with the next query (table_lanes/run_ab.sh, qualify_one)
again_on_3() {
    local rc n
    for n in {0..22}; do
        rc=0; MMDB_STEP_RESTART=$n "$@" || rc=$?
        [ "$rc" = 3 ] || return "$rc"
        echo "a query passed the cap and is recorded; going on with the next query"
    done
    return 3
}
# lane_cli <lane> <engine> <verb> [args]: one command of the lane CLI through the `cli` function and the COMMON arguments of the lane's own run_ab.sh
lane_cli() {
    local l="$1" b="$2" verb="$3"; shift 3
    local X
    lane_env "$l" "$b" || return 1
    lane_def "$l" || return 1
    "${X[@]}" CLI="$CLI" bash -c 'set -euo pipefail
        [ ! -f "$(dirname "$1")/../humemdb.env" ] || . "$(dirname "$1")/../humemdb.env"
        src="$(grep -E "^(CPUS|PROFILE|CLIENTS|WORKLOADS|COMMON)=|^cli\(\) " "$1")"; eval "$src"; shift
        verb="$1"; shift; cli "$verb" "${COMMON[@]}" "$@"' lane_cli "$(dirname "$CLI")/run_ab.sh" "$verb" "$@"
}
# untimed <kind> <lane> ... : `load <lane> <name>`, `followup <lane> <engine>`, `check <lane> <step> <name>`. A name is the engine; in the text lane also
# <engine>.<config>.<dataset>[.vec]; a TPC-C store of the table lane is <engine>.tpcc_small
untimed() {
    local kind="$1" l="$2" step="" name b cfg="" ds="" vec="" E C X sel=() tp=()
    E="$(EXP)"
    if [ "$kind" = check ]; then step="$3"; name="$4"; else name="$3"; fi
    b="$name"
    if [ "$l" = table ] && [[ "$name" == *.tpcc_* ]]; then b="${name%.tpcc_*}"; tp=(--tpcc "$TPCC_WAREHOUSES"); fi
    if [ "$l" = text ]; then
        IFS=. read -r b cfg ds vec <<< "$name"
        [ -z "$cfg" ] || sel=(--dataset "$ds" --config "$cfg")
    fi
    echo "== $kind $l $name $step"
    # the native embedded arm runs in the native environment, and TPC-C has no phase in the lane's run_ab.sh: both are started directly
    if [[ "$b" == arcadedb_embedded_native* ]] || [ "${#tp[@]}" -gt 0 ]; then
        lane_common "$l" || return 1
        lane_def "$l" || return 1
        local py="$JVM_PY"; [[ "$b" != arcadedb_embedded_native* ]] || py="$NATIVE_PY"
        local at=("$py" -I "$CLI")
        if [ "$l" = text ] && [ -z "$cfg" ]; then
            [ "$kind" = load ] && { native_text_load "$b" "${C[@]}"; return $?; }
            native_text_check "$b" "${C[@]}"; return $?
        fi
        case "$kind" in
        load) if [ -n "$vec" ]; then "${at[@]}" load "${C[@]}" --backend "$b" "${sel[@]}" --vectors; else "${at[@]}" load "${C[@]}" --backend "$b" "${sel[@]}" "${tp[@]}"; fi ;;
        followup) again_on_3 "${at[@]}" qualify "${C[@]}" --backend "$b" "${sel[@]}" || return $?
            case "$l" in document | text) "${at[@]}" capabilities "${C[@]}" --backend "$b" "${sel[@]}" || return $? ;; esac
            [ "$l" != text ] || "${at[@]}" durability "${C[@]}" --backend "$b" "${sel[@]}" ;;
        check) "${at[@]}" "$step" "${C[@]}" --backend "$b" "${sel[@]}" ;;
        esac
        return $?
    fi
    case "$kind" in
    load)
        if [ "$l" = text ] && [ -n "$cfg" ]; then # the lane's `load` phase would build the other store of the pair again
            [ -z "$vec" ] || sel+=(--vectors)
            lane_cli text "$name" load --backend "$b" "${sel[@]}"
        else
            lane_env "$l" "$name" || return 1
            lane_def "$l" || return 1
            "${X[@]}" OUT=load bash "$(dirname "$CLI")/run_ab.sh"
        fi ;;
    followup)
        [ "$l" != kv ] || lane_cli kv "$name" integrity --backend "$name" || return $?
        lane_env "$l" "$name" || return 1
        lane_def "$l" || return 1
        "${X[@]}" OUT=qualify bash "$(dirname "$CLI")/run_ab.sh" ;;
    check) lane_cli "$l" "$name" "$step" --backend "$b" "${sel[@]}" ;;
    esac
}
# engines_of <comma list> <group>: the engines of one data label, one per line
engines_of() {
    local b
    for b in ${1//,/ }; do
        case "$2:$b" in
        :* | arcadedb:arcadedb* | arcadedb-embedded:arcadedb_embedded* | arcadedb-server:arcadedb_server* | surrealdb:surrealdb*) echo "$b" ;;
        rest:arcadedb* | rest:surrealdb*) ;;
        rest:*) echo "$b" ;;
        esac
    done
}
# once <lane> <name> <command...>: run it unless it has ended in this work folder under this harness commit
once() {
    local d="$WORK_ROOT/$1/done" n="$2"; shift 2
    if kept "$d/$n"; then echo "$n: ended before, not run again"; return 0; fi
    "$@" || return $?
    mkdir -p "$d" && printf '%s\n' "$MMDB_HARNESS_COMMIT" > "$d/$n"
}
load_and_check() { untimed load "$1" "$2" && untimed followup "$1" "$2"; }
# data_engines <lane> <engine...>: check the loaded store of each (`loads` made it; a load over its limit left a record, which the check reads). One that fails
# is listed in failed.tsv and the others are still checked: the label then fails, and its next start checks only what has not ended
data_engines() {
    local l="$1" b rc bad=0; shift
    rm -f "$R/failed.tsv"
    for b in "$@"; do
        rc=0; once "$l" "$b" untimed followup "$l" "$b" || rc=$?
        [ "$rc" = 0 ] || { printf '%s\t%s\tcheck\trc=%s\n' "$l" "$b" "$rc" | tee -a "$R/failed.tsv"; bad=1; }
        case "$rc" in 129 | 130 | 143) return "$rc" ;; esac # the label itself was stopped
    done
    return "$bad"
}
host_note() { # $1: start or end
    {
        echo "== $1 $(date -Is) label $OUT, HUMEM_HOST_CPUS=${HUMEM_HOST_CPUS:-} HUMEM_HOST_CPU=${HUMEM_HOST_CPU:-}"
        echo "load average: $(cat /proc/loadavg)"
        ps -eo pid,user,pcpu,rss,etimes,comm --sort=-pcpu | head -n 15
    } >> "$R/host.txt"
}
# Compare thread pools on a subset and the full set of fast cores at the measured one-client quota.
audit_threads() {
    pinned_harness || return $?
    local fast A=(nice uv run --no-project python "$(EXP)/audit_cell_cores.py") O="$R/audit.jsonl"
    fast="$(uv run --no-project python -I "$HERE/fast_cores.py")" || return 4
    local one subset shape
    shape="$(uv run --no-project python -I -c 'import sys
sys.path.insert(0, sys.argv[1])
import worker_sets as w
from audit_cell_cores import THREAD_TOLERANCE
share = w.worker_sets(w.MIXED_ONE_CLIENT_CORES)[1]
cpus = w.sq.parse_cpus(sys.argv[2])
if len(cpus) - share <= THREAD_TOLERANCE:
    sys.exit("too few fast CPUs to distinguish host-sized pools at the audit tolerance")
print(share, ",".join(map(str, cpus[:share])))' "$(EXP)" "$fast")" || return 4
    read -r one subset <<< "$shape"
    need_scope || return $?
    rm -f "$O"
    host_note start
    "${A[@]}" run --share "$one" --cpus "$subset" --only "${AUDIT_ONLY:-next}" --no-pull --out "$O" &&
        "${A[@]}" run --share "$one" --cpus "$fast" --only "${AUDIT_ONLY:-next}" --no-pull --out "$O" || { host_note end; return 1; }
    host_note end
    "${A[@]}" table "$O" | tee "$R/audit.md"
}
# fetch_input <name in LDBC_DL> <name in datasets/manifest.json>: prints the path of the archive with the manifest's SHA-256: the copy in LDBC_DL when it matches, else a download
fetch_input() {
    local row sha url f
    row="$(jq -r --arg n "/$2" '[.datasets[] | select(.id == "ldbc-snb-sf1" or .id == "lsqb-sf1") | .files[] | select(.path | endswith($n))][0] | "\(.sha256) \(.url)"' "$HARNESS/datasets/manifest.json")" || return 1
    sha="${row%% *}"; url="${row#* }"
    [ "${#sha}" = 64 ] || { echo "no entry $2 in datasets/manifest.json" >&2; return 1; }
    f="$LDBC_DL/$1"
    if ! printf '%s  %s\n' "$sha" "$f" | sha256sum --quiet -c - > /dev/null 2>&1; then
        f="$GRAPH_INPUTS/dl/$2"
        mkdir -p "$GRAPH_INPUTS/dl"
        printf '%s  %s\n' "$sha" "$f" | sha256sum --quiet -c - > /dev/null 2>&1 || { echo "downloading $url" >&2; curl -fsSL -o "$f.new" "$url" && mv "$f.new" "$f" || return 1; }
        printf '%s  %s\n' "$sha" "$f" | sha256sum --quiet -c - >&2 || return 1
    fi
    echo "$f"
}
# unpack <name in LDBC_DL> <name in the manifest>: the checked archive, unpacked once into GRAPH_INPUTS/x/<name in the manifest>
unpack() {
    local f d="$GRAPH_INPUTS/x/$2"
    [ -d "$d" ] && return 0
    f="$(fetch_input "$1" "$2")" || return 1
    rm -rf "$d.new"; mkdir -p "$d.new"
    case "$2" in
    *.tar.zst) zstd -dc "$f" | tar -x -C "$d.new" || return 1 ;;
    *.zip) uv run --no-project python -I -m zipfile -e "$f" "$d.new" || return 1 ;;
    *) echo "unknown archive $2" >&2; return 1 ;;
    esac
    mv "$d.new" "$d"
}
# the one path of this name below an unpacked archive
found() {
    local out; out="$(find "$GRAPH_INPUTS/x/$1" -name "$2" | head -n 1)"
    [ -n "$out" ] || { echo "no $2 in $1" >&2; return 1; }
    echo "$out"
}
graph_inputs() {
    local sf1=social_network-sf1-CsvCompositeMergeForeign-LongDateFormatter.tar.zst val=validation_params-interactive-v1.0.0-sf0.1-to-sf10.tar.zst
    local bi=bi-sf1-composite-merged-fk.tar.zst par=bi-parameters-sf1-to-sf30000.zip lsqb=social-network-sf1-projected-fk.tar.zst
    unpack v1-sf1.tar.zst "$sf1" && unpack v1-validation-params.tar.zst "$val" && unpack "$bi" "$bi" && unpack "$par" "$par" && unpack lsqb-sf1-projected-fk.tar.zst "$lsqb" || return 1
    local snb v snap params ld l py=("$JVM_PY" -I "$(EXP)/graph_lanes/graph_cli.py")
    snb="$(found "$sf1" social_network-sf1-CsvCompositeMergeForeign-LongDateFormatter)" && v="$(found "$val" validation_params-sf1.csv)" &&
        snap="$(found "$bi" initial_snapshot)" && params="$(found "$par" parameters-sf1)" && ld="$(found "$lsqb" social-network-sf1-projected-fk)" || return 1
    # a root is made once: its inputs.json is written last
    [ -e "$GL_DATA/inputs.json" ] || "${py[@]}" make-ldbc --data-root "$GL_DATA" --snb-dir "$snb" || return 1
    [ -e "$LSQB_DATA/inputs.json" ] || "${py[@]}" make-lsqb --data-root "$LSQB_DATA" --lsqb-dir "$ld" --sf 1 || return 1
    [ -e "$SNB_DATA/inputs.json" ] || "${py[@]}" make-snb --data-root "$SNB_DATA" --snb-dir "$snb" --validation "$v" --sf 1 || return 1
    [ -e "$SNBBI_DATA/inputs.json" ] || "${py[@]}" make-snb-bi --data-root "$SNBBI_DATA" --snapshot "$snap" --parameters "$params" --sf 1 || return 1
    for l in graph graph_lsqb graph_snb graph_snb_bi; do
        graph_def "$l"; mkdir -p "$GWORK"
        lane_env "$l" "$GBACKS" || return 1
        "${X[@]}" OUT=check bash "$(EXP)/graph_lanes/run_ab.sh" || return 1
        mkdir -p "$WORK_ROOT/$l/done" && printf '%s\n' "$MMDB_HARNESS_COMMIT" > "$WORK_ROOT/$l/done/prep"
    done
}
# vector_build: `vector_lane build` of the whole schedule, on the booked host with nothing else running: a build over its limit of time or memory is final. One build at a
# time, placed and limited like a cell of the mixed pass (two physical cores: worker_sets.py). A served database's build runs in its own container with the cell's limits;
# an embedded one runs in the scope made here, which holds the supervisor too, so that it sees an out-of-memory kill. --workdir is the cells' own: they read there that a
# build passed a limit
vector_build() {
    data_start || return $?
    require_vector_plan || return $?
    local layout share place
    layout="$(uv run --no-project python -I -c 'import sys
sys.path.insert(0, sys.argv[1])
import worker_sets as w
n = w.MIXED_ONE_CLIENT_CORES
layout = w.worker_sets(n)
print(w.describe(n, *layout), file=sys.stderr)
print(layout[1], w.sq.format_cpus(layout[2]))' "$(EXP)")" || return 4
    read -r share place <<< "$layout"
    host_note start
    local rc=0
    (cd "$(EXP)" && env UV_PYTHON="$VEC_PYTHON" MMDB_CELL_CORES="$share" VECLANE_CPUS="$place" taskset -c "$place" systemd-run --user --scope --quiet --collect -p "MemoryMax=${MEM_GB_UNTIMED}G" -p MemorySwapMax=0 -p OOMPolicy=continue \
        -p "CPUQuota=${share}00%" -p CPUQuotaPeriodSec=10ms uv run --no-project --with numpy==2.6.0 python -I -c 'import sys; sys.path.insert(0, "."); from vector_lane.__main__ import main; sys.exit(main(sys.argv[1:]))' \
        build --schedule "$VEC_DIR/schedule-three.json" --store-root "$VEC_STORES" --data-root "$VEC_DATA" --workdir "$VEC_DIR/work" --mem-gib "$MEM_GB_UNTIMED" --cpus "$place" --arcadedb "${JVM_WHEEL##*==}") || rc=$?
    host_note end
    return "$rc"
}
# the vector lane's data root (VEC_DATA): links to the published files under MMDB_DATA, checked against the pins, and the exact cosine answers of the three Cohere
# tests (cosine_answers.py scans every row; an answer file of the host under MMDB_DATA/own-answers is linked instead, and every run checks and records its SHA-256)
vector_data() {
    [ -d "$MMDB_DATA" ] || { echo "no vector data $MMDB_DATA"; return 4; }
    MMDB_DATA="$(cd "$MMDB_DATA" && pwd)" || return 4 # the links below resolve from their own folders
    local w="$MMDB_DATA/wiki-cohere-768" d
    printf '%s  %s\n' "$SIFT1M_SHA256" "$MMDB_DATA/sift1m/sift-128-euclidean.hdf5" "$COHERE_BASE_SHA256" "$w/wikipedia_base_prefix1M.bin" \
        "$COHERE_QUERY_SHA256" "$w/wikipedia_query.bin" | sha256sum --quiet -c - || { echo "the SIFT1M or Cohere files are missing or differ from datasets/manifest.json"; return 4; }
    mkdir -p "$VEC_DATA/own-answers" || return 1
    # written once: it holds the pins of the answer files from the first `vector-prep` on. A folder filled by datasets/fetch-small.sh has no manifest.json: an empty one
    # is started then, and the inputs checked above are entered below
    if [ ! -e "$VEC_DATA/manifest.json" ]; then
        if [ -e "$MMDB_DATA/manifest.json" ]; then cp "$MMDB_DATA/manifest.json" "$VEC_DATA/manifest.json" || return 1
        else echo '{"entries": []}' > "$VEC_DATA/manifest.json" || return 1; fi
    fi
    for d in sift1m wiki-cohere-768; do ln -sfn "$MMDB_DATA/$d" "$VEC_DATA/$d" || return 1; done
    for d in cohere1m cohere1m-tenant cohere1m-filtered; do
        [ ! -e "$VEC_DATA/own-answers/$d.npz" ] || continue
        if [ -e "$MMDB_DATA/own-answers/$d.npz" ]; then ln -sfn "$MMDB_DATA/own-answers/$d.npz" "$VEC_DATA/own-answers/$d.npz" || return 1; continue; fi
        echo "exact cosine answers of $d $(date -Is)"
        (cd "$(EXP)" && nice uv run --no-project --with numpy==2.6.0 --with h5py==3.16.0 python -I -c 'import sys; sys.path.insert(0, "."); from vector_lane.cosine_answers import main; main()' --data-root "$VEC_DATA" --dataset "$d") || return 1
    done
    uv run --no-project python -I -c 'import hashlib, json, os, sys
root = sys.argv[1]
path = os.path.join(root, "manifest.json")
man = json.load(open(path))
pinned = {e["file"]: e for e in man["entries"]}
for rel in sys.argv[2:]:
    with open(os.path.join(root, rel), "rb") as fh:
        got = {"file": rel, "bytes": os.fstat(fh.fileno()).st_size, "sha256": hashlib.file_digest(fh, "sha256").hexdigest()}
    if rel in pinned and (pinned[rel]["bytes"], pinned[rel]["sha256"]) != (got["bytes"], got["sha256"]):
        sys.exit(f"{rel} differs from its pin in {path}")
    pinned[rel] = got
    print(got["sha256"], rel)
man["entries"] = list(pinned.values())
with open(path + ".new", "w") as fh:
    json.dump(man, fh, indent=1)
os.replace(path + ".new", path)' "$VEC_DATA" sift1m/sift-128-euclidean.hdf5 wiki-cohere-768/wikipedia_base_prefix1M.bin wiki-cohere-768/wikipedia_query.bin \
        own-answers/cohere1m.npz own-answers/cohere1m-tenant.npz own-answers/cohere1m-filtered.npz
}
# the TPC-C data, made by the pinned generator in the table work folder and compared with the checksums of datasets/manifest.json
tpcc_inputs() {
    local d
    d="$("$JVM_PY" -I -c 'import sys
sys.path[:0] = [sys.argv[1], sys.argv[1] + "/table_lanes"]
import table_tpcc
print(table_tpcc.data_dir(sys.argv[2], int(sys.argv[3])))' "$(EXP)" "$TL_WORK" "$TPCC_WAREHOUSES" | tail -n 1)" || return 1
    "$JVM_PY" -I -c 'import json, os, sys
made = json.load(open(sys.argv[1]))["files"]
made = {os.path.basename(k).removesuffix(".tbl"): v["sha256"] for k, v in made.items()}
ds = [d for d in json.load(open(sys.argv[2]))["datasets"] if d["id"] == "tpcc-small"]
want = {os.path.basename(f["path"]).removesuffix(".tbl"): f["sha256"] for f in ds[0]["files"]}
bad = sorted(k for k in want if made.get(k) != want[k])
print(f"TPC-C data: {len(want)} files, {len(bad)} differ from datasets/manifest.json {bad}")
sys.exit(1 if bad or not want else 0)' "$d/tpcc.json" "$HARNESS/datasets/manifest.json"
}
# a data label starts only after the prep of its lane
prepared() { kept "$WORK_ROOT/$1/done/prep" || { echo "no prep of lane $1 for this harness commit: run its prep label (graph lanes: graph-inputs) first"; return 4; }; }
mark_prep() { mkdir -p "$WORK_ROOT/$1/done" && printf '%s\n' "$MMDB_HARNESS_COMMIT" > "$WORK_ROOT/$1/done/prep"; }
# data_start: what every label that starts a database or writes a work folder needs
data_start() {
    pinned_harness || return $?
    need_scope || return $?
    check_disk "$DATA_FREE_GB" "$DATA_FREE_DOCKER_GB" 0 || return $?
    use_envs
}
prep_label() {
    data_start || return $?
    case "$1" in
    table) mkdir -p "$TL_WORK"
        lane_env table "$TL_BACKENDS" && "${X[@]}" OUT=check bash "$(EXP)/table_lanes/run_ab.sh" || return 1
        # DuckDB first: its answers at full precision are the reference of the ratio and average columns of the others (humemai/mmdbbench#880)
        once table duckdb.reference load_and_check table duckdb || return 1  # `loads` rebuilds this store, and `table-data-rest` checks that one
        tpcc_inputs || return 1 ;;
    document) mkdir -p "$DL_WORK" "$DL_DATA"
        lane_env document "$(non_native "$DL_BACKENDS" document)" || return 1
        grep -qE "\"works\": $DL_K(,|\$)" "$DL_DATA/inputs.json" 2> /dev/null || "${X[@]}" OUT=inputs bash "$(EXP)/document_lanes/run_ab.sh" || return 1
        "${X[@]}" OUT=check bash "$(EXP)/document_lanes/run_ab.sh" || return 1 ;;
    text) mkdir -p "$TX_WORK" "$TX_DATA"; link_nq || return $?
        lane_env text "$TX_BACKENDS" || return 1
        "${X[@]}" TX_ADOPT=nq OUT=inputs bash "$(EXP)/text_search_lane/run_ab.sh" || return 1
        "${X[@]}" OUT=check bash "$(EXP)/text_search_lane/run_ab.sh" || return 1
        check_t08_set || return 4 ;;
    cross_model) mkdir -p "$CM_WORK"
        [ -e "$CM_DATA/inputs.json" ] || { echo "no cross-model data root $CM_DATA: run the kit cross-model-small-data-20261222 (build, check) first"; return 4; }
        grep -q '"profile": "small"' "$CM_DATA/inputs.json" || { echo "$CM_DATA is not the small set (inputs.json does not say profile small): a stand-in root is never data of the run"; return 4; }
        lane_env cross_model "$CM_BACKENDS" && "${X[@]}" OUT=check bash "$(EXP)/cross_model_lane/run_ab.sh" || return 1 ;;
    *) echo "unknown label '$OUT'" >&2; return 2 ;;
    esac
    mark_prep "$1"
}
# lane_inputs kv|ts: the lane's data and their check, which its loads read
lane_inputs() {
    local ph X
    if [ "$1" = kv ]; then
        mkdir -p "$KV_WORK" "$KV_DATA"
        lane_env kv "$(non_native "$KV_BACKENDS" kv)" || return 1
        for ph in inputs check; do "${X[@]}" OUT="$ph" bash "$(EXP)/key_value_lane/run_ab.sh" || return 1; done
    else
        mkdir -p "$TS_WORK" "$TS_DATA"
        build_tsbs || return 1
        lane_env ts sqlite || return 1
        # from the data folder: the TSBS generator reads any `config.*` of its working folder as its own settings, and this kit's folder has a config.env
        for ph in inputs check; do (cd "$TS_DATA" && "${X[@]}" TSBS_GEN="$TSBS_GEN_BIN" TS_ADOPT="$TS_ADOPT" TS_ADOPT_RECORD="$TS_ADOPT_RECORD" TS_TSBS_COMMIT="$TS_TSBS_COMMIT" OUT="$ph" bash "$(EXP)/time_series_lane/run_ab.sh") || return 1; done
        ls "$TS_DATA"/append/*.lp.gz > /dev/null || return 1 # the `append` cell's readings (#908)
    fi
}
# load_units: `lane<TAB>name<TAB>work folder` of every store the tests copy, one load each. The vector tests load in their own runs, and lifecycle has no load
load_units() {
    local l b d c v CLI WORKF ARGS BACKS GDATA GWORK GBACKS
    for l in $LANES; do
        case "$l" in vector | lifecycle) continue ;; esac
        lane_def "$l" || return 1
        for b in ${BACKS//,/ }; do
            case "$l" in
            text) for d in ${TX_DATASETS//,/ }; do for c in ${TX_CONFIGS//,/ }; do
                    for v in "" $([ "$d" != nq ] || echo .vec); do printf '%s\t%s\t%s\n' "$l" "$b.$c.$d$v" "$WORKF"; done # `.vec`: the hybrid store (T08)
                done; done ;;
            table) printf '%s\t%s\t%s\n' "$l" "$b" "$WORKF" "$l" "$b.tpcc_small" "$WORKF" ;;
            *) printf '%s\t%s\t%s\n' "$l" "$b" "$WORKF" ;;
            esac
        done
    done
}
loads() {
    data_start || return $?
    need_shape
    local l
    for l in table document text cross_model graph graph_lsqb graph_snb graph_snb_bi; do prepared "$l" || return $?; done
    lane_inputs kv && lane_inputs ts || return 1
    load_units > "$R/units.tsv" || return 1
    local peaks=()
    [ ! -f "$HERE/load_peaks.json" ] || peaks=(--peaks "$HERE/load_peaks.json") # it sizes the first booking of a load, nothing else (README rule 11)
    mkdir -p "$R/jobs"
    host_note start
    local rc=0
    OUT=load-one LOAD_RESULTS="$R/jobs" "$JVM_PY" -I "$(EXP)/load_queue.py" --units "$R/units.tsv" --budget-gb "$QUEUE_BUDGET_GB" --margin-mb "$QUEUE_MARGIN_MB" \
        --cap-gb "$MEM_GB_UNTIMED" --out "$R/jobs" ${peaks[@]+"${peaks[@]}"} -- bash "$HERE/run_ab.sh" || rc=$?
    host_note end
    return "$rc"
}
data_label() { # $1: lane, $2: group (empty: every engine)
    local l="$1" g="$2" list ph
    data_start || return $?
    case "$l" in
    table) list="$TL_BACKENDS"; prepared table || return $?
        # `table-prep` checked DuckDB on a store that `loads` has replaced: its answers there are forgotten, so the kept store is checked (the reference files stay)
        case "$g" in "" | rest) kept "$WORK_ROOT/table/done/duckdb" || rm -f "$TL_WORK/forms_duckdb.json" "$TL_WORK/qualify_partial_duckdb.json" ;; esac ;;
    document) list="$DL_BACKENDS"; prepared document || return $? ;;
    text) list="$TX_BACKENDS"; prepared text || return $? ;;
    cross_model) list="$CM_BACKENDS"; prepared cross_model || return $? ;;
    graph | graph_lsqb | graph_snb | graph_snb_bi) prepared "$l" || return $?; graph_def "$l"; list="$GBACKS" ;;
    kv) list="$KV_BACKENDS"; lane_inputs kv || return 1 ;;
    ts) lane_inputs ts || return 1
        # the two independent engines that must agree come first (#815); SQLite is in the roster too and is named once
        list="$TS_REAL_CHECK"; local b; for b in ${TS_BACKENDS//,/ }; do case ",$list," in *",$b,"*) ;; *) list="$list,$b" ;; esac; done ;;
    lifecycle) mkdir -p "$LL_WORK" "$LL_DATA" # no load: inputs and check only, each wheel in its own claim of the lane's run_ab.sh
        local X=(env -u QUEUE_CALIBRATION_FIRST_GB LL_DATA="$LL_DATA" LL_WORK="$LL_WORK" LL_RUN="$RUN" LL_PROFILE="$PROFILE" LL_MEM_GB="$MEM_GB_UNTIMED")
        local nn; nn="$(non_native "$LL_BACKENDS" lifecycle)"
        for ph in inputs check; do "${X[@]}" LL_BACKENDS="$nn" LL_REAL="$nn" OUT="$ph" bash "$(EXP)/lifecycle_lane/run_ab.sh" || return 1; done
        for ph in inputs check; do "${X[@]}" LL_BACKENDS=arcadedb_embedded_native LL_REAL=arcadedb_embedded_native OUT="$ph" bash "$(EXP)/lifecycle_lane/run_ab.sh" || return 1; done
        return 0 ;;
    *) echo "unknown label '$OUT'" >&2; return 2 ;;
    esac
    local engines; mapfile -t engines < <(engines_of "$list" "$g")
    [ "${#engines[@]}" -gt 0 ] || { echo "no engine in group '$g' of lane $l"; return 1; }
    echo "engines of $OUT: ${engines[*]}"
    data_engines "$l" "${engines[@]}"
}
# the SHA-256 of every file of expected answers below the work folders, a golden.json.gz of the unpacked file (the packed one holds the time of packing)
answers() {
    pinned_harness || return $?
    uv run --no-project python -I -c 'import glob, gzip, hashlib, os, sys
root, out = sys.argv[1], sys.argv[2]
lines = []
for lane in sys.argv[3].split():
    work = os.path.join(root, lane, "work")
    files = [os.path.join(work, n) for n in ("golden.json.gz", "params.json", "workset.json")] + glob.glob(os.path.join(work, "ref", "*.json"))
    if lane == "vector":  # the exact answers of the Cohere tests (`vector-prep`)
        work = os.path.join(root, lane, "data", "own-answers")
        files = glob.glob(os.path.join(work, "*.npz"))
    found = sorted(f for f in files if os.path.exists(f))
    if not found:
        sys.exit(f"no expected answers in {work}: run the data labels of lane {lane} first")
    for f in found:
        data = (gzip.open if f.endswith(".gz") else open)(f, "rb").read()
        lines.append(f"{hashlib.sha256(data).hexdigest()}  {os.path.relpath(f, root).removesuffix('"'"'.gz'"'"')}")
open(out, "w").write("# The expected answers of the run, by path below the work folder. A golden.json is stored packed: check it with `zcat golden.json.gz | sha256sum`.\n" + "\n".join(lines) + "\n")
print(f"{len(lines)} files")' "$WORK_ROOT" "$R/ANSWERS.sha256" "$LANES"
}
smoke() {
    pinned_harness || return $?
    need_scope || return $?
    use_envs || return $?
    local S="$WORK_ROOT/smoke" l b nn nat py bl specs=() E; E="$(EXP)"
    [ -n "${SMOKE_ONLY:-}" ] || rm -rf "$S"; mkdir -p "$S" # SMOKE_ONLY="text graph table": rerun only those lanes and keep the others' rows (a resume after a failed lane)
    want() { [ -z "${SMOKE_ONLY:-}" ] || case " $SMOKE_ONLY " in *" $1 "*) return 0 ;; *) return 1 ;; esac; }
    # a smoke checks that every cell works, so a cell with a client count gets a short window, as in the adapter CI job: with the registered 60 s, the lanes whose
    # `smoke` sets none of its own (document, text) would run past SMOKE_TIMEOUT_S
    local -x MMDB_CLIENTS_RUN_S="${MMDB_CLIENTS_RUN_S:-1}"
    local c0=(--cpus "${SMOKE_CPUS:-0-1}" --mem-gb 2) c
    for l in document kv ts text graph graph_lsqb graph_snb graph_snb_bi cross_model; do
        c=("${c0[@]}"); [ "$l" = text ] || c+=(--profile micro) # the text lane's `smoke` has no --profile
        case "$l" in graph_*) c+=(--suite "${l#graph_}") ;; esac
        lane_def "$l"; nn="$(non_native "$BACKS" "$l")"
        nat=""; for b in ${BACKS//,/ }; do case ",$(native_names "$l")," in *",$b,"*) nat="${nat:+$nat,}$b" ;; esac; done
        if want "$l"; then echo "== smoke $l (driver environment): $nn"
        timeout "$SMOKE_TIMEOUT_S" "$JVM_PY" -I "$CLI" smoke --work "$S/$l" --backends "$nn" "${c[@]}" || { echo "SMOKE $l FAILED (exit $?; 124 is the time limit of ${SMOKE_TIMEOUT_S} s)"; return 1; }; fi
        specs+=("$l:$nn")
        if [ -n "$nat" ]; then
            if want "$l"; then echo "== smoke $l (native environment): $nat"
            timeout "$SMOKE_TIMEOUT_S" "$NATIVE_PY" -I "$CLI" smoke --work "$S/$l-native" --backends "$nat" "${c[@]}" || { echo "SMOKE $l native FAILED (exit $?; 124 is the time limit of ${SMOKE_TIMEOUT_S} s)"; return 1; }; fi
            specs+=("$l-native:$nat")
        fi
    done
    # TPC-C has no `smoke` of its own: one warehouse, the cell with one client (tpcc.1clients, table_tpcc.workload_of) once, for every engine
    if want tpcc; then
        rm -rf "$S/tpcc"
        for b in ${TL_BACKENDS//,/ }; do
            py="$JVM_PY"; local w="$S/tpcc"
            echo "== smoke tpcc $b"
            timeout "$SMOKE_TIMEOUT_S" "$py" -I "$E/table_lanes/table_cli.py" load --data-root "$TL_DATA" --work "$w" --cpus "${SMOKE_CPUS:-0-1}" --mem-gb 8 --backend "$b" --tpcc 1 || { echo "SMOKE tpcc $b load FAILED"; return 1; }
            timeout "$SMOKE_TIMEOUT_S" "$py" -I "$E/table_lanes/table_cli.py" solo --data-root "$TL_DATA" --work "$w" --cpus "${SMOKE_CPUS:-0-1}" --solo-cpus "${SMOKE_CPUS:-0-1}" --mem-gb 8 --backends "$b" --tpcc 1 --only tpcc.1clients --reps 1 --run-name smoke --nice 19 --allow-foreign --gate-wait-s 1 || { echo "SMOKE tpcc $b FAILED"; return 1; }
        done
    fi
    specs+=("tpcc:$TL_BACKENDS")
    for l in table lifecycle vector; do # these lanes have no `smoke` command of their own: the adapter CI job of the engine judges (every cell answered or declared, the vector recall floor)
        case "$l" in table) bl="$TL_BACKENDS" ;; lifecycle) bl="$LL_BACKENDS" ;; vector) bl="$VEC_ARMS" ;; esac
        for b in ${bl//,/ }; do
            want "$l" || continue
            echo "== adapter smoke $l $b"
            py="$JVM_PY"; case ",$(native_names "$l")," in *",$b,"*) py="$NATIVE_PY" ;; esac # the native embedded arm starts in the native environment
            [ "$l" != vector ] || export UV_PYTHON="$VEC_PYTHON" # the last lane of the smoke
            timeout "$SMOKE_TIMEOUT_S" "$py" -I "$E/adapter_ci.py" run --lane "$l" --backend "$b" --work "$S/adapter/$l-$b" --cpus "${SMOKE_CPUS:-0-1}" || { echo "SMOKE $l $b FAILED (exit $?; 124 is the time limit of ${SMOKE_TIMEOUT_S} s)"; return 1; }
        done
    done
    uv run --no-project python -I "$HERE/smoke_check.py" "$S" "${specs[@]}"
}
run() {
    case "$OUT" in
    setup)
        docker info > /dev/null || { echo "docker is not up"; return 4; }
        local t; for t in jq zstd; do command -v "$t" > /dev/null || { echo "$t is missing: graph-inputs needs it"; return 4; }; done
        # the room for the whole run is asked for once: a folder that has passed holds loads of this run, and `setup` then only moves the harness
        [ -e "$WORK_ROOT/.work-root" ] || check_disk "$MIN_FREE_GB" "$MIN_FREE_DOCKER_GB" || return $?
        touch "$WORK_ROOT/.work-root" || return 1 # config.env keeps this folder from here on
        if [ "${PAR_LOCAL:-0}" != 1 ]; then
            [ "$HARNESS_SHA" != __SET_AT_SEAL__ ] || { echo "HARNESS_SHA is not set"; return 2; }
            [ -d "$HARNESS/.git" ] || git clone --quiet "$HARNESS_URL" "$HARNESS"
            git -C "$HARNESS" fetch --quiet origin "$HARNESS_SHA" || true
            git -C "$HARNESS" checkout --quiet --detach "$HARNESS_SHA"
        fi
        pinned_harness || return $?
        local imgs img missing=0 E; E="$(EXP)"
        # the pins of the engine classes, of the ArcadeDB builds, and of the Python image of the HumemDB server
        imgs="$(grep -h -o -E '"[^" ]*@sha256:[0-9a-f]{64}"' "$E"/*/*engine*.py "$E/table_lanes/humemdb_server.py" "$E/arcadedb_build.py" | tr -d '"' | sort -u)"
        [ -n "$imgs" ] || { echo "no pinned image found: the grep matched nothing"; return 1; }
        for img in $imgs; do
            if docker image inspect "$img" > /dev/null 2>&1; then echo "image present: $img"
            elif docker pull --quiet "$img" > /dev/null && docker image inspect "$img" > /dev/null 2>&1; then echo "PULLED: $img"
            else echo "image MISSING: $img"; missing=1; fi
        done
        # the two images that are built here, not pulled: the composed stack (its tag is the hash of its Dockerfile) and the helper that drops the file cache of every served database
        uv run --no-project python -I "$E/composed_image.py" build > /dev/null || true
        if img="$(uv run --no-project python -I "$E/composed_image.py")"; then echo "image present: $img"; else echo "image MISSING: $img"; missing=1; fi
        img="${MMDB_DROP_HELPER_IMAGE-dbbench:client}"
        if [ "$img" = dbbench:client ] && ! docker image inspect "$img" > /dev/null 2>&1; then bash "$E/build_images.sh" client || true; fi
        if docker image inspect "$img" > /dev/null 2>&1; then echo "image present: $img"; else echo "image MISSING: $img"; missing=1; fi
        [ "$missing" = 0 ] || { echo "an image is missing and could not be pulled or built (an image named by MMDB_DROP_HELPER_IMAGE is yours to provide)"; return 4; }
        ;;
    envs) pinned_harness || return $?; build_envs ;;
    audit) audit_threads ;;
    smoke) smoke ;;
    smoke-vector) # the vector lane is the last one and a smoke stops at its first failure: a smoke that failed there has passed every other lane
        case "$(tail -n 2 "$HERE/results/smoke/run.log" | tr '\n' '|')" in "SMOKE vector "*" FAILED "*"|FINAL FAIL smoke "*) ;; *) echo "the last smoke did not fail at the vector lane: run OUT=smoke"; return 4 ;; esac
        SMOKE_ONLY=vector; smoke ;;
    dry-run)
        pinned_harness || return $?
        need_shape; use_envs || return $?
        require_vector_plan || return $?
        local l pairs=() oldargs=()
        for l in $LANES; do [ "$l" = vector ] && continue; lane_plan "$l" || return $?; done
        for l in $LANES; do [ "$l" = vector ] && continue; lane_def "$l"; pairs+=("$l=$WORKF"); done
        # the rows of the run stopped on 2026-12-17, read only, for a rough hour figure of the tests without a client count: never data, and not needed
        for l in table document kv; do
            if [ -e "$OLD_ROWS_ROOT/$l/work/rows.jsonl" ]; then oldargs+=(--old "$l=$OLD_ROWS_ROOT/$l/work/rows.jsonl"); else echo "no old rows of lane $l: its tests without a client count get no hours"; fi
        done
        uv run --no-project --with numpy python -I "$HERE/dry_run.py" "$(EXP)" "$R/cells.tsv" "$(IFS=,; echo "${pairs[*]}")" ${oldargs[@]+"${oldargs[@]}"} --vector "$VEC_DIR/schedule-three.json"
        ;;
    graph-inputs) data_start || return $?; graph_inputs ;;
    table-prep | document-prep | text-prep | cross_model-prep) prep_label "${OUT%-prep}" ;;
    *-data | *-data-*) local g="${OUT#*-data}"; data_label "${OUT%%-data*}" "${g#-}" ;;
    answers) answers ;;
    loads) loads ;;
    load-one) # one load of `loads`, which booked its memory (MMDB_STEP_SCOPE_MB) and its cores (HUMEM_HOST_CPUS)
        pinned_harness || return $?
        use_envs || return $?
        # the key-value wrapper's `load` phase also runs the integrity check, which the data label runs once
        if [ "$LOAD_LANE" = kv ]; then lane_cli kv "$LOAD_NAME" load --backend "$LOAD_NAME"; else untimed load "$LOAD_LANE" "$LOAD_NAME"; fi ;;
    sample-check)
        data_start || return $?
        prepared text || return $?
        env TX_DATA="$TX_DATA" TX_WORK="$TX_WORK" TX_RUN="$RUN" TX_PROFILE="$PROFILE" TX_MEM_GB="$MEM_GB_TEXT" OUT=sample-check bash "$(EXP)/text_search_lane/run_ab.sh" || return 1
        cp "$TX_WORK"/sample_check_*.json "$R"/ || return 1 # the results page reads this file
        ;;
    vector-prep)
        pinned_harness || return $?
        vector_data ;;
    vector-plan)
        pinned_harness || return $?
        [ -e "$VEC_DATA/own-answers/cohere1m-filtered.npz" ] || { echo "no vector data root: run OUT=vector-prep first"; return 4; }
        mkdir -p "$VEC_DIR/run" "$VEC_DIR/work"
        [ ! -e "$VEC_DIR/schedule-three.json" ] || { echo "$VEC_DIR/schedule-three.json exists: never overwritten"; return 4; }
        (cd "$(EXP)" && uv run --no-project --with numpy==2.6.0 python -I -c 'import sys; sys.path.insert(0, "."); from vector_lane.__main__ import main; sys.exit(main(sys.argv[1:]))' plan --needed 3 --out "$VEC_DIR/schedule-three.json")
        ;;
    vector-build) vector_build ;;
    mixed-calibrate | mixed-plan | mixed-balance | mixed-par | mixed-par-clients)
        pinned_harness || return $?
        need_shape; use_envs || return $?
        export UV_PYTHON="$VEC_PYTHON" # read only by `uv run`, which starts the vector cells: the cells of the other lanes start with the Python of the two environments
        lane_specs
        local l p q P=(--work "$WORK_ROOT/queue" --budget-gb "$QUEUE_BUDGET_GB" --margin-mb "$QUEUE_MARGIN_MB" --pass-id "$PASS_ID")
        local Q="$WORK_ROOT/queue"
        mkdir -p "$Q"
        require_vector_plan || return $?
        case "$OUT" in
        mixed-calibrate) for l in $LANES; do [ "$l" = vector ] || lane_plan "$l" || return $?; done
            # `one` first: the vector tests with a client count take the search setting that their test without one chose
            for p in $PARTS; do "${MX[@]}" calibrate "${P[@]}" --part "$p" "${LANE_ARGS[@]}" || return $?; done
            # plan again: each schedule now holds the walls the calibration measured, not the placeholder of the first plan; the queue order and the estimate read them
            for l in $LANES; do [ "$l" = vector ] || lane_plan "$l" || return $?; done ;;
        mixed-plan) for p in $PARTS; do
                "${MX[@]}" plan "${P[@]}" --part "$p" "${LANE_ARGS[@]}" || return $?
                q="$(queue_file "$p")"
                cp "$Q/$q.json" "$Q/$q.balanced.json" || return 1
            done ;;
        mixed-balance)
            rm -f "$Q/balance.passed" || return 1
            for p in $PARTS; do
                q="$(queue_file "$p")"
                cmp -s "$Q/$q.json" "$Q/$q.balanced.json" || { echo "run mixed-plan again before mixed-balance"; return 4; }
                fixed_three "$Q/$q.balanced.json" || return 4
                "${MX[@]}" balance --work "$Q" --part "$p" || return $?
            done
            for p in $PARTS; do sha256sum "$Q/$(queue_file "$p").balanced.json" || return 1; done > "$Q/balance.passed.new"
            mv "$Q/balance.passed.new" "$Q/balance.passed" || return 1 ;;
        mixed-par | mixed-par-clients)
            p=one; [ "$OUT" = mixed-par ] || p=clients
            q="$(queue_file "$p")"
            balance_passed || return 4
            fixed_three "$Q/$q.balanced.json" || return 4
            "${MX[@]}" plan "${P[@]}" --part "$p" "${LANE_ARGS[@]}" || return $?
            cmp -s "$Q/$q.json" "$Q/$q.balanced.json" || { echo "the queue differs from the one mixed-balance reported on"; return 4; }
            "${MX[@]}" parallel "${P[@]}" --part "$p" "${LANE_ARGS[@]}" || return $?
            # the analysis reads both parts: once, after the second
            [ "$p" = one ] || "${MX[@]}" analyze "${P[@]}" "${LANE_ARGS[@]}" || return $? ;;
        esac
        ;;
    *) echo "unknown label '$OUT'" >&2; return 2 ;;
    esac
}
# the processor of the host and its instruction sets: every database runs its published package and picks its own code path (AVX2 or AVX-512), so the results hold for a host like this one
cpu_note() {
    printf 'cpu %s\n' "$(awk -F': ' '/^model name/ {print $2; exit}' /proc/cpuinfo)"
    printf 'cpu_instructions %s\n' "$(awk '/^flags/ {for (i = 3; i <= NF; i++) if ($i ~ /^(sse4_2|fma|f16c|avx|avx2|avx_vnni|avx512.*|avx10.*|amx_.*)$/) printf "%s ", $i; exit}' /proc/cpuinfo)"
    printf 'kernel %s\n' "$(uname -r)"
    [ "$OUT" = envs ] || python_note # `envs` writes it when they are built
}
python_note() {
    local p; for p in jvm native; do [ ! -x "$WORK_ROOT/env-$p/.venv/bin/python" ] || printf 'python_env_%s %s\n' "$p" "$("$WORK_ROOT/env-$p/.venv/bin/python" -V)"; done
    printf 'python_vector_cells %s\n' "$VEC_PYTHON"
}
{ printf 'started %s\nhost %s\nlabel %s\nHARNESS_SHA %s PASS_ID %s\n' "$(date -Is)" "$(hostname)" "$OUT" "${HARNESS_SHA}" "$PASS_ID"; cpu_note; } >> "$R/env.txt"
set +e
run 2>&1 | tee -a "$R/run.log"
rc=${PIPESTATUS[0]}
set -e
if [ "$rc" = 0 ]; then echo "FINAL PASS $OUT" | tee -a "$R/run.log"; else echo "FINAL FAIL $OUT rc=$rc" | tee -a "$R/run.log"; fi
exit "$rc"
