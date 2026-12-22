#!/usr/bin/env bash
# Builds the real small set of the cross-model lane (1,000,000 Caselaw cases, 1,536 dimensions, joined to the CourtListener citation map) and its exact answers (humemai/mmdbbench#794, #335).
# Untimed: network, disk and a few cpus; nothing here is a result. The Worker starts it as `bash ./run_ab.sh` with OUT=<label> in the environment, one claim per label.
#   OUT=smoke  the stand-in data root (micro profile) through generate, check-data --deep and prepare, and the self-test of the download check: no network, no real data, about a minute
#   OUT=build  fetch (downloads what is missing, every file checked against datasets/manifest.json), join (rebuilt from COLD Cases and the citation map, compared with the manifest), generate --profile small,
#              check-data --deep, prepare (the seeded bindings and the exact answers), and the digest of the data root and the answers. Resumes: a finished stage is skipped, a download is resumed by range.
# Exit: 0 PASS, 1 a step failed, 2 usage or SHA256SUMS differ, 4 a precondition (disk, uv, harness pin). PAR_LOCAL=1 skips the SHA and pin checks (a laptop run of `smoke`, never a result).
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"
export PATH="$HOME/.local/bin:$PATH"
OUT="${OUT:-}"
case "$OUT" in smoke | build) ;; *) echo "OUT must be smoke or build, got '$OUT'" >&2; exit 2 ;; esac
[ "${PAR_LOCAL:-0}" = 1 ] || sha256sum --quiet -c SHA256SUMS || { echo "the files differ from SHA256SUMS: copy the kit again, never edit it" >&2; exit 2; }
set -a
# shellcheck source=config.env
. "${PAR_CONFIG:-$HERE/config.env}"
set +a
case "$WORK_ROOT" in /tmp/* | /dev/shm/*) echo "refused: WORK_ROOT $WORK_ROOT is RAM" >&2; exit 2 ;; esac
R="$HERE/results/$OUT"
mkdir -p "$R" "$WORK_ROOT"
EXP="$HARNESS/experiments"
CLI="$EXP/cross_model_lane/cross_model_cli.py"
free_gb() { df -P --block-size=1G "$WORK_ROOT" | awk 'NR==2 {print $4}'; }
cli() { uv run --no-project --with numpy==2.5.5 python -I "$CLI" "$@"; }
pinned_harness() {
    local head_sha
    head_sha="$(git -C "$HARNESS" rev-parse HEAD 2> /dev/null || true)"
    [ "${PAR_LOCAL:-0}" != 1 ] || { echo "harness (local) $head_sha"; return 0; }
    [ "$head_sha" = "$HARNESS_SHA" ] || { echo "refused: harness $HARNESS is at '$head_sha', pinned $HARNESS_SHA" | tee "$R/REFUSED.txt" >&2; return 2; }
    [ -z "$(git -C "$HARNESS" status --porcelain --untracked-files=no)" ] || { echo "refused: harness checkout has local edits" | tee "$R/REFUSED.txt" >&2; return 2; }
    echo "harness $head_sha"
}
run() {
    command -v uv > /dev/null || { echo "uv is not installed"; return 4; }
    if [ "${PAR_LOCAL:-0}" != 1 ]; then
        [ "$HARNESS_SHA" != __SET_AT_SEAL__ ] || { echo "HARNESS_SHA is not set"; return 2; }
        [ -d "$HARNESS/.git" ] || git clone --quiet "$HARNESS_URL" "$HARNESS"
        git -C "$HARNESS" fetch --quiet origin "$HARNESS_SHA" || true
        git -C "$HARNESS" checkout --quiet --detach "$HARNESS_SHA"
    fi
    pinned_harness || return $?
    [ "$(free_gb)" -ge "$MIN_FREE_GB" ] || { echo "disk: $(free_gb) GB free on $WORK_ROOT, the kit needs $MIN_FREE_GB"; return 4; }
    case "$OUT" in
    smoke)
        uv run --no-project python -I "$HERE/fetch_sources.py" --self-test || return 1
        local S="$WORK_ROOT/smoke"
        rm -rf "$S"
        cli generate --data-root "$S/data" --profile micro --standin || return 1
        cli check-data --data-root "$S/data" --work "$S/work" --deep || return 1
        cli prepare --data-root "$S/data" --work "$S/work" || return 1
        [ -s "$S/work/params.json" ] && [ -s "$S/work/golden.json.gz" ] || { echo "no oracle written"; return 1; }
        ;;
    build)
        uv run --no-project python -I "$HERE/fetch_sources.py" "$HARNESS/datasets/manifest.json" "$SRC_VECTORS" "$SRC_GRAPH" || return 1
        local cold=()
        [ -z "$COLD_DIR" ] || cold=(--cold-dir "$COLD_DIR")
        mkdir -p "$JOIN_OUT" "$SOURCES"
        if [ ! -f "$JOIN_OUT/edges_1000000.u32" ]; then
            uv run --no-project --with pyarrow==27.0.0 --with numpy==2.5.5 python -I "$EXP/tools/build_caselaw_join.py" --metadata "$SRC_VECTORS/caselaw_base_metadata.jsonl" --citations "$SRC_GRAPH/citation-map-2026-09-30.csv.bz2" "${cold[@]}" --out "$JOIN_OUT" --check || return 1
        fi
        cp "$JOIN_OUT/join.json" "$R/join.json" || return 1
        cli join-report --edges "$JOIN_OUT/edges_1000000.u32" --rows "$SMALL_N" --expect-edges "$EDGE_ROWS" --out "$R/join-report.json" > "$R/join-report.txt" || return 1
        local f
        for f in caselaw_base_metadata.jsonl caselaw_base_prefix1M.bin caselaw_query_embeddings.bin caselaw_gt_1M.bin; do ln -sfn "$SRC_VECTORS/$f" "$SOURCES/$f"; done
        ln -sfn "$JOIN_OUT/edges_1000000.u32" "$SOURCES/edges_1000000.u32"
        cli generate --data-root "$CM_DATA" --profile small --sources "$SOURCES" || return 1
        cp "$CM_DATA/inputs.json" "$R/inputs.json" && cp "$CM_DATA/load/join_report.json" "$R/join_report.json" || return 1
        mkdir -p "$CM_WORK"
        cli check-data --data-root "$CM_DATA" --work "$CM_WORK" --deep || return 1
        cli prepare --data-root "$CM_DATA" --work "$CM_WORK" || return 1
        uv run --no-project python -I - "$CM_WORK/params.json" "$R/oracle-summary.json" << 'PY' || return 1
import json, sys
p = json.load(open(sys.argv[1]))
keep = {k: p[k] for k in ("profile", "n", "dim", "k", "answers_sha256", "published_gt", "hop_nonempty_share", "inputs_sha256") if k in p}
keep["bindings"] = {op: len(p[op]) for op in ("CM01", "CM02", "CM03", "CM04", "CM06", "CM07", "CM08", "CM09")}
json.dump(keep, open(sys.argv[2], "w"), indent=1, sort_keys=True)
print(json.dumps(keep, indent=1, sort_keys=True))
PY
        (cd "$CM_DATA" && sha256sum -b inputs.json load/build.json load/records.jsonl.gz load/edges.jsonl.gz load/join_report.json && cd "$CM_WORK" && sha256sum -b params.json golden.json.gz) > "$R/digest.sha256" || return 1
        ;;
    esac
}
{ printf 'started %s\nhost %s\nlabel %s\nHARNESS_SHA %s\n' "$(date -Is)" "$(hostname)" "$OUT" "$HARNESS_SHA"; } >> "$R/env.txt"
set +e
run 2>&1 | tee -a "$R/run.log"
rc=${PIPESTATUS[0]}
if [ "$rc" = 0 ]; then echo "FINAL PASS $OUT" | tee -a "$R/run.log"; else echo "FINAL FAIL $OUT rc=$rc" | tee -a "$R/run.log"; fi
exit "$rc"
