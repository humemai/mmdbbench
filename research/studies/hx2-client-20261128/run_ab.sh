#!/usr/bin/env bash
# hx2-client: client-only cost of a one-row query() on httpx, httpx2 and http.client (PREREG.md has the question, arms, figures, and rules).
# The mini's Worker starts this in the study folder as `bash ./run_ab.sh` with OUT=<label> in the environment; output goes to night.log. Labels:
#   smoke            compare1, cell class compute. One round, 50 timed calls per arm. A setup check, never a result, prints no figure.
#   main, main-r2    compare1, cell class compute. The study (main-r2: the one unchanged rerun of PREREG.md section 7).
# Everything is written below ./$OUT. A restarted job keeps the finished rounds. $OUT/analysis.txt is written last.
# Exit: 0 every deciding figure read (smoke: passed), 2 usage, a sum, a pin or an input is wrong, or a deciding figure INVALID,
# 3 a deciding figure WEAK, 4 a run failed a check, 5 not confined to the lane's cores, other: it broke.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"
export PATH="$HOME/.local/bin:$PATH"
# shellcheck source=config.env
. "$HERE/config.env"

OUT="${OUT:-}"
case "$OUT" in
smoke) PHASE=smoke ;;
main | main-r2) PHASE=main ;;
*)
    echo "OUT must be smoke, main or main-r2 (got '$OUT')" >&2
    exit 2
    ;;
esac
O="$HERE/$OUT"

sha256sum --quiet -c SHA256SUMS || {
    echo "the kit differs from SHA256SUMS: a partial copy or an edit" >&2
    exit 2
}

expand() { local part a b; for part in ${1//,/ }; do a=${part%-*}; b=${part#*-}; seq "$a" "$b"; done | tr '\n' ' '; }
allowed="$(sed -n 's/^Cpus_allowed_list:[[:space:]]*//p' /proc/self/status)"
lane="${HUMEM_HOST_LANE:-}"
cpus="${HUMEM_HOST_CPUS:-}"
mkdir -p "$O"
if [ -z "$cpus" ] || [ "$(expand "$allowed")" != "$(expand "$cpus")" ] || [ "$(nproc)" != 2 ] || [ "$lane" != compare1 ]; then
    printf 'refused: Cpus_allowed_list=%s HUMEM_HOST_CPUS=%s HUMEM_HOST_LANE=%s nproc=%s; %s needs lane compare1 with 2 cpus\n' \
        "$allowed" "$cpus" "$lane" "$(nproc)" "$OUT" | tee "$O/REFUSED.txt" >&2
    exit 5
fi
# the first cpu of the lane runs the client, the second the canned server
read -r CLIENT_CPU SERVER_CPU <<<"$(expand "$cpus")"

no_turbo="$(cat /sys/devices/system/cpu/intel_pstate/no_turbo)"
governor="$(cat "/sys/devices/system/cpu/cpu$CLIENT_CPU/cpufreq/scaling_governor")"
{
    printf 'started %s\nhost %s\nkernel %s\nlabel %s\nphase %s\n' "$(date -Is)" "$(hostname)" "$(uname -srm)" "$OUT" "$PHASE"
    printf 'nproc %s\nCpus_allowed_list %s\nclient cpu %s\nserver cpu %s\n' "$(nproc)" "$allowed" "$CLIENT_CPU" "$SERVER_CPU"
    printf 'HUMEM_HOST_LANE=%s HUMEM_HOST_CPUS=%s HUMEM_HOST_CELL_CLASS=%s\n' "$lane" "$cpus" "${HUMEM_HOST_CELL_CLASS:-}"
    printf 'driver_main %s\ndriver_spike %s\n' "$HX2_COMMIT_MAIN" "$HX2_COMMIT_SPIKE"
    printf 'governor %s\nno_turbo %s\n' "$governor" "$no_turbo"
    grep -m1 'model name' /proc/cpuinfo
    printf 'uv %s\n' "$(uv --version)"
    printf 'kit sums:\n'
    cat "$HERE/SHA256SUMS"
} >>"$O/env.txt"
[ "$no_turbo" = 1 ] || { echo "turbo is on: the registration says turbo off" >&2; exit 2; }
[ "$governor" = powersave ] || { echo "the governor is not powersave" >&2; exit 2; }

# one locked environment per arm (untimed); the driver is rebuilt from the kit's source tree every time
for arm in httpx alias httpx2; do
    UV_PROJECT_ENVIRONMENT="$O/venv/$arm" uv sync --frozen --project "$HERE/arms/$arm" --python "$HX2_PYTHON" \
        --reinstall-package arcadedb-driver --refresh-package arcadedb-driver >>"$O/sync.log" 2>&1 || {
        echo "uv sync failed for arm $arm (see $OUT/sync.log)" >&2
        exit 2
    }
    "$O/venv/$arm/bin/python" -I -B -c 'import sys, importlib.metadata as m
names = ("arcadedb-driver", "httpx", "httpcore", "httpx2", "httpcore2", "h11", "anyio")
have = {d.metadata["Name"]: d.version for d in m.distributions()}
print(sys.argv[1], sys.version.split()[0], " ".join(f"{n}={have[n]}" for n in names if n in have))' "$arm" >>"$O/env.txt"
done

rc=0
"$O/venv/httpx/bin/python" -I -B "$HERE/hx2_client.py" study "$PHASE" "$O" --venvs "$O/venv" \
    --client-cpu "$CLIENT_CPU" --server-cpu "$SERVER_CPU" 2>&1 | tee -a "$O/log.txt" || rc=${PIPESTATUS[0]}
printf 'finished %s rc %s\n' "$(date -Is)" "$rc" >>"$O/env.txt"
exit "$rc"
