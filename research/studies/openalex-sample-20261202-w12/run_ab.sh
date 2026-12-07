#!/usr/bin/env bash
# The seeded sample pass over the OpenAlex works snapshot, release 2026-10-14 (humemai/mmdbbench#118). Untimed bulk job: network and disk only.
# The Worker starts it on the mini's BULK lane as `bash ./run_ab.sh` with OUT=<label> in the environment (and HUMEM_HOST_CPUS from the lane).
#   OUT=main    all 1,898 parts, 12 workers, one streaming pass; keeps only the pool of about 4.2M works (selection: uint64(SHA-256(SEED|id)[:8]) below
#               a threshold fixed by config.env; the seed and the rule are in sample_works.py, pinned by SHA256SUMS). Parts are streamed over HTTPS and
#               never stored. Resumable: results/$OUT/pool/<part>.json marks a finished part; start the same OUT again after a stop.
#   OUT=smoke   parts 0,1,2 and 3 (tiny): checks the kit and the network, never a result.
# Everything is written below ./results/$OUT: pool/ (one gzip JSON-lines file and one result JSON per part), sample.log, verify.log (one line per part),
# pool.sha256, pool_summary.json, env.txt. The last line of night.log and of verify.log is `FINAL PASS` or `FINAL FAIL ...`.
# Exit: 0 PASS, 2 usage or SHA256SUMS differ, 4 a precondition or the verification failed, 5 not confined to the lane's cores, 124 time limit, other: it broke.
# OPENALEX_LOCAL=1 skips the lane check (a laptop test of the kit); OPENALEX_PARTS=i,j restricts the parts; OPENALEX_PY overrides the interpreter.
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
main | smoke) PARTS="" ;;
local-*) PARTS="" ;;
*) echo "OUT must be main or smoke (or local-* with OPENALEX_LOCAL=1), got '$OUT'" >&2; exit 2 ;;
esac
[ "$OUT" = smoke ] && PARTS="0,1,2,3"
PARTS="${OPENALEX_PARTS:-$PARTS}"
if [ "$OUT" != main ] && [ -z "$PARTS" ]; then echo "a test label needs OPENALEX_PARTS" >&2; exit 2; fi
sha256sum --quiet -c SHA256SUMS || { echo "the files differ from SHA256SUMS: a partial copy or an edit; copy the kit again, never edit it" >&2; exit 2; }
R="$HERE/results/$OUT"
mkdir -p "$R/pool"
find "$R/pool" -name '*.tmp' -delete
expand() { local part a b; for part in ${1//,/ }; do a=${part%-*}; b=${part#*-}; seq "$a" "$b"; done | tr '\n' ' '; }
allowed="$(sed -n 's/^Cpus_allowed_list:[[:space:]]*//p' /proc/self/status)"
cpus="${HUMEM_HOST_CPUS:-}"
if [ "${OPENALEX_LOCAL:-0}" != 1 ]; then
    if [ -z "$cpus" ] || [ "$(expand "$allowed")" != "$(expand "$cpus")" ]; then
        printf 'refused: Cpus_allowed_list=%s HUMEM_HOST_CPUS=%s HUMEM_HOST_LANE=%s; the pass must run confined to its lane\n' "$allowed" "$cpus" "${HUMEM_HOST_LANE:-}" | tee "$R/REFUSED.txt" >&2
        exit 5
    fi
fi
free_gb="$(df -BG --output=avail "$R" | tail -1 | tr -dc 0-9)"
if [ "$free_gb" -lt "$OA_MIN_FREE_GB" ]; then echo "only ${free_gb} GB free, need $OA_MIN_FREE_GB" >&2; exit 4; fi
# the live manifest must still be the pinned release
curl -sf --retry 3 --max-time 120 -o "$R/manifest.live.json" "$OA_MANIFEST_URL"
live="$(sha256sum "$R/manifest.live.json" | cut -d' ' -f1)"
if [ "$live" != "$OA_MANIFEST_SHA256" ] || ! cmp -s "$R/manifest.live.json" manifest.json; then
    echo "the live manifest ($live) is not the pinned release $OA_RELEASE ($OA_MANIFEST_SHA256)" >&2; exit 4
fi
{
    printf 'started %s\nhost %s\nkernel %s\nlabel %s\nparts %s\nrelease %s\nnproc %s\nCpus_allowed_list %s\nfree_gb %s\n' "$(date -Is)" "$(hostname)" "$(uname -srm)" "$OUT" "${PARTS:-all}" "$OA_RELEASE" "$(nproc)" "$allowed" "$free_gb"
    printf 'HUMEM_HOST_LANE=%s HUMEM_HOST_CPUS=%s HUMEM_HOST_LANE_CLASS=%s HUMEM_HOST_MEMORY_GB=%s\n' "${HUMEM_HOST_LANE:-}" "$cpus" "${HUMEM_HOST_LANE_CLASS:-}" "${HUMEM_HOST_MEMORY_GB:-}"
    printf 'live manifest sha256 %s\npool_target %s workers %s\nkit sums:\n' "$live" "$OA_POOL_TARGET" "$OA_WORKERS"
    cat SHA256SUMS
} >>"$R/env.txt"
read -ra PY <<<"${OPENALEX_PY:-python3}"
args=(--manifest manifest.json --outdir "$R/pool" --pool-target "$OA_POOL_TARGET" --workers "$OA_WORKERS")
[ -n "$PARTS" ] && args+=(--parts "$PARTS")
rc=1
for attempt in 1 2 3; do
    echo "sample attempt $attempt $(date -Is)" | tee -a "$R/sample.log"
    rc=0
    timeout -k 60 "$OA_MAX_SECONDS" "${PY[@]}" -I sample_works.py "${args[@]}" >>"$R/sample.log" 2>&1 || rc=$?
    [ "$rc" = 0 ] && break
    [ "$rc" = 124 ] && break
    sleep 60
done
tail -n 3 "$R/sample.log"
if [ "$rc" != 0 ]; then echo "FINAL FAIL sampler exit $rc (start the same OUT again to resume)" | tee "$R/verify.log"; exit "$rc"; fi
vargs=(--manifest manifest.json --pool "$R/pool" --out "$R" --pool-target "$OA_POOL_TARGET")
[ -n "$PARTS" ] && vargs+=(--parts "$PARTS")
vrc=0
"${PY[@]}" -I verify_pool.py "${vargs[@]}" || vrc=$?
tail -n 1 "$R/verify.log"
exit "$vrc"
