#!/usr/bin/env bash
# Where the extra time per record of IMPORT DATABASE goes from 100,000 to 400,000 vertices (ArcadeData/arcadedb-python #369, the profile
# declared as the next step in eix-import-gc-20261125b). The laptop's Worker runs `bash ./run_ab.sh` on one compare lane with OUT=<label>.
#   smoke, smoke2   everything at 5,000 and 20,000 vertices, one round. Never a result.
#   main    100,000 and 400,000 vertices, two rounds.
# Resumes: a cell whose result file exists is skipped. Exit: 0 done, 2 usage or a changed kit, 4 identity or setup failed, 5 not on one
# compare lane, 6 a failed cell, a wrong database or an incomplete report.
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
smoke | smoke2) export KIT_N_SMALL=5000 KIT_N_BIG=20000 KIT_CHUNK=1000 KIT_ROUNDS=1 KIT_GATE_CAP_S=20 ;;
main) ;;
*)
    echo "OUT must be smoke, smoke2 or main (got '$OUT')" >&2
    exit 2
    ;;
esac
O="$HERE/$OUT"
(cd "$HERE" && sha256sum --quiet -c SHA256SUMS) || {
    echo "the files differ from SHA256SUMS" >&2
    exit 2
}
allowed="$(sed -n 's/^Cpus_allowed_list:[[:space:]]*//p' /proc/self/status)"
lane="${HUMEM_HOST_LANE:-}"
if [ "$(nproc)" != 2 ] || [[ "$lane" != compare[12] && "$lane" != timed ]]; then
    mkdir -p "$O"
    printf 'refused: Cpus_allowed_list=%s HUMEM_HOST_LANE=%s nproc=%s; this study needs the two cores of one compare lane\n' "$allowed" "$lane" "$(nproc)" | tee "$O/REFUSED.txt" >&2
    exit 5
fi
mkdir -p "$O/raw" "$O/log" "$O/jfr"
kit="$(sha256sum SHA256SUMS | cut -d' ' -f1)"
if [ -f "$O/kit.sha256" ] && [ "$(cat "$O/kit.sha256")" != "$kit" ]; then
    echo "$O holds results of another version of this kit" >&2
    exit 2
fi
printf '%s\n' "$kit" >"$O/kit.sha256"
free_gb="$(df -BG --output=avail "$HERE" | tail -n 1 | tr -dc '0-9')"
avail_gb="$(awk '/^MemAvailable:/{printf "%d", $2 / 1048576}' /proc/meminfo)"
if [ "$free_gb" -lt 20 ] || [ "$avail_gb" -lt 8 ]; then
    echo "too little room: ${free_gb} GB free disk, ${avail_gb} GB available memory" >&2
    exit 2
fi
{
    printf 'started %s\nhost %s\nkernel %s\nlabel %s\nkit %s\n' "$(date -Is)" "$(hostname)" "$(uname -srm)" "$OUT" "$kit"
    printf 'nproc %s Cpus_allowed_list %s lane %s free_disk_gb %s avail_mem_gb %s\n' "$(nproc)" "$allowed" "$lane" "$free_gb" "$avail_gb"
    printf 'no_turbo %s\ngovernor %s\n' "$(cat /sys/devices/system/cpu/intel_pstate/no_turbo 2>/dev/null || echo unread)" "$(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>/dev/null || echo unread)"
    systemctl --user is-active eig-confine 2>/dev/null | sed 's/^/desktop confine unit eig-confine: /' || true
    df -T "$HERE" | tail -n 1
    env | grep -E '^KIT_' | sort | sed 's/^/effective /'
    "$KIT_JDK/bin/jfr" --version 2>&1 | head -n 1 | sed 's/^/jfr tool /'
} >>"$O/env.txt"

# the two wheels with their hashes; then one resolve (from the cache when it can, else online), after which nothing needs the network
NW="$HERE/wheels/arcadedb-$KIT_WHEEL_VERSION-py3-none-manylinux_2_28_x86_64.whl"
JW="$HERE/wheels/arcadedb_jvm-$KIT_WHEEL_VERSION-py3-none-manylinux_2_28_x86_64.whl"
[ "$(sha256sum "$NW" | cut -d' ' -f1)" = "$KIT_NATIVE_WHEEL_SHA256" ] && [ "$(sha256sum "$JW" | cut -d' ' -f1)" = "$KIT_JVM_WHEEL_SHA256" ] || {
    echo "a wheel is not the pinned one" >&2
    exit 4
}
export PYTHONDONTWRITEBYTECODE=1
NATIVE=(uv run --no-project --python "$KIT_PYTHON" --with "$NW" --with "numpy==$KIT_NUMPY" python)
JVM=(uv run --no-project --python "$KIT_PYTHON" --with "$JW" --with "numpy==$KIT_NUMPY" --with "jpype1==$KIT_JPYPE" python)
ok=0
if (cd / && UV_OFFLINE=1 "${NATIVE[@]}" -c 'import arcadedb, numpy' && UV_OFFLINE=1 "${JVM[@]}" -c 'import arcadedb, numpy, jpype'); then ok=1; fi
for try in 1 2 3 4 5; do
    [ "$ok" = 0 ] || break
    if (cd / && "${NATIVE[@]}" -c 'import arcadedb, numpy' && "${JVM[@]}" -c 'import arcadedb, numpy, jpype'); then
        ok=1
        break
    fi
    echo "resolve try $try failed" >&2
done
[ "$ok" = 1 ] || exit 4
export UV_OFFLINE=1

pkg_c() {
    local z
    for z in /sys/class/thermal/thermal_zone*; do
        if [ "$(cat "$z/type")" = x86_pkg_temp ]; then
            echo $(($(cat "$z/temp") / 1000))
            return
        fi
    done
    echo -1
}
gate() {
    local t0=$SECONDS
    while [ "$(pkg_c)" -gt "$KIT_GATE_C" ] && [ $((SECONDS - t0)) -lt "$KIT_GATE_CAP_S" ]; do sleep 2; done
}
throttle_ms() {
    local sum=0 c
    for c in $(echo "$allowed" | tr ',' '\n' | awk -F- '{ b = (NF > 1) ? $2 : $1; for (i = $1; i <= b; i++) print i }'); do
        sum=$((sum + $(cat "/sys/devices/system/cpu/cpu$c/thermal_throttle/$1_throttle_total_time_ms" 2>/dev/null || echo 0)))
    done
    echo "$sum"
}
result_of() { # log file, json out: the last RESULT_JSON line
    grep '^RESULT_JSON ' "$1" | tail -n 1 | sed 's/^RESULT_JSON //' >"$2"
    [ -s "$2" ] && grep -q '"ok": true' "$2"
}

# 1. data: one source database and one export file per size, made by the native wheel with default settings; the expected digests
for n in "$KIT_N_SMALL" "$KIT_N_BIG"; do
    d="$O/data/graph-$n"
    if [ ! -f "$d/READY" ]; then
        rm -rf -- "$d"
        mkdir -p "$d/ref"
        for ph in expect gen export "digest --which src"; do
            name="${ph%% *}"
            # shellcheck disable=SC2086
            "${NATIVE[@]}" "$HERE/cell.py" $ph --dir "$d" --ref "$d/ref" --shape graph --size "$n" >"$O/log/setup-$n-$name.log" 2>&1 || true
            result_of "$O/log/setup-$n-$name.log" "$O/raw/setup-$n-$name.json" || {
                echo "setup $name at $n failed" >&2
                tail -n 5 "$O/log/setup-$n-$name.log" >&2
                exit 4
            }
        done
        grep -q '"same": true' "$O/raw/setup-$n-digest.json" || {
            echo "the source database at $n differs from the generator" >&2
            exit 4
        }
        rm -rf -- "$d/src"
        sha256sum "$d/exports/exp.jsonl.tgz" | sed "s!$O/!!" >>"$O/env.txt"
        touch "$d/READY"
    fi
done

# 2. cells: nA native default, nB native -Xms1g, jP JVM wheel without recording, jF JVM wheel with a JFR recording
fails=0
cell_run() { # round size arm
    local r=$1 n=$2 arm=$3
    local id="$n.$arm.r$r"
    [ -f "$O/raw/$id.json" ] && return 0
    local d="$O/db/$id" exp="$O/data/graph-$n/exports/exp.jsonl.tgz" rc=0 t0 th0
    rm -rf -- "$d"
    mkdir -p "$d"
    gate
    local temp0 ph0
    temp0="$(pkg_c)"
    th0="$(throttle_ms core)"
    ph0="$(throttle_ms package)"
    t0="$(date +%s.%N)"
    case "$arm" in
    nA) ARCADEDB_NATIVE_ISOLATE_ARGS="-XX:+PrintGC" timeout "$KIT_CELL_TIMEOUT_S" "${NATIVE[@]}" "$HERE/prof_import.py" --dir "$d" --wheel native --export "$exp" --size "$n" >"$O/log/$id.log" 2>&1 || rc=$? ;;
    nB) ARCADEDB_NATIVE_ISOLATE_ARGS="-Xms1g -XX:+PrintGC" timeout "$KIT_CELL_TIMEOUT_S" "${NATIVE[@]}" "$HERE/prof_import.py" --dir "$d" --wheel native --export "$exp" --size "$n" >"$O/log/$id.log" 2>&1 || rc=$? ;;
    jP) JAVA_TOOL_OPTIONS="-XX:FlightRecorderOptions=stackdepth=128" JAVA_HOME="$KIT_JDK" KIT_HEAP="$KIT_JVM_HEAP" timeout "$KIT_CELL_TIMEOUT_S" "${JVM[@]}" "$HERE/prof_import.py" --dir "$d" --wheel jvm --export "$exp" --size "$n" >"$O/log/$id.log" 2>&1 || rc=$? ;;
    jF) JAVA_TOOL_OPTIONS="-XX:FlightRecorderOptions=stackdepth=128" JAVA_HOME="$KIT_JDK" KIT_HEAP="$KIT_JVM_HEAP" timeout "$KIT_CELL_TIMEOUT_S" "${JVM[@]}" "$HERE/prof_import.py" --dir "$d" --wheel jvm --export "$exp" --size "$n" --jfr "$O/jfr/$id.jfr" >"$O/log/$id.log" 2>&1 || rc=$? ;;
    esac
    local meta
    meta="round=$r size=$n arm=$arm rc=$rc start=$t0 end=$(date +%s.%N) temp_start_c=$temp0 temp_end_c=$(pkg_c) core_throttle_ms=$(($(throttle_ms core) - th0)) package_throttle_ms=$(($(throttle_ms package) - ph0))"
    if result_of "$O/log/$id.log" "$O/raw/$id.json.tmp" && [ "$rc" = 0 ]; then
        echo "$meta" >"$O/raw/$id.meta"
        # the imported database against the generator: every property of every record, counts and schema (round 1)
        if [ "$r" = 1 ]; then
            "${NATIVE[@]}" "$HERE/cell.py" digest --which imp --dir "$d" --ref "$O/data/graph-$n/ref" --shape graph --size "$n" >"$O/log/$id.digest.log" 2>&1 || true
            if ! result_of "$O/log/$id.digest.log" "$O/raw/$id.digest.json" || ! grep -q '"same": true' "$O/raw/$id.digest.json"; then
                echo "$meta the imported database differs from the generator" | tee -a "$O/FAILED.txt" >&2
                fails=$((fails + 1))
            fi
        fi
        mv "$O/raw/$id.json.tmp" "$O/raw/$id.json"
        echo "done $meta" | tee -a "$O/cells.log"
    else
        echo "$meta FAILED" | tee -a "$O/FAILED.txt" >&2
        tail -n 5 "$O/log/$id.log" >&2
        rm -f "$O/raw/$id.json.tmp"
        fails=$((fails + 1))
    fi
    rm -rf -- "$d"
    if [ "$fails" -ge 3 ]; then
        echo "three failed cells: stopping" >&2
        exit 4
    fi
}
arms=(nA nB jP jF)
for ((r = 1; r <= KIT_ROUNDS; r++)); do
    sizes=("$KIT_N_SMALL" "$KIT_N_BIG")
    if ((r % 2 == 0)); then sizes=("$KIT_N_BIG" "$KIT_N_SMALL"); fi
    for n in "${sizes[@]}"; do
        for ((i = 0; i < 4; i++)); do
            cell_run "$r" "$n" "${arms[$(((i + 2 * (r - 1)) % 4))]}"
        done
    done
done

rc=0
"${NATIVE[@]}" "$HERE/report.py" "$O" "$KIT_JDK/bin/jfr" "$KIT_N_SMALL" "$KIT_N_BIG" "$KIT_ROUNDS" >"$O/analysis.txt" 2>"$O/log/report.err" || rc=$?
rm -rf -- "$O/db"
if [ "$rc" = 0 ] && [ "$fails" = 0 ]; then rm -rf -- "$O/data"; fi
printf 'finished %s report_rc %s failed_cells %s\n' "$(date -Is)" "$rc" "$fails" >>"$O/env.txt"
cat "$O/analysis.txt" "$O/log/report.err"
[ "$rc" = 0 ] && [ "$fails" = 0 ] || exit 6
exit 0
