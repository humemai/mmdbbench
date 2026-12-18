#!/usr/bin/env bash
# Do loaded E-cores change what the P-core timed cells measure? (humemai/mmdbbench#742; registration PREREG.md, read it first.)
# Six cells of the mixed pass, one per modality, each run ABBA: A = on the P cores with the E cores idle, B = the same cell with the E cores running an untimed job
# (a from-scratch release build of humemdb, niced, pinned to the E cores). Core sets come from /sys/devices/cpu_core/cpus and /sys/devices/cpu_atom/cpus.
# One Tower claim per label OUT=<label>:
#   build   untimed   clone the harness at HARNESS_SHA and humemdb at LOAD_SHA, warm the cargo cache, link the six lanes' stores from the mixed pass folder (read only), check inputs
#   smoke   untimed   the whole `ab` on stand-in data at the smallest scale (2 P + 2 E cores, one ABBA of each cell); asserts scored rows in every cell and writes nothing a result reads
#   ab      TIMED     the study: ABBA of the six cells, start temperatures within START_TOL_C, a block that is not valid runs again (MAX_ATTEMPTS); writes results/ab/verdict.md
# Claim: ab needs the whole host (cpu all) because it pins to both core types itself; est about 4 h. build and smoke: 4 cpus, 16 GB, est 0.5 h.
# Heat: the throttle counter is read from $HUMEMOPS_RUN_SAMPLES (live file of the Worker); a timed claim without it stops at once with exit 2.
# Exit: 0 PASS, 1 a step failed or the verdict is "stay idle", 2 usage, SHA256SUMS differ, no samples file, 3 no valid block after MAX_ATTEMPTS, 4 precondition, 5 not allowed on all cores.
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
build_lane() { # build_lane <line>
    cell_fields "$1"
    lane_dirs "$C_LANE"
    [ -d "$SRC_WORK" ] && [ -d "$SRC_DATA" ] || { echo "MISSING: $C_LANE work $SRC_WORK or data $SRC_DATA"; MISS=1; return 0; }
    local store="$SRC_WORK/store/$C_BACKEND" forms="$SRC_WORK/forms_$C_BACKEND.json"
    # the text lane keeps one store and one form file per data set and configuration (store_of in text_search_cli.py); its cell of config.env runs nq, aligned
    [ "$C_LANE" = text ] && { store="$SRC_WORK/store/nq/$C_BACKEND.aligned"; forms="$SRC_WORK/forms_$C_BACKEND.aligned.nq.json"; }
    [ -e "$store" ] && [ -e "$forms" ] || { echo "MISSING: store or forms of $C_BACKEND in $SRC_WORK"; MISS=1; return 0; }
    echo "lane $C_LANE: $C_BACKEND $C_WORKLOAD, work $SRC_WORK ($(du -shL "$store" 2> /dev/null | cut -f1))"
}
# --- the load: the untimed job of arm B ---
load_cmd() {
    local src tgt
    src="$(load_src)"; tgt="$AB_ROOT/load-target"
    printf 'cd %q && while :; do rm -rf %q; CARGO_TARGET_DIR=%q cargo build --release --locked -j %s; done' "$src" "$tgt" "$tgt" "$NE"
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
    [ "$SMOKE" = 1 ] && { mem=2; xa="${xa//small/micro}"; [ "$C_LANE" = text ] && xa="--profile smoke --configs aligned"; }
    local solo=(uv run --no-project "${WITH_ARR[@]}" python -I "$cli" solo --data-root "$src_data" --work "$lw" --mem-gb "$mem" --cpus "$PCPUS" --solo-cpus "$PCPUS"
        --backends "$C_BACKEND" --only "$C_ONLY" --reps 1 --run-name "$RUN" $xa)
    [ "$SMOKE" = 1 ] && solo+=(--allow-foreign --gate-wait-s 1 --no-cgroup --nice 19)
    local lc extra=()
    lc="$(load_cmd)"
    for blk in $(seq 1 "$BLOCKS"); do
        for att in $(seq 1 "$MAX_ATTEMPTS"); do
            echo "== cell $cell block $blk attempt $att"
            pos=0
            for arm in A B B A; do
                pos=$((pos + 1))
                extra=()
                [ "$arm" = B ] && extra=(--load-cmd "$lc" --load-nice "$LOAD_NICE" --load-warm-s "$LOAD_WARM_S")
                "${EAB[@]}" run --arm "$arm" --cell "$cell" --block "$blk" --pos "$pos" --attempt "$att" --out "$rec" --samples "$SAMPLES" --pcpus "$PCPUS" --ecpus "$ECPUS" \
                    --rows "$lw/rows.jsonl" --backend "$C_BACKEND" --workload "$C_WORKLOAD" --cool-max-c "$COOL_MAX_C" --cool-timeout-s "$COOL_TIMEOUT_S" "${extra[@]}" -- taskset -c "$PCPUS" "${solo[@]}" \
                    || { echo "run $arm$pos of $cell failed (rc=$?)"; }
            done
            if "${EAB[@]}" blockok --records "$rec" --cell "$cell" --block "$blk" --attempt "$att" --start-tol-c "$START_TOL_C" --e-busy-min "$E_BUSY_MIN"; then break; fi
            [ "$att" = "$MAX_ATTEMPTS" ] && { echo "cell $cell: no valid block after $MAX_ATTEMPTS attempts"; NOVALID=1; }
        done
    done
}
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
        else
            COOL_MAX_C=200; LOAD_WARM_S=5; MAX_ATTEMPTS=1; E_BUSY_MIN=0.0; START_TOL_C=100
        fi
        for_cells ab_cell
        "${EAB[@]}" analyze --records "$R/records.jsonl" --out "$R" --start-tol-c "$START_TOL_C" --e-busy-min "$E_BUSY_MIN" --min-cells "$([ "$SMOKE" = 1 ] && echo 1 || echo 6)" || { [ "$SMOKE" = 1 ] || return 1; }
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
