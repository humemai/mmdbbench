#!/usr/bin/env bash
# Do loaded E-cores change what the P-core timed cells measure? (humemai/mmdbbench#742; registration PREREG.md, read it first.)
# Six cells of the mixed pass, one per modality, each run ABBA: A = on the P cores with the E cores idle, B = the same cell with the E cores running an untimed job
# (LOAD_LOOPS staggered from-scratch release builds of humemdb, niced, in one memory scope, pinned to the E cores). Core sets come from /sys/devices/cpu_core/cpus and /sys/devices/cpu_atom/cpus.
# The solo command has the same flags in both arms and in the smoke, `--allow-foreign` included: the E-core load is outside CPU for the harness by design, so the harness's own foreign-CPU
# rule is off and the kit's block checks decide validity instead (valid scored row, start temperature spread, cell inside its time limit, E cores busy in B and idle in A, no outside load on the P cores).
# One Tower claim per label OUT=<label>:
#   build   untimed   clone the harness at HARNESS_SHA and humemdb at LOAD_SHA, warm the cargo cache, link the lanes' stores from the mixed pass folder (read only), check inputs; the text cell's Cohere store
#                     (the mixed pass has NQ only) is made here under $AB_ROOT/text from the raw data in TEXT_DATA: make-inputs, prepare, load, qualify of the lane's own CLI, kept when build runs again
#   smoke   untimed   the whole `ab` on stand-in data at the smallest scale (2 P + 2 E cores, one ABBA of each cell), with the flags, the rules and the checks of `ab`; asserts scored rows in every cell and writes nothing a result reads
#                     (differences from ab: data size, memory cap of the cell 2 GB and no cgroup scope per run, two cores of each type, the stand-in data of the table lane on DuckDB; the pass bars of the verdict are not enforced on stand-in data, the validity rules are)
#   ab      TIMED     the study: ABBA of the six cells, start temperatures within START_TOL_C, a block that is not valid for a temperature reason runs again (MAX_ATTEMPTS); writes results/ab/verdict.md
#                     A block that is not valid for a reason that repeats (load under the limit, the harness refuses a run, outside CPU on the P cores) in the first cell stops the claim at once (exit 3).
# Claim: ab needs the whole host (cpu all) because it pins to both core types itself; est about 3 h. build: 4 cpus, 16 GB, est 1 h (an estimate: 1,000,000 passages loaded into SQLite FTS5 plus the expected sets of the seeded queries, about 0.5 h of that; the first build only, a rerun keeps the store); smoke: 4 cpus, 16 GB, est 0.5 h.
# Heat: the throttle counter is read from $HUMEMOPS_RUN_SAMPLES (live file of the Worker); a timed claim without it stops at once with exit 2.
# Exit: 0 PASS, 1 a step failed or the verdict is "stay idle", 2 usage, SHA256SUMS differ, no samples file, 3 no valid block (after MAX_ATTEMPTS, or at once for a reason that repeats in the first cell), 4 precondition, 5 not allowed on all cores,
# 6 the E-core load never reached LOAD_WARM_MIN, 7 a cell run hit CELL_TIMEOUT_S.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"
export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
OUT="${OUT:-}"
[ -n "$OUT" ] || { echo "OUT is a label: build, smoke or ab" >&2; exit 2; }
case "$OUT" in build | smoke | ab) ;; *) echo "unknown label '$OUT'" >&2; exit 2 ;; esac
[ "${AB_LOCAL:-0}" = 1 ] || sha256sum --quiet -c SHA256SUMS || { echo "the files differ from SHA256SUMS: copy the kit again, never edit it" >&2; exit 2; }
set -a
# shellcheck source=config.env
. "${AB_CONFIG:-$HERE/config.env}"
set +a
case "$AB_ROOT" in /tmp/* | /dev/shm/*) echo "refused: AB_ROOT $AB_ROOT is RAM" >&2; exit 2 ;; esac
mkdir -p "$AB_ROOT"
exec 9> "$AB_ROOT/.lock"
flock -n 9 || { echo "another run of this kit holds $AB_ROOT/.lock" >&2; exit 4; }
R="$HERE/results/$OUT"
mkdir -p "$R"
EAB=(python3 -I "$HERE/eab.py")
SMOKE=0
[ "$OUT" = smoke ] && SMOKE=1
# the lanes' work: in a smoke each lane builds its own stand-in folder; in the study the mixed pass folders are linked
LIMIT=0
[ "$SMOKE" = 1 ] && LIMIT=2
eval "$("${EAB[@]}" sets --limit "$LIMIT" | sed -E 's/^P=([^ ]*) E=(.*)$/PCPUS=\1; ECPUS=\2/')"
[ -n "$PCPUS" ] && [ -n "$ECPUS" ] || { echo "this host has no P and E cores (cpu_core, cpu_atom): the study does not apply" >&2; exit 4; }
NE=$(python3 -I -c 'import sys; print(sum(len(range(int(a), int(b or a) + 1)) for a, _, b in (p.partition("-") for p in sys.argv[1].split(","))))' "$ECPUS")
expand() { local part a b; for part in ${1//,/ }; do a=${part%-*}; b=${part#*-}; seq "$a" "$b"; done | sort -n | tr '\n' ' '; }
{
    printf 'started %s\nhost %s\nkernel %s\nlabel %s\nP %s\nE %s\nHARNESS_SHA %s\nLOAD_SHA %s\n' "$(date -Is)" "$(hostname)" "$(uname -srm)" "$OUT" "$PCPUS" "$ECPUS" "$HARNESS_SHA" "$LOAD_SHA"
    sed -n 's/^Cpus_allowed_list:[[:space:]]*/Cpus_allowed_list /p' /proc/self/status
    grep -E 'MemTotal|MemAvailable' /proc/meminfo
    for f in /sys/devices/system/cpu/intel_pstate/no_turbo /sys/devices/system/cpu/cpufreq/boost; do [ -e "$f" ] && printf '%s %s\n' "$f" "$(cat "$f")"; done
    true
} >> "$R/env.txt"
cell_fields() { # cell_fields <line>: sets C_LANE C_CLI C_BACKEND C_ONLY C_WORKLOAD C_EXTRA
    IFS='|' read -r C_LANE C_CLI C_BACKEND C_ONLY C_WORKLOAD C_EXTRA <<< "$1"
    # the stand-in TPC-H data has no reference answer for SQLite on q01 (its date syntax), so the table smoke runs the same query on DuckDB
    [ "$SMOKE" = 1 ] && [ "$C_LANE" = table ] && C_BACKEND=duckdb
    return 0
}
for_cells() { local line; while IFS= read -r line; do [ -n "$line" ] && "$@" "$line"; done <<< "$CELLS"; }
clone_at() { # clone_at <url> <dir> <sha>
    [ -d "$2/.git" ] || git clone --quiet "$1" "$2"
    git -C "$2" fetch --quiet origin "$3" || true
    git -C "$2" checkout --quiet --detach "$3"
    [ "$(git -C "$2" rev-parse HEAD)" = "$3" ] || { echo "refused: $2 is not at $3" >&2; return 2; }
}
load_src() { echo "$AB_ROOT/humemdb-${LOAD_SHA:0:8}"; }
lane_dirs() { # lane_dirs <lane>: sets SRC_DATA SRC_WORK for the study (mixed pass folders)
    case "$1" in
    table) SRC_DATA="$TL_DATA"; SRC_WORK="$MIXED_ROOT/table/work" ;;
    text) SRC_DATA="$AB_ROOT/text/data"; SRC_WORK="$AB_ROOT/text/work" ;; # the kit's own (the mixed pass has the NQ store only): made by text_prepare
    *) SRC_DATA="$MIXED_ROOT/$1/data"; SRC_WORK="$MIXED_ROOT/$1/work" ;;
    esac
}
link_work() { # link_work <src work> <dst>: every store, form and parameter file linked, none of the pass's rows, queues, runs or logs
    local f n
    mkdir -p "$2"
    for f in "$1"/*; do
        n="$(basename "$f")"
        case "$n" in rows.jsonl | queue* | run | logs | schedule.json | verdicts* | peaks.json | before-mixed-* | smoke_outcomes.md | *.lock | *.bak-*) continue ;; esac
        ln -sfn "$f" "$2/$n"
    done
}
WITH_ARR=($WITH)
uvx() { uv run --no-project "${WITH_ARR[@]}" python -I "$@"; }
harness_ok() {
    local h
    h="$(git -C "$HARNESS" rev-parse HEAD 2> /dev/null || true)"
    [ "$h" = "$HARNESS_SHA" ] || { echo "refused: harness $HARNESS is at '$h', pinned $HARNESS_SHA (run OUT=build first)" | tee "$R/REFUSED.txt" >&2; return 2; }
}
smoke_lane() { # smoke_lane <line>: stand-in data and stores of one lane under $AB_ROOT/smoke/<lane>
    cell_fields "$1"
    local W="$AB_ROOT/smoke/$C_LANE" cli="$HARNESS/experiments/$C_CLI" c=(--cpus "$PCPUS" --mem-gb 2)
    rm -rf "$W"; mkdir -p "$W"
    case "$C_LANE" in
    table)
        local d="$W/data" w="$W/study"
        local t=(--data-root "$d" --work "$w" --manifest "$d/inputs.json" "${c[@]}")
        mkdir -p "$w"
        uvx "$cli" standin-data --data-root "$d"
        uvx "$cli" check-data "${t[@]}"; uvx "$cli" prepare "${t[@]}"
        uvx "$cli" load "${t[@]}" --backend "$C_BACKEND"; uvx "$cli" qualify "${t[@]}" --backend "$C_BACKEND"
        ;;
    text) uvx "$cli" smoke --work "$W" --backends "$C_BACKEND" --configs aligned "${c[@]}" --only "$C_ONLY" ;;
    kv) uvx "$cli" smoke --work "$W" --backends "$C_BACKEND" --profile micro "${c[@]}" --only "$C_ONLY" --clients 1 ;;
    *) uvx "$cli" smoke --work "$W" --backends "$C_BACKEND" --profile micro "${c[@]}" --only "$C_ONLY" ;;
    esac
}
text_prepare() { # text_prepare <dataset> <backend>: the text cell's data root, params, store and forms under $AB_ROOT/text (never in the mixed pass folder); finished steps are kept
    local ds="$1" be="$2" d="$AB_ROOT/text/data" w="$AB_ROOT/text/work" cli="$HARNESS/experiments/text_search_lane/text_search_cli.py" allowed
    [ -e "$TEXT_DATA/corpus.jsonl" ] || { echo "MISSING: raw $ds text (corpus.jsonl) in TEXT_DATA=$TEXT_DATA"; MISS=1; return 0; }
    allowed="$(sed -n 's/^Cpus_allowed_list:[[:space:]]*//p' /proc/self/status)"
    local t=(--data-root "$d" --work "$w" --profile small --cpus "$allowed" --mem-gb 16)
    mkdir -p "$d" "$w"
    ln -sfn "$TEXT_DATA" "$d/$ds"
    [ -s "$d/inputs.json" ] || uvx "$cli" make-inputs --data-root "$d" --adopt "$ds" --profile small
    uvx "$cli" check-data "${t[@]}"
    [ -s "$w/params.json" ] || uvx "$cli" prepare "${t[@]}"
    local store="$w/store/$ds/$be.aligned"
    [ -s "$store/load.json" ] || { rm -rf "$store"; uvx "$cli" load "${t[@]}" --backend "$be" --config aligned --dataset "$ds"; }
    [ -s "$w/forms_$be.aligned.$ds.json" ] && grep -q '"T03"' "$w/forms_$be.aligned.$ds.json" || uvx "$cli" qualify "${t[@]}" --backend "$be" --config aligned --dataset "$ds"
}
build_lane() { # build_lane <line>
    cell_fields "$1"
    [ "$C_LANE" = text ] && { harness_ok || return 2; text_prepare "$(sed -n 's/.*--datasets \([a-z]*\).*/\1/p' <<< "$C_EXTRA")" "$C_BACKEND"; }
    lane_dirs "$C_LANE"
    [ -d "$SRC_WORK" ] && [ -d "$SRC_DATA" ] || { echo "MISSING: $C_LANE work $SRC_WORK or data $SRC_DATA"; MISS=1; return 0; }
    local store="$SRC_WORK/store/$C_BACKEND" forms="$SRC_WORK/forms_$C_BACKEND.json"
    # the text lane keeps one store and one form file per data set and configuration (store_of in text_search_cli.py); its cell of config.env runs cohere, aligned
    if [ "$C_LANE" = text ]; then
        local ds
        ds="$(sed -n 's/.*--datasets \([a-z]*\).*/\1/p' <<< "$C_EXTRA")"
        store="$SRC_WORK/store/$ds/$C_BACKEND.aligned"; forms="$SRC_WORK/forms_$C_BACKEND.aligned.$ds.json"
    fi
    [ -e "$store" ] && [ -e "$forms" ] || { echo "MISSING: store or forms of $C_BACKEND in $SRC_WORK"; MISS=1; return 0; }
    echo "lane $C_LANE: $C_BACKEND $C_WORKLOAD, work $SRC_WORK ($(du -shL "$store" 2> /dev/null | cut -f1))"
}
# --- the load: the untimed job of arm B ---
load_cmd() { # LOAD_LOOPS builds, each from scratch in its own target folder, started LOAD_STAGGER_S apart, in one scope capped at MEM_GB_LOAD
    local src inner i
    src="$(load_src)"
    inner=""
    for i in $(seq 1 "$LOAD_LOOPS"); do
        inner+="( sleep $(((i - 1) * LOAD_STAGGER_S)); while :; do rm -rf $(printf '%q' "$AB_ROOT/load-target-$i"); CARGO_TARGET_DIR=$(printf '%q' "$AB_ROOT/load-target-$i") cargo build --release --locked --offline -j $NE || sleep 5; done ) & "
    done
    inner+="wait"
    printf 'cd %q && if command -v systemd-run > /dev/null; then exec systemd-run --user --scope -q -p MemoryMax=%sG -- bash -c %q; else exec bash -c %q; fi' "$src" "$MEM_GB_LOAD" "$inner" "$inner"
}
samples_file() {
    if [ "$SMOKE" = 1 ] && [ -z "${HUMEMOPS_RUN_SAMPLES:-}" ]; then # no Worker on a laptop smoke: a stand-in emitter with the Worker's keys (pkg_c, throttle_ms), never in a timed claim
        SAMPLES="$AB_ROOT/smoke/samples.jsonl"
        mkdir -p "$AB_ROOT/smoke"; : > "$SAMPLES"
        ( while :; do printf '{"pkg_c":%s,"t":%s,"throttle_ms":0}\n' "$(python3 -I -c 'import sys; sys.path.insert(0, sys.argv[1]); import eab; print(eab.pkg_temp() or 0)' "$HERE")" "$(date +%s.%N)" >> "$SAMPLES"; sleep 3; done ) &
        EMIT_PID=$!
        trap '[ -n "${EMIT_PID:-}" ] && kill "$EMIT_PID" 2> /dev/null || true' EXIT
        return 0
    fi
    [ -n "${HUMEMOPS_RUN_SAMPLES:-}" ] || { echo "the Worker did not give HUMEMOPS_RUN_SAMPLES (a timed claim never starts without a heat check)" >&2; exit 2; }
    SAMPLES="$HUMEMOPS_RUN_SAMPLES"
    [ -s "$SAMPLES" ] || { echo "$SAMPLES is empty" >&2; exit 2; }
}
ab_cell() { # ab_cell <line>: ABBA blocks of one cell
    cell_fields "$1"
    local cell="$C_LANE:$C_BACKEND:$C_WORKLOAD" lw="$AB_ROOT/work-$OUT/$C_LANE" att blk pos arm rec="$R/records.jsonl" cli="$HARNESS/experiments/$C_CLI"
    local src_work src_data
    if [ "$SMOKE" = 1 ]; then src_work="$AB_ROOT/smoke/$C_LANE/study"; src_data="$AB_ROOT/smoke/$C_LANE/data"; else lane_dirs "$C_LANE"; src_work="$SRC_WORK"; src_data="$SRC_DATA"; fi
    rm -rf "$lw"; link_work "$src_work" "$lw"
    local mem="$MEM_GB_CELL" xa="$C_EXTRA"
    [ "$SMOKE" = 1 ] && { mem=2; xa="${xa//small/micro}"; [ "$C_LANE" = text ] && xa="${C_EXTRA//small/smoke}"; }
    local solo=(uv run --no-project "${WITH_ARR[@]}" python -I "$cli" solo --data-root "$src_data" --work "$lw" --mem-gb "$mem" --cpus "$PCPUS" --solo-cpus "$PCPUS"
        --backends "$C_BACKEND" --only "$C_ONLY" --reps 1 --run-name "$RUN" --allow-foreign $xa)
    # the only flag that differs in the smoke: no cgroup scope per run (the 2 GB cap of the smoke is not enforced)
    [ "$SMOKE" = 1 ] && solo+=(--no-cgroup)
    local lc extra=() rc
    lc="$(load_cmd)"
    [ "$STOPRC" = 0 ] || return 0
    FIRST_CELL=0; [ "$CELLS_DONE" = 0 ] && FIRST_CELL=1
    CELLS_DONE=$((CELLS_DONE + 1))
    for blk in $(seq 1 "$BLOCKS"); do
        for att in $(seq 1 "$MAX_ATTEMPTS"); do
            echo "== cell $cell block $blk attempt $att"
            pos=0
            for arm in A B B A; do
                pos=$((pos + 1))
                extra=()
                [ "$arm" = B ] && extra=(--load-cmd "$lc" --load-nice "$LOAD_NICE" --load-warm-min "$LOAD_WARM_MIN" --load-warm-windows "$LOAD_WARM_WINDOWS" --load-warm-max-s "$LOAD_WARM_MAX_S")
                "${EAB[@]}" run --arm "$arm" --cell "$cell" --block "$blk" --pos "$pos" --attempt "$att" --out "$rec" --samples "$SAMPLES" --pcpus "$PCPUS" --ecpus "$ECPUS" \
                    --rows "$lw/rows.jsonl" --backend "$C_BACKEND" --workload "$C_WORKLOAD" --cool-max-c "$COOL_MAX_C" --cool-timeout-s "$COOL_TIMEOUT_S" --cell-timeout-s "$CELL_TIMEOUT_S" "${extra[@]}" -- taskset -c "$PCPUS" "${solo[@]}"
                rc=$?
                case "$rc" in
                0) ;;
                6) echo "STOP: the E-core load never reached $LOAD_WARM_MIN busy share (cell $cell): nothing to measure, stopping the claim"; STOPRC=6; return 0 ;;
                7) echo "STOP: cell $cell ran over CELL_TIMEOUT_S=$CELL_TIMEOUT_S s and was killed: stopping the claim"; STOPRC=7; return 0 ;;
                *) echo "run $arm$pos of $cell failed (rc=$rc)" ;;
                esac
            done
            "${EAB[@]}" blockok --records "$rec" --cell "$cell" --block "$blk" --attempt "$att" --start-tol-c "$START_TOL_C" --e-busy-min "$E_BUSY_MIN" --e-idle-max "$E_IDLE_MAX" --p-foreign-max "$P_FOREIGN_MAX"
            rc=$?
            [ "$rc" = 0 ] && break
            if [ "$rc" = 3 ] && [ "$FIRST_CELL" = 1 ] && [ "$att" = 1 ]; then
                echo "STOP: the first block of the first cell ($cell) is not valid for a reason that will repeat: stopping the claim instead of trying $MAX_ATTEMPTS times in every cell"
                STOPRC=3; NOVALID=1; return 0
            fi
            [ "$att" = "$MAX_ATTEMPTS" ] && { echo "cell $cell: no valid block after $MAX_ATTEMPTS attempts"; NOVALID=1; }
        done
    done
}
STOPRC=0
CELLS_DONE=0
FIRST_CELL=0
run() {
    local MISS=0 NOVALID=0
    case "$OUT" in
    build)
        mkdir -p "$AB_ROOT"
        [ "$(df -P --block-size=1G "$AB_ROOT" | awk 'NR==2 {print $4}')" -ge 20 ] || { echo "disk: under 20 GB free on $AB_ROOT"; return 4; }
        clone_at "$HARNESS_URL" "$HARNESS" "$HARNESS_SHA"
        clone_at "$LOAD_URL" "$(load_src)" "$LOAD_SHA"
        (cd "$(load_src)" && cargo fetch --locked)
        for_cells build_lane
        [ "$MISS" = 0 ] || { echo "build: something is missing (the mixed pass folders must be on this host)"; return 4; }
        ;;
    smoke)
        clone_at "$HARNESS_URL" "$HARNESS" "$HARNESS_SHA"
        clone_at "$LOAD_URL" "$(load_src)" "$LOAD_SHA"
        (cd "$(load_src)" && cargo fetch --locked)
        harness_ok || return $?
        for_cells smoke_lane || return 1
        samples_file
        ;&
    ab)
        harness_ok || return $?
        [ "$OUT" = smoke ] || samples_file
        if [ "$SMOKE" = 0 ]; then
            local allowed
            allowed="$(sed -n 's/^Cpus_allowed_list:[[:space:]]*//p' /proc/self/status)"
            for c in $(expand "$PCPUS") $(expand "$ECPUS"); do case " $(expand "$allowed") " in *" $c "*) ;; *) printf 'refused: cpu %s is not in Cpus_allowed_list=%s\n' "$c" "$allowed" | tee "$R/REFUSED.txt" >&2; return 5 ;; esac; done
        fi
        for_cells ab_cell
        rm -rf "$AB_ROOT"/load-target-*
        [ "$STOPRC" = 0 ] || return "$STOPRC"
        "${EAB[@]}" analyze --records "$R/records.jsonl" --out "$R" --start-tol-c "$START_TOL_C" --e-busy-min "$E_BUSY_MIN" --e-idle-max "$E_IDLE_MAX" --p-foreign-max "$P_FOREIGN_MAX" --min-cells 6 && arc=0 || arc=$?
        # 1 is "stay idle": a verdict, not enforced on stand-in data; any other code is a crash of the analysis
        { [ "$arc" = 0 ] || { [ "$arc" = 1 ] && [ "$SMOKE" = 1 ]; }; } || return "$arc"
        python3 -I - "$R/records.jsonl" "$SMOKE" <<'PY'
import json, sys
recs = [json.loads(x) for x in open(sys.argv[1])]
cells = {}
for r in recs:
    cells.setdefault(r["cell"], []).append(r)
print("scored rows per cell:", {c: sum(r["valid_rows"] for r in rs) for c, rs in cells.items()})
assert len(cells) == 6, f"{len(cells)} cells, not 6"
assert all(sum(r["valid_rows"] for r in rs) > 0 for rs in cells.values()), "a cell has no scored row"
assert all(r["valid_rows"] > 0 and r["cell_s"] for r in recs), "a run has no scored row"
print("OK: rows > 0 in every run")
PY
        [ "$NOVALID" = 0 ] || return 3
        ;;
    esac
}
set +e
run 2>&1 | tee -a "$R/run.log"
rc=${PIPESTATUS[0]}
set -e
if [ "$rc" = 0 ]; then echo "FINAL PASS $OUT" | tee -a "$R/run.log"; else echo "FINAL FAIL $OUT rc=$rc" | tee -a "$R/run.log"; fi
exit "$rc"
