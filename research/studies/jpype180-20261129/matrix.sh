#!/usr/bin/env bash
# Usage: matrix.sh SCRIPT RUNS "PYTHONS" "JPYPES" "MODES" OUT.tsv
# Runs every combination RUNS times, one process per run, and records the exit code.
set -u
ulimit -c 0
here=$(cd "$(dirname "$0")" && pwd)
script=$1 runs=$2 pythons=$3 jpypes=$4 modes=$5 out=$6
case $out in /*) ;; *) out="$here/$out" ;; esac
main_wheel=$(ls $BUILD_SCRATCH/jp180-wheels/main/*.whl)
pr_wheel=$(ls $BUILD_SCRATCH/jp180-wheels/pr534/*.whl)
lock=$BUILD_SCRATCH/laptop-timed.lock
# JVM crash logs stay in this folder
export XDG_STATE_HOME="$here/state"
mkdir -p "$here/logs" "$here/cwd"
cd "$here/cwd" || exit 1
for py in $pythons; do
    for jp in $jpypes; do
        # the main wheel refuses 3.15 (requires-python); PR 534's wheel lifts that cap
        wheel=$main_wheel
        [ "$py" = 3.15 ] && wheel=$pr_wheel
        deps=(--with "jpype1==$jp")
        [ "$script" = sig_adb.py ] && deps+=(--with "$wheel" --with numpy)
        if [ "$py" = 3.15 ] && [ "$jp" = 1.7.1 ]; then
            printf '%s\t%s\t%s\t-\t-\tNOWHEEL\n' "$script" "$py" "$jp" >> "$out"
            continue
        fi
        # warm the environment outside the lock (it may download)
        if ! uv run --no-project --python "$py" "${deps[@]}" python -c 'import jpype' > "$here/logs/warm-$py-$jp-$$.log" 2>&1; then
            printf '%s\t%s\t%s\t-\t-\tNOENV\n' "$script" "$py" "$jp" >> "$out"
            continue
        fi
        for mode in $modes; do
            for ((i = 1; i <= runs; i++)); do
                log="$here/logs/${script%.py}-$py-$jp-$mode-$i.log"
                flock -s "$lock" env ARCADEDB_JVM_ARGS=-Xmx1g nice timeout -k 10 180 \
                    uv run --offline --no-project --python "$py" "${deps[@]}" python -X faulthandler "$here/$script" "$mode" > "$log" 2>&1 < /dev/null
                rc=$?
                note=$(grep -a -m1 -E '^DONE|Fatal Python error|A fatal error has been detected' "$log" | cut -c1-200)
                printf '%s\t%s\t%s\t%s\t%s\t%s\t%s\n' "$script" "$py" "$jp" "$mode" "$i" "$rc" "$note" >> "$out"
            done
        done
    done
done
echo "matrix finished: $out"
