#!/usr/bin/env bash
# The next small pass (humemai/mmdbbench#794, list and rules of #788): ONE shared queue over the table, document, key-value, lifecycle, time series, text search, graph and vector lanes
# (experiments/mixed_pass.py), every cell until it has 3 valid runs (5 when the first 3 spread over 5 percent). The Worker starts it as `bash ./run_ab.sh` with OUT=<label>, one claim per label.
# The workers follow from the cores of the claim (experiments/worker_sets.py). The host gives QUEUE_BUDGET_GB and QUEUE_MARGIN_MB (no defaults).
# Labels:
#   setup           clone the harness at HARNESS_SHA (detached), check disk, docker, uv, every pinned image by digest, and both ArcadeDB environments (OUT=envs)
#   pull            pull a pinned image that is missing, by digest
#   envs            build and name the two Python environments: the driver one (arcadedb-jvm) and the native one (arcadedb); asserts the engine behind each (`__backend__`)
#   smoke           every lane's own `smoke` (document kv ts text graph) or adapter CI job (table lifecycle vector) at the smallest scale for every engine of the roster; smoke_check.py asserts scored rows > 0 for EVERY engine (the native embedded arms in the native environment)
#   dry-run         after the lanes' `plan`: every cell with its estimated hours and memory (dry_run.py), totals at 1 and 2 cells at a time; nothing starts
#   <lane>-data     table document kv lifecycle ts text graph cross_model (label `cross_model-data`; its data root is made first by the kit cross-model-small-data-20261222): the lane's own inputs, check, load, qualify (its run_ab.sh) for the engines of the roster that run in the driver environment
#   text-rest       the rest of `text-data` after it was stopped (see README.txt): SurrealDB, HumemDB, SQLite and Elasticsearch are loaded, then every engine is checked
#   requalify-surreal  the table check of the embedded SurrealDB once more, after #967 (see README.txt)
#   native-data     load and qualify of the embedded native ArcadeDB arms in the native environment (table document ts text graph cross_model; kv's arm `arcadedb` through the kv wrapper)
#   document-rest   the PostgreSQL store that `document-data` of the kit 20261224 did not make, then the check of every engine of the lane
#   text-served-sets  the check of T02 and T05 once more for the two served ArcadeDB engines: the check itself was at fault (#973)
#   confirm-capped  after all loads, before the first timed step: every load and query check that passed its limit is run ONCE more with all fast cores to itself (confirm_capped.py); CONFIRM_LIST_ONLY=1 prints them and stops
#   vector-plan     the vector lane's schedule.json and a check that its data files are there
#   sample-check    after text-data, once, untimed: SQLite scores the T02 sample and every judged question side by side; the results page needs the file (#857)
#   audit          the threads each database starts under its CPU quota, on 4 or 6 and on all fast cores (#975); needs all fast cores; before mixed-calibrate, read by the operator
#   mixed-calibrate each lane's `plan` (peak fallback, first calibration cap), then `mixed_pass.py calibrate`: the cells without a peak, once each, never as data
#   mixed-plan      the merged queue, written, nothing timed
#   mixed-balance   prints the balance of that queue (the operator reads it)
#   mixed-par       plan, parallel and analyze of every one-client cell; whole host
#   mixed-par-clients  the same queue a second time over the 8-client cells only, on bigger workers of three cores (#898), then analyze of all rows; whole host, after mixed-par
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
if [ "${PAR_LOCAL:-0}" = 1 ]; then MMDB_HARNESS_COMMIT="$(git -C "$HARNESS" rev-parse HEAD 2> /dev/null || true)"; else MMDB_HARNESS_COMMIT="$HARNESS_SHA"; fi
export MMDB_HARNESS_COMMIT
R="$HERE/results/$OUT"
mkdir -p "$R" "$WORK_ROOT"
free_gb() { df -P --block-size=1G "$WORK_ROOT" | awk 'NR==2 {print $4}'; }
# the cpus of the one-client workers, from the cores of the claim
worker_cpus() {
    WORKER_CPUS="$(uv run --no-project python -I "$(EXP)/worker_sets.py")" || return 4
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
    : "${QUEUE_BUDGET_GB:?QUEUE_BUDGET_GB is given by the host}" "${QUEUE_MARGIN_MB:?QUEUE_MARGIN_MB is given by the host}"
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
STUDYQ() { printf -- '--solo-cpus %s --budget-gb %s --margin-mb %s --run-name %s' "$WORKER_CPUS" "$QUEUE_BUDGET_GB" "$QUEUE_MARGIN_MB" "$RUN"; }
# lane_def <lane>: CLI (the lane CLI), WORKF (its work folder), ARGS (the arguments its run_ab.sh gives `parallel`, minus the word), BACKS (its engines)
lane_def() {
    local E m
    E="$(EXP)"; m="--mem-gb $MEM_GB_CELL --cpus ${WORKER_CPUS:-0}"
    case "$1" in
    table) CLI=$E/table_lanes/table_cli.py; WORKF=$TL_WORK; BACKS=$TL_BACKENDS
        ARGS="--data-root $TL_DATA --work $TL_WORK $m --backends $TL_BACKENDS $(STUDYQ)" ;;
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
    graph) CLI=$E/graph_lanes/graph_cli.py; WORKF=$GL_WORK; BACKS=$GL_BACKENDS
        ARGS="--data-root $GL_DATA --work $GL_WORK $m --profile $PROFILE --backends $GL_BACKENDS $(STUDYQ)" ;;
    *) echo "no lane '$1'" >&2; return 2 ;;
    esac
}
# the timed pass runs only the queues `mixed-balance` passed: it wrote their hashes, and `mixed-plan` after it changes them
balance_passed() {
    sha256sum --quiet -c "$WORK_ROOT/queue/balance.passed" > /dev/null 2>&1 || { echo "mixed-balance did not pass these queues: run mixed-plan and mixed-balance first"; return 1; }
}
lane_specs() { # LANE_ARGS: --lane <spec> for every lane of the pass
    LANE_ARGS=()
    local l
    for l in $LANES; do
        if [ "$l" = vector ]; then
            LANE_ARGS+=(--lane "vector=$(EXP)/vector_lane/__main__.py run-plan --schedule $VEC_DIR/schedule.json --out-dir $VEC_DIR/run --data-root $MMDB_DATA --workdir $VEC_DIR/work --phase queue --run-name $RUN --arcadedb $ARCADEDB_VERSION")
        else
            lane_def "$l"; LANE_ARGS+=(--lane "$l=$CLI parallel $ARGS")
        fi
    done
}
# make_env <name> <deps...>: a persistent environment under WORK_ROOT made with the project workflow (`uv init`, `uv add`): the ephemeral `uv run --with` one is removed when it ends, and a cell child needs a path that stays
make_env() {
    local name="$1" d="$WORK_ROOT/env-$1" pk=() x; shift
    for x in "$@"; do [ "$x" = --with ] || pk+=("$x"); done  # `mixed_pass.py deps` prints `--with <spec>` pairs
    mkdir -p "$d"
    (cd "$d" && { [ -e pyproject.toml ] || uv init --bare --name "mmdb-env-$name" --python 3.12 > /dev/null; } && uv add --quiet "${pk[@]}" > /dev/null) || return 1
    [ -x "$d/.venv/bin/python" ] || return 1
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
    JVM_PY="$(make_env jvm "${DEPS[@]}")" || return 1
    NATIVE_PY="$(make_env native "${NDEPS[@]}")" || return 1
    [ "$JVM_PY" != "$NATIVE_PY" ] || { echo "the two environments are one: $JVM_PY"; return 1; }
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
    local w extra=(--peak-fallback-gb "$FALLBACK_GB")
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
# the arms of a lane that run on the native wheel (the lane's own name for it)
native_names() { case "$1" in kv) echo arcadedb ;; vector) echo arcadedb_native ;; *) echo arcadedb_embedded_native ;; esac; }
non_native() { local b out=() n; n=",$(native_names "$2"),"; for b in ${1//,/ }; do case "$n" in *",$b,"*) ;; *) out+=("$b") ;; esac; done; (IFS=,; echo "${out[*]}"); }
# lane_cli_native <lane> args...: the lane CLI in the native environment
lane_cli_native() { local l="$1"; shift; lane_def "$l"; "$NATIVE_PY" -I "$CLI" "$@"; }
# native_text <engine> <common arguments>: the phases `load` and `qualify` of the text lane's own run_ab.sh, every dataset in every configuration, for the native arm
native_text() {
    local b="$1" d g v; shift
    for d in ${TX_DATASETS//,/ }; do for g in ${TX_CONFIGS//,/ }; do
        local sel=(--mem-gb "$MEM_GB_TEXT" --backend "$b" --dataset "$d" --config "$g")
        lane_cli_native text load "$@" "${sel[@]}" || return 1
        [ "$d" != nq ] || lane_cli_native text load "$@" "${sel[@]}" --vectors || return 1 # the hybrid store (T08)
    done; done
    for d in ${TX_DATASETS//,/ }; do for g in ${TX_CONFIGS//,/ }; do for v in qualify capabilities durability; do
        lane_cli_native text "$v" "$@" --mem-gb "$MEM_GB_TEXT" --backend "$b" --dataset "$d" --config "$g" || return 1
    done; done; done
}
# --- confirm-capped: the commands of the data labels again, for one engine ---
# confirm_env <lane> <engine>: X is the environment the lane's data label gave its run_ab.sh, with this engine as the one that runs
confirm_env() {
    local l="$1" b="$2" d c
    case "$l" in
    table) X=(env TL_DATA="$TL_DATA" TL_WORK="$TL_WORK" TL_RUN="$RUN" TL_MEM_GB="$MEM_GB_UNTIMED" TL_BACKENDS="$b") ;;
    document) d="$(non_native "$DL_BACKENDS" document)"
        X=(env DL_KIT="$DL_KIT_SRC" DL_DATA="$DL_DATA" DL_WORK="$DL_WORK" DL_RUN="$RUN" DL_K="$DL_K" DL_PROFILE="$PROFILE" DL_MEM_GB="$MEM_GB_UNTIMED" DL_BACKENDS="$d" DL_REAL="$b") ;;
    kv) c="$KV_ARCADE_PACKAGE"; [ "$b" != arcadedb ] || c="$NATIVE_WHEEL"
        X=(env KV_DATA="$KV_DATA" KV_WORK="$KV_WORK" KV_RUN="$RUN" KV_PROFILE="$PROFILE" KV_MEM_GB="$MEM_GB_UNTIMED" KV_BACKENDS="$KV_BACKENDS" KV_REAL="$b" KV_ARCADE_PACKAGE="$c") ;;
    ts) X=(env TS_DATA="$TS_DATA" TS_WORK="$TS_WORK" TS_RUN="$RUN" TS_PROFILE="$PROFILE" TS_MEM_GB="$MEM_GB_UNTIMED" TS_BACKENDS="$TS_BACKENDS" TS_REAL="$b") ;;
    text) IFS=. read -r b d c _ <<< "$2"
        X=(env TX_DATA="$TX_DATA" TX_WORK="$TX_WORK" TX_RUN="$RUN" TX_PROFILE="$PROFILE" TX_MEM_GB="$MEM_GB_TEXT" TX_BACKENDS="$TX_BACKENDS" TX_REAL="$b" TX_CONFIGS="$d" TX_DATASETS="$c") ;;
    cross_model) X=(env CM_DATA="$CM_DATA" CM_WORK="$CM_WORK" CM_RUN="$RUN" CM_MEM_GB="$MEM_GB_CM_UNTIMED" HUMEM_HOST_CPUS="$cpus" CM_BACKENDS="$CM_BACKENDS" CM_REAL="$b") ;;
    *) echo "no repeat path for lane '$l'"; return 1 ;;
    esac
}
# confirm_common <lane>: C is --data-root, --work, --mem-gb, --cpus and --profile of the direct commands (the graph lane and the native arms, as `graph-data` and `native-data` give them)
confirm_common() {
    local d w m="$MEM_GB_UNTIMED"
    case "$1" in
    table) d="$TL_DATA"; w="$TL_WORK" ;;
    document) d="$DL_DATA"; w="$DL_WORK" ;;
    ts) d="$TS_DATA"; w="$TS_WORK" ;;
    text) d="$TX_DATA"; w="$TX_WORK" ;;
    cross_model) d="$CM_DATA"; w="$CM_WORK"; m="$MEM_GB_CM_UNTIMED" ;;
    graph) d="$GL_DATA"; w="$GL_WORK"; m="$MEM_GB_GRAPH_UNTIMED" ;;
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
# confirm_lane_cli <lane> <engine> <verb> [args]: one command of the lane CLI through the `cli` function and the COMMON arguments of the lane's own run_ab.sh
confirm_lane_cli() {
    local l="$1" b="$2" verb="$3"; shift 3
    local X
    confirm_env "$l" "$b" || return 1
    lane_def "$l" || return 1
    "${X[@]}" CLI="$CLI" bash -c 'set -euo pipefail
        src="$(grep -E "^(CPUS|PROFILE|CLIENTS|WORKLOADS|COMMON)=|^cli\(\) " "$1")"; eval "$src"; shift
        verb="$1"; shift; cli "$verb" "${COMMON[@]}" "$@"' confirm "$(dirname "$CLI")/run_ab.sh" "$verb" "$@"
}
# confirm_do load <lane> <name> | followup <lane> <unit> | check <lane> <step> <name>. A name is the engine, in the text lane <engine>.<config>.<dataset>[.vec]
confirm_do() {
    local kind="$1" l="$2" step="" name b cfg="" ds="" vec="" E C X sel=()
    E="$(EXP)"
    if [ "$kind" = check ]; then step="$3"; name="$4"; else name="$3"; fi
    b="$name"
    if [ "$l" = text ]; then
        IFS=. read -r b cfg ds vec <<< "$name"
        sel=(--dataset "$ds" --config "$cfg")
    fi
    echo "== $kind $l $name $step"
    # the native embedded arms and the graph lane were started directly, not through a run_ab.sh
    if [ "$b" = arcadedb_embedded_native ] || [ "$l" = graph ]; then
        confirm_common "$l" || return 1
        lane_def "$l" || return 1
        local py="$JVM_PY"; [ "$b" != arcadedb_embedded_native ] || py="$NATIVE_PY"
        local at=("$py" -I "$CLI")
        case "$kind" in
        load) if [ -n "$vec" ]; then "${at[@]}" load "${C[@]}" --mem-gb "$MEM_GB_TEXT" --backend "$b" "${sel[@]}" --vectors; else "${at[@]}" load "${C[@]}" --backend "$b" "${sel[@]}"; fi ;;
        followup) again_on_3 "${at[@]}" qualify "${C[@]}" --backend "$b" "${sel[@]}" || return $?
            case "$l" in document | text) "${at[@]}" capabilities "${C[@]}" --backend "$b" "${sel[@]}" || return $? ;; esac
            [ "$l" != text ] || "${at[@]}" durability "${C[@]}" --backend "$b" "${sel[@]}" ;;
        check) "${at[@]}" "$step" "${C[@]}" --backend "$b" "${sel[@]}" ;;
        esac
        return $?
    fi
    case "$kind" in
    load)
        if [ "$l" = text ]; then # the lane's `load` phase would build the other store of the pair again
            [ -z "$vec" ] || sel+=(--vectors)
            confirm_lane_cli text "$name" load --backend "$b" "${sel[@]}"
        else
            confirm_env "$l" "$b" || return 1
            lane_def "$l" || return 1
            "${X[@]}" OUT=load bash "$(dirname "$CLI")/run_ab.sh"
        fi ;;
    followup)
        confirm_env "$l" "$name" || return 1
        lane_def "$l" || return 1
        "${X[@]}" OUT=qualify bash "$(dirname "$CLI")/run_ab.sh" ;;
    check) confirm_lane_cli "$l" "$name" "$step" --backend "$b" "${sel[@]}" ;;
    esac
}
host_note() { # $1: start or end
    {
        echo "== $1 $(date -Is) label $OUT, HUMEM_HOST_CPUS=${HUMEM_HOST_CPUS:-} HUMEM_HOST_CPU=${HUMEM_HOST_CPU:-}"
        echo "load average: $(cat /proc/loadavg)"
        ps -eo pid,user,pcpu,rss,etimes,comm --sort=-pcpu | head -n 15
    } >> "$R/host.txt"
}
confirm_capped() {
    pinned_harness || return $?
    need_shape
    local CF=(uv run --no-project python -I "$HERE/confirm_capped.py") fast act rc words
    "${CF[@]}" list "$WORK_ROOT" || return 1
    [ "${CONFIRM_LIST_ONLY:-0}" != 1 ] || return 0
    fast="$("${CF[@]}" fast-cores)" || return 4
    export HUMEM_HOST_CPUS="$fast"
    cpus="$fast"
    need_scope || return $?
    [ "$(free_gb)" -ge 30 ] || { echo "disk: $(free_gb) GB free"; return 4; }
    build_envs || return $?
    "${CF[@]}" plan "$WORK_ROOT" "$R" || return 1
    host_note start
    while true; do
        act="$("${CF[@]}" next "$R")" || return 1
        [ -n "$act" ] || break
        read -ra words <<< "$act"
        rc=0; confirm_do "${words[@]}" || rc=$?
        # only a stop of the label itself (HUP, INT, TERM); a crash of the database (SEGV, ABRT, KILL) is the outcome of the repeat
        case "$rc" in 129 | 130 | 143) echo "stopped (exit $rc): the next start goes on"; host_note end; return 1 ;; esac
        "${CF[@]}" "done" "$R" "$rc" || return 1
    done
    host_note end
    "${CF[@]}" report "$R"
}
# the thread audit of the databases (humemai/mmdbbench#975): the same CPU quota on a small and on the whole placement, for the one-client and the 8-client share
audit_threads() {
    pinned_harness || return $?
    local fast A=(nice uv run --no-project python "$(EXP)/audit_cell_cores.py") O="$R/audit.jsonl"
    fast="$(uv run --no-project python -I "$HERE/confirm_capped.py" fast-cores)" || return 4
    small() { uv run --no-project python -I -c 'import sys
out = []
for part in sys.argv[1].split(","):
    a, _, b = part.partition("-")
    out += range(int(a), int(b or a) + 1)
print(",".join(map(str, out[: int(sys.argv[2])])))' "$fast" "$1"; }
    need_scope || return $?
    rm -f "$O"
    host_note start
    local c4 c6; c4="$(small 4)" && c6="$(small 6)" || return 1
    "${A[@]}" run --share 2 --cpus "$c4" --only "${AUDIT_ONLY:-next}" --no-pull --out "$O" &&
        "${A[@]}" run --share 2 --cpus "$fast" --only "${AUDIT_ONLY:-next}" --no-pull --out "$O" &&
        "${A[@]}" run --share 6 --cpus "$c6" --only "${AUDIT_ONLY:-next}" --no-pull --out "$O" &&
        "${A[@]}" run --share 6 --cpus "$fast" --only "${AUDIT_ONLY:-next}" --no-pull --out "$O" || { host_note end; return 1; }
    host_note end
    "${A[@]}" table "$O" | tee "$R/audit.md"
}
run() {
    case "$OUT" in
    setup | pull)
        docker info > /dev/null || { echo "docker is not up"; return 4; }
        [ "$OUT" != setup ] || [ "$(free_gb)" -ge "$MIN_FREE_GB" ] || { echo "disk: $(free_gb) GB free on $WORK_ROOT, the kit needs $MIN_FREE_GB"; return 4; }
        if [ "${PAR_LOCAL:-0}" != 1 ]; then
            [ "$HARNESS_SHA" != __SET_AT_SEAL__ ] || { echo "HARNESS_SHA is not set"; return 2; }
            [ -d "$HARNESS/.git" ] || git clone --quiet "$HARNESS_URL" "$HARNESS"
            git -C "$HARNESS" fetch --quiet origin "$HARNESS_SHA" || true
            git -C "$HARNESS" checkout --quiet --detach "$HARNESS_SHA"
        fi
        pinned_harness || return $?
        local imgs img missing=0 E; E="$(EXP)"
        imgs="$(grep -h -o -E '"[^" ]*@sha256:[0-9a-f]{64}"' "$E"/*/*engine*.py "$E/arcadedb_build.py" | tr -d '"' | sort -u)"
        [ -n "$imgs" ] || { echo "no pinned image found: the grep matched nothing"; return 1; }
        for img in $imgs; do
            if docker image inspect "$img" > /dev/null 2>&1; then echo "image present: $img"
            elif [ "$OUT" = pull ] && docker pull --quiet "$img" > /dev/null && docker image inspect "$img" > /dev/null 2>&1; then echo "PULLED: $img"
            else echo "image MISSING: $img"; missing=1; fi
        done
        [ "$missing" = 0 ] || { echo "a pinned image is missing: run OUT=pull through a claim, never by hand"; return 4; }
        ;;
    envs) pinned_harness || return $?; build_envs ;;
    audit) audit_threads ;;
    smoke)
        pinned_harness || return $?
        build_envs || return $?
        local S="$WORK_ROOT/smoke" l b nn nat py specs=() E; E="$(EXP)"
        [ -n "${SMOKE_ONLY:-}" ] || rm -rf "$S"; mkdir -p "$S" # SMOKE_ONLY="text graph table": rerun only those lanes and keep the others' rows (a resume after a failed lane)
        want() { [ -z "${SMOKE_ONLY:-}" ] || case " $SMOKE_ONLY " in *" $1 "*) return 0 ;; *) return 1 ;; esac; }
        local c0=(--cpus "${SMOKE_CPUS:-0-1}" --mem-gb 2) c
        for l in document kv ts text graph cross_model; do
            c=("${c0[@]}"); [ "$l" = text ] || c+=(--profile micro) # the text lane's `smoke` has no --profile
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
        for l in table lifecycle vector; do # these lanes have no `smoke` command of their own: the adapter CI job of the engine judges (every cell answered or declared, the vector recall floor)
            case "$l" in table) bl="$TL_BACKENDS" ;; lifecycle) bl="$LL_BACKENDS" ;; vector) bl="$VEC_ARMS" ;; esac
            for b in ${bl//,/ }; do
                want "$l" || continue
                echo "== adapter smoke $l $b"
                py="$JVM_PY"; case ",$(native_names "$l")," in *",$b,"*) py="$NATIVE_PY" ;; esac # the native embedded arm starts in the native environment
                timeout "$SMOKE_TIMEOUT_S" "$py" -I "$E/adapter_ci.py" run --lane "$l" --backend "$b" --work "$S/adapter/$l-$b" || { echo "SMOKE $l $b FAILED (exit $?; 124 is the time limit of ${SMOKE_TIMEOUT_S} s)"; return 1; }
            done
        done
        uv run --no-project python -I "$HERE/smoke_check.py" "$S" "${specs[@]}"
        ;;
    dry-run)
        pinned_harness || return $?
        need_shape; build_envs || return $?
        local l pairs=() oldargs=() vec=()
        for l in $LANES; do [ "$l" = vector ] && continue; lane_plan "$l" || return $?; done
        for l in $LANES; do [ "$l" = vector ] && continue; lane_def "$l"; pairs+=("$l=$WORKF"); done
        [ -e "$VEC_DIR/schedule.json" ] && vec=(--vector "$VEC_DIR/schedule.json")
        # the stopped run's rows, read only, for the hours of the estimate: outside WORK_ROOT, never data
        for l in table document kv; do
            [ -e "$OLD_ROWS_ROOT/$l/work/rows.jsonl" ] || { echo "no old rows $OLD_ROWS_ROOT/$l/work/rows.jsonl: the dry run would give no hours"; return 4; }
            oldargs+=(--old "$l=$OLD_ROWS_ROOT/$l/work/rows.jsonl")
        done
        uv run --no-project --with numpy python -I "$HERE/dry_run.py" "$(EXP)" "$R/cells.tsv" "$(IFS=,; echo "${pairs[*]}")" "${oldargs[@]}" "${vec[@]}"
        ;;
    table-data | document-data | kv-data | lifecycle-data | ts-data | text-data | graph-data | cross_model-data)
        pinned_harness || return $?
        need_scope || return $?
        [ "$(free_gb)" -ge 30 ] || { echo "disk: $(free_gb) GB free"; return 4; }
        local l="${OUT%-data}" ph E; E="$(EXP)"
        case "$l" in
        table) mkdir -p "$TL_WORK"; local X=(env TL_DATA="$TL_DATA" TL_WORK="$TL_WORK" TL_RUN="$RUN" TL_MEM_GB="$MEM_GB_UNTIMED" TL_BACKENDS="$(non_native "$TL_BACKENDS" table)")
            for ph in check load qualify; do "${X[@]}" OUT="$ph" bash "$E/table_lanes/run_ab.sh" || return 1; done ;;
        document) mkdir -p "$DL_WORK" "$DL_DATA"; local D="$(non_native "$DL_BACKENDS" document)"
            local X=(env DL_KIT="$DL_KIT_SRC" DL_DATA="$DL_DATA" DL_WORK="$DL_WORK" DL_RUN="$RUN" DL_K="$DL_K" DL_PROFILE="$PROFILE" DL_MEM_GB="$MEM_GB_UNTIMED" DL_BACKENDS="$D" DL_REAL="$D")
            grep -qE "\"works\": $DL_K(,|\$)" "$DL_DATA/inputs.json" 2> /dev/null || "${X[@]}" OUT=inputs bash "$E/document_lanes/run_ab.sh" || return 1
            for ph in check load qualify; do "${X[@]}" OUT="$ph" bash "$E/document_lanes/run_ab.sh" || return 1; done ;;
        kv) mkdir -p "$KV_WORK" "$KV_DATA"; local K="$(non_native "$KV_BACKENDS" kv)"
            local X=(env KV_DATA="$KV_DATA" KV_WORK="$KV_WORK" KV_RUN="$RUN" KV_PROFILE="$PROFILE" KV_MEM_GB="$MEM_GB_UNTIMED" KV_BACKENDS="$KV_BACKENDS" KV_REAL="$K" KV_ARCADE_PACKAGE="$KV_ARCADE_PACKAGE")
            for ph in inputs check load qualify; do "${X[@]}" OUT="$ph" bash "$E/key_value_lane/run_ab.sh" || return 1; done ;;
        lifecycle) mkdir -p "$LL_WORK" "$LL_DATA"
            local X=(env -u QUEUE_CALIBRATION_FIRST_GB LL_DATA="$LL_DATA" LL_WORK="$LL_WORK" LL_RUN="$RUN" LL_PROFILE="$PROFILE" LL_MEM_GB="$MEM_GB_UNTIMED" LL_BACKENDS="$(non_native "$LL_BACKENDS" lifecycle)" LL_REAL="$(non_native "$LL_BACKENDS" lifecycle)")
            for ph in inputs check; do "${X[@]}" OUT="$ph" bash "$E/lifecycle_lane/run_ab.sh" || return 1; done ;;
        ts) mkdir -p "$TS_WORK" "$TS_DATA"; local T="$(non_native "$TS_BACKENDS" ts)"
            build_tsbs || return 1
            local X=(env TSBS_GEN="$TSBS_GEN_BIN" TS_DATA="$TS_DATA" TS_WORK="$TS_WORK" TS_RUN="$RUN" TS_PROFILE="$PROFILE" TS_MEM_GB="$MEM_GB_UNTIMED" TS_BACKENDS="$TS_BACKENDS" TS_REAL="$TS_REAL_CHECK,$T" TS_ADOPT="$TS_ADOPT" TS_ADOPT_RECORD="$TS_ADOPT_RECORD" TS_TSBS_COMMIT="$TS_TSBS_COMMIT")
            for ph in inputs check load qualify; do "${X[@]}" OUT="$ph" bash "$E/time_series_lane/run_ab.sh" || return 1; done
            ls "$TS_DATA"/append/*.lp.gz >/dev/null || return 1 ;;  # the `append` cell's readings (#908)
        text) mkdir -p "$TX_WORK" "$TX_DATA"; link_nq || return $?; local T="$(non_native "$TX_BACKENDS" text)"
            local X=(env TX_DATA="$TX_DATA" TX_WORK="$TX_WORK" TX_RUN="$RUN" TX_PROFILE="$PROFILE" TX_MEM_GB="$MEM_GB_TEXT" TX_BACKENDS="$TX_BACKENDS" TX_REAL="$T" TX_DATASETS="$TX_DATASETS" TX_CONFIGS="$TX_CONFIGS" TX_ADOPT=nq)
            for ph in inputs check load qualify; do
                "${X[@]}" OUT="$ph" bash "$E/text_search_lane/run_ab.sh" || return 1
                [ "$ph" != check ] || check_t08_set || return 4
            done ;;
        cross_model) mkdir -p "$CM_WORK"; local CB="$(non_native "$CM_BACKENDS" cross_model)"
            [ -e "$CM_DATA/inputs.json" ] || { echo "no cross-model data root $CM_DATA: run the kit cross-model-small-data-20261222 (build, check) first"; return 4; }
            grep -q '"profile": "small"' "$CM_DATA/inputs.json" || { echo "$CM_DATA is not the small set (inputs.json does not say profile small): a stand-in root is never data of the pass"; return 4; }
            local X=(env CM_DATA="$CM_DATA" CM_WORK="$CM_WORK" CM_RUN="$RUN" CM_MEM_GB="$MEM_GB_CM_UNTIMED" HUMEM_HOST_CPUS="${cpus:-0-11}" CM_BACKENDS="$CM_BACKENDS" CM_REAL="$CB")
            for ph in check load qualify; do "${X[@]}" OUT="$ph" bash "$E/cross_model_lane/run_ab.sh" || return 1; done ;;
        graph) mkdir -p "$GL_WORK"; build_envs || return $?
            [ -e "$GL_DATA/inputs.json" ] || { [ -d "$GL_SNB_DIR" ] || { echo "no LDBC SF1 tree $GL_SNB_DIR"; return 4; }; lane_def graph; "$JVM_PY" -I "$CLI" make-ldbc --data-root "$GL_DATA" --snb-dir "$GL_SNB_DIR" || return 1; }
            lane_def graph; local c=(--data-root "$GL_DATA" --work "$GL_WORK" --mem-gb "$MEM_GB_GRAPH_UNTIMED" --cpus "${cpus:-0}" --profile "$PROFILE") b
            "$JVM_PY" -I "$CLI" check-data "${c[@]}" || return 1; "$JVM_PY" -I "$CLI" prepare "${c[@]}" || return 1
            for b in $(non_native "$GL_BACKENDS" graph | tr ',' ' '); do "$JVM_PY" -I "$CLI" load "${c[@]}" --backend "$b" && "$JVM_PY" -I "$CLI" qualify "${c[@]}" --backend "$b" || return 1; done ;;
        esac
        ;;
    document-rest)  # `document-data` of the kit 20261224 ended at its last engine: PostgreSQL's first start took 122 s on a busy disk, the harness waited 120. The stores before it stay
        pinned_harness || return $?
        need_scope || return $?
        [ "$(free_gb)" -ge 30 ] || { echo "disk: $(free_gb) GB free"; return 4; }
        local D X
        D="$(non_native "$DL_BACKENDS" document)"
        X=(env DL_KIT="$DL_KIT_SRC" DL_DATA="$DL_DATA" DL_WORK="$DL_WORK" DL_RUN="$RUN" DL_K="$DL_K" DL_PROFILE="$PROFILE" DL_MEM_GB="$MEM_GB_UNTIMED" DL_BACKENDS="$D")
        [ -e "$DL_WORK/store/postgresql/load.json" ] || "${X[@]}" DL_REAL=postgresql OUT=load bash "$(EXP)/document_lanes/run_ab.sh" || return 1
        "${X[@]}" DL_REAL="$D" OUT=qualify bash "$(EXP)/document_lanes/run_ab.sh" || return 1
        ;;
    text-rest)  # `text-data` of the kit 20261223 was stopped in the first SurrealDB store (#969): the stores before it stay, the rest is loaded here, then every engine is checked
        pinned_harness || return $?
        need_scope || return $?
        [ "$(free_gb)" -ge 30 ] || { echo "disk: $(free_gb) GB free"; return 4; }
        check_t08_set || return 4
        local X=(env TX_DATA="$TX_DATA" TX_WORK="$TX_WORK" TX_RUN="$RUN" TX_PROFILE="$PROFILE" TX_MEM_GB="$MEM_GB_TEXT" TX_BACKENDS="$TX_BACKENDS" TX_DATASETS="$TX_DATASETS" TX_CONFIGS="$TX_CONFIGS")
        "${X[@]}" TX_REAL=surrealdb_embedded,surrealdb,humemdb,sqlite,elasticsearch OUT=load bash "$(EXP)/text_search_lane/run_ab.sh" || return 1
        "${X[@]}" TX_REAL="$(non_native "$TX_BACKENDS" text)" OUT=qualify bash "$(EXP)/text_search_lane/run_ab.sh" || return 1
        ;;
    text-served-sets)  # `text-rest` of the kit 20261224c: the check asked these two servers for a whole match set in one response, which they refuse above 1,000,000 rows (#973). The stores and every other answer stay
        pinned_harness || return $?
        need_scope || return $?
        local b
        for b in arcadedb_server arcadedb_server_native; do
            # the check goes on from the queries on file: the old file moves into this label's folder once, and the two errors leave the file
            [ -e "$R/forms_before.$b.json" ] || cp "$TX_WORK/forms_$b.aligned.nq.json" "$R/forms_before.$b.json" || return 1
            jq -e 'with_entries(select((.key == "T02" or .key == "T05") and .value.outcome == "error" | not))' "$R/forms_before.$b.json" > "$TX_WORK/forms_$b.aligned.nq.json.new" &&
                mv "$TX_WORK/forms_$b.aligned.nq.json.new" "$TX_WORK/forms_$b.aligned.nq.json" || return 1
        done
        env TX_DATA="$TX_DATA" TX_WORK="$TX_WORK" TX_RUN="$RUN" TX_PROFILE="$PROFILE" TX_MEM_GB="$MEM_GB_TEXT" TX_BACKENDS="$TX_BACKENDS" TX_DATASETS=nq TX_CONFIGS=aligned TX_REAL=arcadedb_server,arcadedb_server_native OUT=qualify bash "$(EXP)/text_search_lane/run_ab.sh" || return 1
        for b in arcadedb_server arcadedb_server_native; do
            jq -e '[.T02.outcome, .T05.outcome] == ["answered", "answered"]' "$TX_WORK/forms_$b.aligned.nq.json" || { echo "$b: T02 or T05 still has no answer"; return 1; }
        done
        ;;
    requalify-surreal)  # the embedded SurrealDB ran the table check of the kit 20261223 with 2 GiB for its queries (#967): checked again on the same store
        pinned_harness || return $?
        need_scope || return $?
        # the check goes on from the queries on file, so the old answers move into this label's folder first, once
        [ -e "$R/forms_before.json" ] || mv "$TL_WORK/forms_surrealdb_embedded.json" "$R/forms_before.json" || return 1
        env TL_DATA="$TL_DATA" TL_WORK="$TL_WORK" TL_RUN="$RUN" TL_MEM_GB="$MEM_GB_UNTIMED" TL_BACKENDS=surrealdb_embedded OUT=qualify bash "$(EXP)/table_lanes/run_ab.sh" || return 1
        cp "$TL_WORK/forms_surrealdb_embedded.json" "$R"/ || return 1
        ;;
    native-data)
        pinned_harness || return $?
        need_scope || return $?
        build_envs || return $?
        local l b ph
        for l in table document ts text graph cross_model; do
            lane_def "$l"
            local c=(--data-root "$(echo "$ARGS" | sed -n 's/.*--data-root \([^ ]*\).*/\1/p')" --work "$WORKF" --mem-gb "$([ "$l" = cross_model ] && echo "$MEM_GB_CM_UNTIMED" || echo "$MEM_GB_UNTIMED")" --cpus "${cpus:-0}")
            case "$l" in table | cross_model) ;; *) c+=(--profile "$PROFILE") ;; esac
            for b in arcadedb_embedded_native; do
                echo "== native $l $b"
                if [ "$l" = text ]; then native_text "$b" "${c[@]}" || return 1; continue; fi
                lane_cli_native "$l" load "${c[@]}" --backend "$b" || return 1
                again_on_3 lane_cli_native "$l" qualify "${c[@]}" --backend "$b" || return 1
                [ "$l" != document ] || lane_cli_native "$l" capabilities "${c[@]}" --backend "$b" || return 1
            done
        done
        (export KV_DATA KV_WORK KV_RUN="$RUN" KV_PROFILE="$PROFILE" KV_MEM_GB="$MEM_GB_UNTIMED" KV_BACKENDS KV_REAL=arcadedb KV_ARCADE_PACKAGE="$NATIVE_WHEEL"
         for ph in load qualify; do OUT="$ph" bash "$(EXP)/key_value_lane/run_ab.sh" || exit 1; done) || return $?
        # lifecycle: its run_ab.sh picks the native wheel itself (LL_ARCADE_PACKAGE) when LL_BACKENDS names arcadedb_embedded_native and not arcadedb_embedded
        (export LL_DATA LL_WORK LL_RUN="$RUN" LL_PROFILE="$PROFILE" LL_MEM_GB="$MEM_GB_UNTIMED" LL_BACKENDS=arcadedb_embedded_native LL_REAL=arcadedb_embedded_native
         unset QUEUE_CALIBRATION_FIRST_GB; for ph in inputs check; do OUT="$ph" bash "$(EXP)/lifecycle_lane/run_ab.sh" || exit 1; done)
        ;;
    confirm-capped) confirm_capped ;;
    sample-check)
        pinned_harness || return $?
        need_scope || return $?
        env TX_DATA="$TX_DATA" TX_WORK="$TX_WORK" TX_RUN="$RUN" TX_PROFILE="$PROFILE" TX_MEM_GB="$MEM_GB_TEXT" OUT=sample-check bash "$(EXP)/text_search_lane/run_ab.sh" || return 1
        cp "$TX_WORK"/sample_check_*.json "$R"/ || return 1 # the results page reads this file
        ;;
    vector-plan)
        pinned_harness || return $?
        [ -e "$MMDB_DATA/manifest.json" ] || { echo "no vector data $MMDB_DATA"; return 4; }
        printf '%s  %s\n' "$SIFT1M_SHA256" "$MMDB_DATA/sift1m/sift-128-euclidean.hdf5" | sha256sum --quiet -c - || { echo "the SIFT1M file is missing or differs from datasets/manifest.json"; return 4; }
        mkdir -p "$VEC_DIR/run" "$VEC_DIR/work"
        [ ! -e "$VEC_DIR/schedule.json" ] || { echo "$VEC_DIR/schedule.json exists: never overwritten"; return 4; }
        (cd "$(EXP)" && uv run --no-project --with numpy python -I -c 'import sys; sys.path.insert(0, "."); from vector_lane.__main__ import main; sys.exit(main(sys.argv[1:]))' plan --out "$VEC_DIR/schedule.json")
        ;;
    mixed-calibrate | mixed-plan | mixed-balance | mixed-par | mixed-par-clients)
        pinned_harness || return $?
        need_shape; build_envs || return $?
        local l B=(--work "$WORK_ROOT/queue" --budget-gb "$QUEUE_BUDGET_GB" --margin-mb "$QUEUE_MARGIN_MB" --pass-id "$PASS_ID")
        local P=("${B[@]}") C=("${B[@]}" --part clients)
        mkdir -p "$WORK_ROOT/queue"
        [ -e "$VEC_DIR/schedule.json" ] || { echo "no vector schedule: run OUT=vector-plan first"; return 4; }
        case "$OUT" in
        mixed-calibrate) for l in $LANES; do [ "$l" = vector ] || lane_plan "$l" || return $?; done
            # one calibration run per cell, on the workers it is timed on: the one-client cells first, then the 8-client cells on their bigger workers
            "${MX[@]}" calibrate "${P[@]}" --part one "${LANE_ARGS[@]}" || return $?
            "${MX[@]}" calibrate "${C[@]}" "${LANE_ARGS[@]}" || return $?
            # plan again: each schedule now holds the walls the calibration measured, not the placeholder of the first plan; the queue order and the estimate read them
            for l in $LANES; do [ "$l" = vector ] || lane_plan "$l" || return $?; done ;;
        mixed-plan) "${MX[@]}" plan "${P[@]}" --part one "${LANE_ARGS[@]}" || return $?; cp "$WORK_ROOT/queue/queue_mixed.json" "$WORK_ROOT/queue/queue_mixed.balanced.json"
            "${MX[@]}" plan "${C[@]}" "${LANE_ARGS[@]}" || return $?; cp "$WORK_ROOT/queue/queue_mixed_clients.json" "$WORK_ROOT/queue/queue_mixed_clients.balanced.json" ;;
        mixed-balance) local rc=0 Q="$WORK_ROOT/queue"; rm -f "$Q/balance.passed"; "${MX[@]}" balance --work "$WORK_ROOT/queue" --part one || rc=$?; "${MX[@]}" balance --work "$WORK_ROOT/queue" --part clients || rc=$?; [ "$rc" = 0 ] || return "$rc" # both parts are printed
            sha256sum "$Q/queue_mixed.balanced.json" "$Q/queue_mixed_clients.balanced.json" > "$Q/balance.passed" || return 1 ;; # the queues that may run
        mixed-par)
            balance_passed || return 4
            [ -e "$WORK_ROOT/queue/queue_mixed.balanced.json" ] || { echo "no checked queue: run mixed-calibrate, mixed-plan and mixed-balance first"; return 4; }
            "${MX[@]}" plan "${P[@]}" --part one "${LANE_ARGS[@]}" || return $?
            cmp -s "$WORK_ROOT/queue/queue_mixed.json" "$WORK_ROOT/queue/queue_mixed.balanced.json" || { echo "the queue differs from the one mixed-balance reported on"; return 4; }
            "${MX[@]}" parallel "${P[@]}" --part one "${LANE_ARGS[@]}" || return $?; "${MX[@]}" analyze "${P[@]}" "${LANE_ARGS[@]}" || return $? ;;
        mixed-par-clients)
            balance_passed || return 4
            [ -e "$WORK_ROOT/queue/queue_mixed_clients.balanced.json" ] || { echo "no checked queue: run mixed-calibrate, mixed-plan and mixed-balance first"; return 4; }
            "${MX[@]}" plan "${C[@]}" "${LANE_ARGS[@]}" || return $?
            cmp -s "$WORK_ROOT/queue/queue_mixed_clients.json" "$WORK_ROOT/queue/queue_mixed_clients.balanced.json" || { echo "the queue differs from the one mixed-balance reported on"; return 4; }
            "${MX[@]}" parallel "${C[@]}" "${LANE_ARGS[@]}" || return $?; "${MX[@]}" analyze "${C[@]}" "${LANE_ARGS[@]}" || return $? ;;
        esac
        ;;
    *) echo "unknown label '$OUT'" >&2; return 2 ;;
    esac
}
{ printf 'started %s\nhost %s\nlabel %s\nHARNESS_SHA %s PASS_ID %s\n' "$(date -Is)" "$(hostname)" "$OUT" "${HARNESS_SHA}" "$PASS_ID"; } >> "$R/env.txt"
set +e
run 2>&1 | tee -a "$R/run.log"
rc=${PIPESTATUS[0]}
set -e
if [ "$rc" = 0 ]; then echo "FINAL PASS $OUT" | tee -a "$R/run.log"; else echo "FINAL FAIL $OUT rc=$rc" | tee -a "$R/run.log"; fi
exit "$rc"
