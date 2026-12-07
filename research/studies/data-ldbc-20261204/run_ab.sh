#!/usr/bin/env bash
# The data kit of the LDBC SNB and LSQB graph lanes (humemai/mmdbbench#340): fetch the pinned files (pins.tsv), verify size, publisher md5 and sha256, unpack each archive once,
# record the sha256 of every file and the node and edge counts. The Worker starts it on the mini's BULK lane as `bash ./run_ab.sh` with OUT=<label> in the environment.
# Untimed: network, disk and cpu only. No engine is started. Nothing is generated and nothing is re-hosted.
#   OUT=smoke   the small files only (about 50 MB): checks the kit, the network and every stage on real files, never a result.
#   OUT=small   every file of SF1 (and the files both sizes share).
#   OUT=large   every file of SF10 (and the files both sizes share).
#   OUT=main    small and large together.
#   OUT=local-* a laptop test (needs LDBC_LOCAL=1, LDBC_DATA_ROOT and LDBC_ONLY=id,id): never a result.
# Results are written below ./results/$OUT: manifest.json (script sha256, versions, every file with bytes, md5, sha256, headers of the source), analysis.txt, pins_found.tsv (sha256 of files whose pin was blank),
# members/<id>.tsv.gz (every unpacked file: bytes, md5, sha256, lines), run.log. The last line of run.log (and of stdout) is `FINAL PASS ...` or `FINAL FAIL ...`.
# Data: $DATA_ROOT/dl/<id>.tar.zst (as downloaded), $DATA_ROOT/data/<id>/ (unpacked), $DATA_ROOT/data/<id>.sha256 (sha256sum -c format). Rerunning keeps verified downloads and rebuilds the unpacked trees.
# Exit: 0 PASS, 2 usage, SHA256SUMS differ or not the bulk lane, 4 a precondition or an integrity check failed, 5 not confined to the lane's cpus, other: it broke.
# Env: LDBC_LOCAL=1 skips the lane check (a laptop test of the kit); LDBC_DATA_ROOT overrides the data root; LDBC_ONLY=id,id selects pins; LDBC_PY overrides the interpreter; LDBC_NICE sets nice.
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
smoke | small | large | main) ;;
local-*) [ "${LDBC_LOCAL:-0}" = 1 ] || { echo "OUT=$OUT needs LDBC_LOCAL=1" >&2; exit 2; }; [ -n "${LDBC_ONLY:-}" ] && [ -n "${LDBC_DATA_ROOT:-}" ] || { echo "a local test needs LDBC_ONLY and LDBC_DATA_ROOT" >&2; exit 2; } ;;
*) echo "OUT must be smoke, small, large, main or local-* (with LDBC_LOCAL=1), got '$OUT'" >&2; exit 2 ;;
esac
sha256sum --quiet -c SHA256SUMS || { echo "the files differ from SHA256SUMS: a partial copy or an edit; copy the kit again, never edit it" >&2; exit 2; }
if [ "$OUT" != main ] && [ "${OUT#local-}" = "$OUT" ] && [ -n "${LDBC_ONLY:-}" ]; then echo "LDBC_ONLY is for local tests only" >&2; exit 2; fi
DATA_ROOT="${LDBC_DATA_ROOT:-$(eval echo "$DATA_ROOT_DEFAULT")}"
if [ -n "${LDBC_DATA_ROOT:-}" ] && [ "${LDBC_LOCAL:-0}" != 1 ]; then echo "LDBC_DATA_ROOT is a laptop test setting (LDBC_LOCAL=1)" >&2; exit 2; fi
allowed="$(sed -n 's/^Cpus_allowed_list:[[:space:]]*//p' /proc/self/status)"
cpus="${HUMEM_HOST_CPUS:-}"
expand() { local part a b; for part in ${1//,/ }; do a=${part%-*}; b=${part#*-}; seq "$a" "$b"; done | tr '\n' ' '; }
R="$HERE/results/$OUT"
mkdir -p "$R"
if [ "${LDBC_LOCAL:-0}" != 1 ]; then
    if [ "${HUMEM_HOST_LANE:-}" != bulk ]; then echo "refused: HUMEM_HOST_LANE=${HUMEM_HOST_LANE:-} (this kit runs on the bulk lane only; LDBC_LOCAL=1 for a laptop test)" | tee "$R/REFUSED.txt" >&2; exit 2; fi
    if [ -z "$cpus" ] || [ "$(expand "$allowed")" != "$(expand "$cpus")" ]; then
        printf 'refused: Cpus_allowed_list=%s HUMEM_HOST_CPUS=%s HUMEM_HOST_LANE=%s; the pass must run confined to its lane\n' "$allowed" "$cpus" "${HUMEM_HOST_LANE:-}" | tee "$R/REFUSED.txt" >&2
        exit 5
    fi
fi
for tool in curl zstd tar sha256sum md5sum uv; do command -v "$tool" >/dev/null || { echo "missing tool $tool (precondition)" >&2; exit 4; }; done
mkdir -p "$DATA_ROOT"
ncpu="$(expand "$allowed" | wc -w)"
W="$(( ncpu < WORKERS_MAX ? ncpu : WORKERS_MAX ))"
{
    printf 'started %s\nhost %s\nkernel %s\nlabel %s\ndata_root %s\nnproc %s\nCpus_allowed_list %s\nworkers %s\nnice %s\n' "$(date -Is)" "$(hostname)" "$(uname -srm)" "$OUT" "$DATA_ROOT" "$(nproc)" "$allowed" "$W" "$(nice)"
    printf 'HUMEM_HOST_LANE=%s HUMEM_HOST_CPUS=%s HUMEM_HOST_LANE_CLASS=%s HUMEM_HOST_MEMORY_GB=%s\n' "${HUMEM_HOST_LANE:-}" "$cpus" "${HUMEM_HOST_LANE_CLASS:-}" "${HUMEM_HOST_MEMORY_GB:-}"
    grep -E 'MemTotal|MemAvailable' /proc/meminfo
    df -h "$DATA_ROOT" | tail -1
    printf 'kit sums:\n'
    cat SHA256SUMS
} >>"$R/env.txt"
read -ra PY <<<"${LDBC_PY:-uv run --no-project --quiet --python $PYV python}"
rc=0
: >"$R/run.log"
nice -n "${LDBC_NICE:-0}" "${PY[@]}" -I ldbc_data.py --label "$OUT" --out "$R" --data-root "$DATA_ROOT" --pins pins.tsv --kit "$HERE" --workers "$W" 2>&1 | tee -a "$R/run.log" || rc=${PIPESTATUS[0]}
if [ "$rc" != 0 ] && ! tail -n 1 "$R/run.log" | grep -q '^FINAL '; then echo "FINAL FAIL ldbc_data.py exited $rc without a verdict" | tee -a "$R/run.log"; fi
exit "$rc"
