#!/usr/bin/env bash
# Publish the OpenAlex subsets (small and large) as a PRIVATE dataset on Hugging Face (humemai/mmdbbench#337): build the stage from the finished outputs of the sample pass and the size pass
# (hard links, no copy), verify every file and the selection rule from the bytes, write SHA256SUMS and the dataset card (README.md, every number by script), upload, verify the remote files.
# The Worker starts it on the mini's BULK lane as `bash ./run_ab.sh` with OUT=<label> in the environment. Untimed: disk, cpu and the network.
#   OUT=smoke   (or smoke2, ...: a rerun under a fresh label) everything but the upload: stage, all checks, SHA256SUMS, the card. No token is read, nothing leaves the mini.
#   OUT=upload  (or upload2, ...) the token check (the mini's own Hugging Face token, read by huggingface_hub, never printed; it must be able to write to HF_REPO), the same checks, the card, upload_large_folder
#               (resumable: a rerun continues from results/upload/stage/.cache), then verify_remote (LFS sha256 of every remote file against SHA256SUMS, 3 files downloaded and compared).
#   OUT=local-* a laptop test (needs HF_LOCAL=1 and the HF_* overrides below): prep and card only, never a result.
# Results below ./results/$OUT: stage/ (small/, large/, ids/ as hard links, SHA256SUMS, README.md), stats.json, env.txt, run.log, and for upload also upload.log, verify_remote.log, remote_files.tsv.
# The last line of run.log (and of stdout) is `FINAL PASS ...` or `FINAL FAIL ...`.
# The repo stays PRIVATE: this kit never makes it public and never moves it (the owner does, after the verification).
# Exit: 0 PASS, 2 usage, SHA256SUMS differ or not the bulk lane, 4 a precondition, an integrity check, the token or the verification failed, 5 not confined to the lane's cpus, other: it broke.
# Env: HF_LOCAL=1 skips the lane check; HF_SMALL_ROOT, HF_POOL_ROOT override the inputs; HF_PY overrides the interpreter prefix; HF_NICE sets nice (default 10).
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
smoke | upload | smoke[0-9] | upload[0-9]) ;;
local-*) [ "${HF_LOCAL:-0}" = 1 ] || { echo "OUT=$OUT needs HF_LOCAL=1" >&2; exit 2; } ;;
*) echo "OUT must be smoke, upload or local-* (with HF_LOCAL=1), got '$OUT'" >&2; exit 2 ;;
esac
KIND="${OUT%[0-9]}" # smoke2 is a rerun of smoke under a fresh label, upload2 of upload
sha256sum --quiet -c SHA256SUMS || { echo "the files differ from SHA256SUMS: a partial copy or an edit; copy the kit again, never edit it" >&2; exit 2; }
if [ "${HF_LOCAL:-0}" != 1 ] && { [ -n "${HF_SMALL_ROOT:-}" ] || [ -n "${HF_POOL_ROOT:-}" ]; }; then echo "HF_SMALL_ROOT and HF_POOL_ROOT are laptop test settings (HF_LOCAL=1)" >&2; exit 2; fi
SMALL_ROOT="${HF_SMALL_ROOT:-$SMALL_ROOT}" POOL_ROOT="${HF_POOL_ROOT:-$POOL_ROOT}"
allowed="$(sed -n 's/^Cpus_allowed_list:[[:space:]]*//p' /proc/self/status)"
cpus="${HUMEM_HOST_CPUS:-}"
expand() { local part a b; for part in ${1//,/ }; do a=${part%-*}; b=${part#*-}; seq "$a" "$b"; done | tr '\n' ' '; }
R="$HERE/results/$OUT"
mkdir -p "$R"
if [ "${HF_LOCAL:-0}" != 1 ]; then
    if [ "${HUMEM_HOST_LANE:-}" != bulk ]; then echo "refused: HUMEM_HOST_LANE=${HUMEM_HOST_LANE:-} (this kit runs on the bulk lane only; HF_LOCAL=1 for a laptop test)" | tee "$R/REFUSED.txt" >&2; exit 2; fi
    if [ -z "$cpus" ] || [ "$(expand "$allowed")" != "$(expand "$cpus")" ]; then
        printf 'refused: Cpus_allowed_list=%s HUMEM_HOST_CPUS=%s HUMEM_HOST_LANE=%s; the job must run confined to its lane\n' "$allowed" "$cpus" "${HUMEM_HOST_LANE:-}" | tee "$R/REFUSED.txt" >&2
        exit 5
    fi
fi
: >"$R/run.log"
say() { printf '%s\n' "$*" | tee -a "$R/run.log"; }
fail() { say "FINAL FAIL $1"; exit "${2:-4}"; }
for d in "$POOL_ROOT/pool" "$SMALL_ROOT/small"; do [ -d "$d" ] || fail "no folder $d (precondition)"; done
free_gb="$(df -Pk "$R" | awk 'NR==2 {print int($4/1048576)}')"
[ "$free_gb" -ge "$MIN_FREE_GB" ] || fail "only $free_gb GB free under $R, need $MIN_FREE_GB"
# the recorded sums the checks compare with must be the ones this kit was sealed against
{
    printf '%s  %s\n' "$SHA_POOL_SHA256" "$POOL_ROOT/pool.sha256" "$SHA_POOL_SUMMARY" "$POOL_ROOT/pool_summary.json" "$SHA_IDS_SHA256" "$SMALL_ROOT/ids.sha256" \
        "$SHA_SIZES_MANIFEST" "$SMALL_ROOT/sizes_manifest.json" "$SHA_SMALL_RESULT" "$SMALL_ROOT/small_result.json"
} >"$R/pins.sha256"
if [ "${HF_LOCAL:-0}" != 1 ]; then sha256sum --quiet -c "$R/pins.sha256" || fail "a recorded sums file differs from the pin in config.env (precondition)"; fi
ncpu="$(expand "$allowed" | wc -w)"
W=$(( ncpu < WORKERS_MAX ? ncpu : WORKERS_MAX ))
{
    printf 'started %s\nhost %s\nkernel %s\nlabel %s\nrepo %s\nsmall_root %s\npool_root %s\nrelease %s\nnproc %s\nCpus_allowed_list %s\nworkers %s\nnice %s\n' "$(date -Is)" "$(hostname)" "$(uname -srm)" "$OUT" "$HF_REPO" "$SMALL_ROOT" "$POOL_ROOT" "$OA_RELEASE" "$(nproc)" "$allowed" "$W" "$(nice)"
    printf 'HUMEM_HOST_LANE=%s HUMEM_HOST_CPUS=%s HUMEM_HOST_LANE_CLASS=%s HUMEM_HOST_MEMORY_GB=%s\n' "${HUMEM_HOST_LANE:-}" "$cpus" "${HUMEM_HOST_LANE_CLASS:-}" "${HUMEM_HOST_MEMORY_GB:-}"
    grep -E 'MemTotal|MemAvailable' /proc/meminfo
    df -h "$R" | tail -1
    printf 'kit sums:\n'
    cat SHA256SUMS
} >>"$R/env.txt"
NICE="${HF_NICE:-10}"
# huggingface_hub 2.0 removed HfApi.upload_large_folder (upload2 failed on it, 2026-12-04); stay on 1.x until the upload moves to its replacement.
HF_HUB=${HF_HUB:-huggingface_hub<2}
read -ra PY <<<"${HF_PY:-uv run --no-project --quiet --python $PYV}"
run() { # run NAME LOGFILE CMD...: a step; its output goes to the log and to run.log
    local name="$1" log="$2"; shift 2
    say "step $name"
    local rc=0
    "$@" 2>&1 | tee "$log" | tee -a "$R/run.log" >/dev/null || rc=${PIPESTATUS[0]}
    [ "$rc" = 0 ] || { tail -n 15 "$log" | tee -a "$R/run.log"; fail "$name exited $rc" "$rc"; }
}
if [ "$KIND" = upload ]; then
    run token "$R/token.log" nice -n "$NICE" "${PY[@]}" --with "$HF_HUB" python -I check_token.py "$HF_REPO"
fi
run prep "$R/prep.log" nice -n "$NICE" "${PY[@]}" python -I prep.py --small "$SMALL_ROOT/small" --pool "$POOL_ROOT/pool" --small-root "$SMALL_ROOT" --pool-root "$POOL_ROOT" --out "$R" --workers "$W"
run card "$R/card.log" "${PY[@]}" python -I card.py "$R"
if [ "$KIND" = upload ]; then
    run upload "$R/upload.log" nice -n "$NICE" "${PY[@]}" --with "$HF_HUB" python -I upload.py "$HF_REPO" "$R/stage" "$UPLOAD_WORKERS"
    run verify "$R/verify_remote.log" nice -n "$NICE" "${PY[@]}" --with "$HF_HUB" python -I verify_remote.py "$HF_REPO" "$R/stage" "$R"
    tail -n 1 "$R/verify_remote.log" | grep -qx VERIFY_OK || fail "verify_remote did not end with VERIFY_OK"
    say "FINAL PASS uploaded and verified: $(grep -m1 'total remote bytes' "$R/verify_remote.log") in $HF_REPO (private)"
else
    say "FINAL PASS stage, checks and card built, nothing uploaded"
fi
