#!/usr/bin/env bash
# The size-making pass over the finished OpenAlex pool (humemai/mmdbbench#337 and #118): the SMALL size (the K_SMALL lowest-rank works of the pool, a strict
# prefix of its rank order), the LARGE size (the whole pool), the measurements of both and the check of every document-lane binding (D01 to D13).
# The Worker starts it on the mini's BULK lane as `bash ./run_ab.sh` with OUT=<label> in the environment. Untimed: disk and cpu only, nothing is downloaded.
#   OUT=main    all 1,898 pool parts of the finished pass (POOL_ROOT in config.env), K_SMALL works in the small size.
#   OUT=smoke   SMOKE_PARTS of the same real pool and SMOKE_K works: checks the kit on real records, never a result.
#   OUT=local-* a laptop test (needs OPENALEX_LOCAL=1, OPENALEX_POOL_ROOT, OPENALEX_PARTS and OPENALEX_K): a synthetic pool, never a result.
# Everything is written below ./results/$OUT (see build_sizes.py): small/, ids_small.txt.gz, ids_large.txt.gz, ids.sha256, sizes_manifest.json, sizes_result.json,
# analysis.txt, pool_ids.tsv.gz, small_ids.tsv.gz, small_result.json, run.log. The last line of run.log (and of stdout) is `FINAL PASS ...` or `FINAL FAIL ...`.
# The pool is only read. results/main/pool is a symlink to it so that results/main can be the harness's DL_KIT folder (small/, pool/, pool_ids.tsv.gz).
# Exit: 0 PASS, 2 usage, SHA256SUMS differ or not the bulk lane, 4 a precondition or an integrity check failed, 5 not confined to the lane's cpus, other: it broke.
# Env: OPENALEX_LOCAL=1 skips the lane check (a laptop test of the kit); OPENALEX_POOL_ROOT, OPENALEX_PARTS=i-j,k, OPENALEX_K override the pool and the scale;
# OPENALEX_CHUNK sets the works per small file (local tests only); OPENALEX_WORKERS overrides the worker count (default: the cpus allowed, at most WORKERS_MAX); OPENALEX_PY overrides the interpreter; OA_NICE sets nice.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"
export PATH="$HOME/.local/bin:$PATH"
set -a
# shellcheck source=config.env
. "$HERE/config.env"
set +a
OUT="${OUT:-}"
case "$OUT" in
main | smoke) ;;
local-*) [ "${OPENALEX_LOCAL:-0}" = 1 ] || { echo "OUT=$OUT needs OPENALEX_LOCAL=1" >&2; exit 2; } ;;
*) echo "OUT must be main, smoke or local-* (with OPENALEX_LOCAL=1), got '$OUT'" >&2; exit 2 ;;
esac
sha256sum --quiet -c SHA256SUMS || { echo "the files differ from SHA256SUMS: a partial copy or an edit; copy the kit again, never edit it" >&2; exit 2; }
PARTS="" K="$K_SMALL" ROOT="$POOL_ROOT"
if [ -n "${OPENALEX_CHUNK:-}" ]; then [ "${OPENALEX_LOCAL:-0}" = 1 ] || { echo "OPENALEX_CHUNK is a laptop test setting (OPENALEX_LOCAL=1)" >&2; exit 2; }; CHUNK_WORKS="$OPENALEX_CHUNK"; fi
if [ "$OUT" = smoke ]; then PARTS="$SMOKE_PARTS"; K="$SMOKE_K"; fi
PARTS="${OPENALEX_PARTS:-$PARTS}" K="${OPENALEX_K:-$K}" ROOT="${OPENALEX_POOL_ROOT:-$ROOT}"
if [ "$OUT" != main ] && [ -z "$PARTS" ]; then echo "a test label needs OPENALEX_PARTS" >&2; exit 2; fi
if [ "$OUT" = main ] && { [ -n "${OPENALEX_PARTS:-}" ] || [ -n "${OPENALEX_K:-}" ] || [ -n "${OPENALEX_POOL_ROOT:-}" ]; }; then echo "OUT=main takes no OPENALEX_PARTS, OPENALEX_K or OPENALEX_POOL_ROOT" >&2; exit 2; fi
allowed="$(sed -n 's/^Cpus_allowed_list:[[:space:]]*//p' /proc/self/status)"
cpus="${HUMEM_HOST_CPUS:-}"
expand() { local part a b; for part in ${1//,/ }; do a=${part%-*}; b=${part#*-}; seq "$a" "$b"; done | tr '\n' ' '; }
R="$HERE/results/$OUT"
mkdir -p "$R"
if [ "${OPENALEX_LOCAL:-0}" != 1 ]; then
    if [ "${HUMEM_HOST_LANE:-}" != bulk ]; then echo "refused: HUMEM_HOST_LANE=${HUMEM_HOST_LANE:-} (this kit runs on the bulk lane only; OPENALEX_LOCAL=1 for a laptop test)" | tee "$R/REFUSED.txt" >&2; exit 2; fi
    if [ -z "$cpus" ] || [ "$(expand "$allowed")" != "$(expand "$cpus")" ]; then
        printf 'refused: Cpus_allowed_list=%s HUMEM_HOST_CPUS=%s HUMEM_HOST_LANE=%s; the pass must run confined to its lane\n' "$allowed" "$cpus" "${HUMEM_HOST_LANE:-}" | tee "$R/REFUSED.txt" >&2
        exit 5
    fi
fi
[ -d "$ROOT/pool" ] || { echo "no pool folder at $ROOT/pool (precondition)" >&2; exit 4; }
ncpu="$(expand "$allowed" | wc -w)"
W="${OPENALEX_WORKERS:-$(( ncpu < WORKERS_MAX ? ncpu : WORKERS_MAX ))}"
{
    printf 'started %s\nhost %s\nkernel %s\nlabel %s\nparts %s\nk %s\nroot %s\nrelease %s\nnproc %s\nCpus_allowed_list %s\nworkers %s\nnice %s\n' "$(date -Is)" "$(hostname)" "$(uname -srm)" "$OUT" "${PARTS:-all}" "$K" "$ROOT" "$OA_RELEASE" "$(nproc)" "$allowed" "$W" "$(nice)"
    printf 'HUMEM_HOST_LANE=%s HUMEM_HOST_CPUS=%s HUMEM_HOST_LANE_CLASS=%s HUMEM_HOST_MEMORY_GB=%s\n' "${HUMEM_HOST_LANE:-}" "$cpus" "${HUMEM_HOST_LANE_CLASS:-}" "${HUMEM_HOST_MEMORY_GB:-}"
    grep -E 'MemTotal|MemAvailable' /proc/meminfo
    df -h "$R" | tail -1
    printf 'kit sums:\n'
    cat SHA256SUMS
} >>"$R/env.txt"
read -ra PY <<<"${OPENALEX_PY:-uv run --no-project --quiet --python $PYV python}"
args=(--root "$ROOT" --out "$R" --label "$OUT" --k "$K" --workers "$W")
[ -n "$PARTS" ] && args+=(--parts "$PARTS")
rc=0
: >"$R/run.log"
nice -n "${OA_NICE:-0}" "${PY[@]}" -I build_sizes.py "${args[@]}" 2>&1 | tee -a "$R/run.log" || rc=${PIPESTATUS[0]}
if [ "$rc" != 0 ] && ! tail -n 1 "$R/run.log" | grep -q '^FINAL '; then echo "FINAL FAIL build_sizes.py exited $rc without a verdict" | tee -a "$R/run.log"; fi
exit "$rc"
